from django.db import transaction
from django.conf import settings
from rest_framework import serializers
from HOME.models import (
    Ventas, Detalle_Ventas, Stocks, Historial_Stock, 
    Cajas, Historial_Caja, Tipos_Movimientos, Tipo_Evento, Productos,
    Promos_Clientes, Estados, Historial_Puntos, Clientes, Promociones_Descuento
)
import math
from collections import Counter, defaultdict
from django.utils import timezone
from Auditoria.services import crear_registro

class DetalleVentaSerializer(serializers.ModelSerializer):
    def validate_cantidad_det_vent(self, value):
        if value <= 0:
            raise serializers.ValidationError('La cantidad debe ser mayor que cero.')
        return value

    def validate_precio_unitario_det_vent(self, value):
        if value < 0:
            raise serializers.ValidationError('El precio no puede ser negativo.')
        return value

    class Meta:
        model = Detalle_Ventas
        fields = ('producto_det_vent', 'cantidad_det_vent', 'precio_unitario_det_vent')
        read_only_fields = ('precio_unitario_det_vent',)

class VentaSerializer(serializers.ModelSerializer):
    detalles = DetalleVentaSerializer(many=True)
    codigo_cupon = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Ventas
        fields = (
            'id_venta',
            'cliente_venta',
            'empleado_venta',
            'caja_venta',
            'fecha_venta',
            'total_venta',
            'promo_aplicada',
            'estado_venta',
            'detalles',
            'codigo_cupon'
        )
        read_only_fields = (
            'fecha_venta',
            'total_venta',
            'empleado_venta',
        )

    @transaction.atomic
    def create(self, validated_data):
        detalles_data = validated_data.pop('detalles')
        promo_aplicada_id = validated_data.pop('promo_aplicada', None)
        codigo_cupon = validated_data.pop('codigo_cupon', None)
        cliente = validated_data.get('cliente_venta')

        if promo_aplicada_id and codigo_cupon:
            raise serializers.ValidationError("No se puede aplicar un cupón pre-existente y un código de cupón a la vez.")
        
        promo_aplicada_instance = None
        descuento = 0

        cantidades = Counter()
        productos = {}
        for detalle_data in detalles_data:
            producto = detalle_data['producto_det_vent']
            productos[producto.pk] = producto
            cantidades[producto.pk] += detalle_data['cantidad_det_vent']

        lotes_por_producto = defaultdict(list)
        lotes_bloqueados = list(
            Stocks.objects.select_for_update()
            .filter(
                producto_en_stock_id__in=cantidades,
                cantidad_actual_stock__gt=0,
                DELETE_Stock=False,
                producto_en_stock__DELETE_Prod=False,
            )
            .order_by(
                'producto_en_stock_id',
                'producto_en_stock__fecha_vencimiento_producto',
                'lote_stock',
                'id_stock',
            )
        )
        for lote in lotes_bloqueados:
            lotes_por_producto[lote.producto_en_stock_id].append(lote)

        for producto_id, cantidad_solicitada in cantidades.items():
            producto = productos[producto_id]
            cantidad_disponible = sum(
                lote.cantidad_actual_stock
                for lote in lotes_por_producto[producto_id]
            )
            if cantidad_disponible < cantidad_solicitada:
                raise serializers.ValidationError(
                    f"Stock insuficiente para: {producto.nombre_producto}"
                )

        total_venta = sum(
            (d.get('precio_unitario_det_vent', d['producto_det_vent'].precio_unitario_venta_producto) * d['cantidad_det_vent'])
            for d in detalles_data
        )
        validated_data['total_venta'] = total_venta

        if promo_aplicada_id:
            try:
                promo_aplicada_instance = Promos_Clientes.objects.select_for_update().select_related(
                    'cliente_promo_cli',
                    'cupon_descuento_promo_cli',
                    'estado_promo_cli',
                ).get(id_promo_cli=promo_aplicada_id.id_promo_cli)
            except Promos_Clientes.DoesNotExist:
                raise serializers.ValidationError("El cupón de cliente especificado no existe.")

            if promo_aplicada_instance.cliente_promo_cli != cliente:
                raise serializers.ValidationError("El cupón no pertenece al cliente.")
            
            try:
                estado_disponible = Estados.objects.get(nombre_estado='DISPONIBLE')
            except Estados.DoesNotExist:
                raise serializers.ValidationError("Estado 'DISPONIBLE' no encontrado.")

            if promo_aplicada_instance.estado_promo_cli != estado_disponible:
                raise serializers.ValidationError(f"El cupón no está disponible (estado: {promo_aplicada_instance.estado_promo_cli.nombre_estado}).")
            
            promo_desc = promo_aplicada_instance.cupon_descuento_promo_cli
            if promo_desc.fecha_inicio_promo_desc > timezone.localdate():
                raise serializers.ValidationError("El cupón todavía no está vigente.")
            if promo_desc.fecha_vencimiento_promo_desc < timezone.localdate():
                raise serializers.ValidationError("El cupón ha vencido.")
            if promo_desc.descuento_monto_promo_desc > 0:
                descuento = promo_desc.descuento_monto_promo_desc
            elif promo_desc.descuento_porcentaje_promo_desc > 0:
                descuento = (total_venta * promo_desc.descuento_porcentaje_promo_desc) / 100

            descuento = min(descuento, total_venta)
            
            validated_data['total_venta'] -= descuento
            validated_data['promo_aplicada'] = promo_aplicada_instance

        elif codigo_cupon:
            try:
                promo_desc = Promociones_Descuento.objects.get(nombre_promo_desc=codigo_cupon)
            except Promociones_Descuento.DoesNotExist:
                raise serializers.ValidationError("El código de cupón no es válido.")
            
            if promo_desc.fecha_vencimiento_promo_desc and promo_desc.fecha_vencimiento_promo_desc < timezone.now().date():
                raise serializers.ValidationError("El cupón ha vencido.")
            if promo_desc.fecha_inicio_promo_desc > timezone.localdate():
                raise serializers.ValidationError("El cupón todavía no está vigente.")

            # if promo_desc.puntos_requeridos_promo_desc > 0:
            #     if not cliente or cliente.puntos_actuales < promo_desc.puntos_requeridos_promo_desc:
            #         raise serializers.ValidationError("Puntos insuficientes para canjear este cupón.")
                
            #     puntos_anteriores = cliente.puntos_actuales
            #     cliente.puntos_actuales -= promo_desc.puntos_requeridos_promo_desc
            #     cliente.save()
            #     Historial_Puntos.objects.create(
            #         cliente=cliente, puntos_movidos=promo_desc.puntos_requeridos_promo_desc * -1,
            #         puntos_anteriores=puntos_anteriores, puntos_nuevos=cliente.puntos_actuales,
            #         tipo_movimiento='CANJEADOS'
            #     )

            try:
                estado_canjeado = Estados.objects.get(nombre_estado='CANJEADO')
            except Estados.DoesNotExist:
                raise serializers.ValidationError("Estado 'CANJEADO' no encontrado.")

            promo_aplicada_instance = Promos_Clientes.objects.create(
                cliente_promo_cli=cliente,
                cupon_descuento_promo_cli=promo_desc,
                estado_promo_cli=estado_canjeado
            )
            validated_data['promo_aplicada'] = promo_aplicada_instance

            if promo_desc.descuento_monto_promo_desc > 0:
                descuento = promo_desc.descuento_monto_promo_desc
            elif promo_desc.descuento_porcentaje_promo_desc > 0:
                descuento = (total_venta * promo_desc.descuento_porcentaje_promo_desc) / 100

            descuento = min(descuento, total_venta)
            
            validated_data['total_venta'] -= descuento

        venta = Ventas.objects.create(**validated_data)
        venta.descuento_aplicado = descuento
        # Si vuelto_entregado se envía en validated_data, se guardará automáticamente
        # ya que es un campo del modelo Ventas y está en validated_data.
        # Si no se envía, usará el default=Decimal('0.00')
        venta.save()

        for detalle_data in detalles_data:
            detalle_data['precio_unitario_det_vent'] = detalle_data['producto_det_vent'].precio_unitario_venta_producto
            Detalle_Ventas.objects.create(venta_det_vent=venta, **detalle_data)

        if promo_aplicada_id and promo_aplicada_instance:
            try:
                estado_canjeado = Estados.objects.get(nombre_estado='CANJEADO')
            except Estados.DoesNotExist:
                raise serializers.ValidationError("Estado 'CANJEADO' no encontrado.")
            promo_aplicada_instance.estado_promo_cli = estado_canjeado
            promo_aplicada_instance.save()

        # if neto_pagado > 0 and cliente:
        #     puntos_ganados = math.floor(neto_pagado / settings.PESOS_POR_PUNTO)
        #     if puntos_ganados > 0:
        #         puntos_anteriores = cliente.puntos_actuales
        #         cliente.puntos_actuales += puntos_ganados
        #         cliente.save()
        #         Historial_Puntos.objects.create(
        #             cliente=cliente, venta_origen=venta, puntos_movidos=puntos_ganados,
        #             puntos_anteriores=puntos_anteriores, puntos_nuevos=cliente.puntos_actuales,
        #             tipo_movimiento='GANADOS'
        #         )

        try:
            tipo_movimiento_venta = Tipos_Movimientos.objects.get(nombre_movimiento='VENTA')
        except Tipos_Movimientos.DoesNotExist:
            raise serializers.ValidationError("Tipo de movimiento 'VENTA' no encontrado.")

        for producto_id, cantidad_solicitada in cantidades.items():
            pendiente = cantidad_solicitada
            for lote in lotes_por_producto[producto_id]:
                if pendiente <= 0:
                    break
                cantidad_descontada = min(lote.cantidad_actual_stock, pendiente)
                stock_anterior = lote.cantidad_actual_stock
                lote.cantidad_actual_stock -= cantidad_descontada
                lote.save(update_fields=['cantidad_actual_stock'])
                Historial_Stock.objects.create(
                    cantidad_hstock=str(-cantidad_descontada),
                    stock_hs=lote,
                    stock_anterior_hstock=stock_anterior,
                    stock_nuevo_hstock=lote.cantidad_actual_stock,
                    tipo_movimiento_hs=tipo_movimiento_venta,
                    empleado_hs=venta.empleado_venta,
                    observaciones_hstock=f"Salida por venta ID: {venta.id_venta}",
                )
                pendiente -= cantidad_descontada

        caja = Cajas.objects.select_for_update().get(pk=venta.caja_venta_id)
        saldo_anterior_caja = caja.monto_teorico_caja
        monto_ingreso = venta.total_venta
        caja.monto_teorico_caja += monto_ingreso
        caja.save()
        tipo_evento_ingreso, _ = Tipo_Evento.objects.get_or_create(nombre_evento="INGRESO_VENTA")
        Historial_Caja.objects.create(
            caja_hc=caja, empleado_hc=venta.empleado_venta, tipo_event_caja=tipo_evento_ingreso,
            cantidad_movida_hcaja=monto_ingreso, saldo_anterior_hcaja=saldo_anterior_caja,
            nuevo_saldo_hcaja=caja.monto_teorico_caja, descripcion_hcaja=f"Ingreso por venta ID: {venta.id_venta}"
        )
        
        crear_registro(
            usuario=self.context['request'].user,
            accion='VENTA_NUEVA',
            detalles={
                'venta_id': venta.id_venta,
                'cliente': venta.cliente_venta.id_cliente if venta.cliente_venta else None,
                'total': str(venta.total_venta),
                'descuento': str(descuento),
                'items': venta.detalles.count()
            }
        )

        return venta
