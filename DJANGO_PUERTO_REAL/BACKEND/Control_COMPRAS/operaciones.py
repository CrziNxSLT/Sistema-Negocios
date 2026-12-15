"""Compras pendientes y recepción de mercadería desde la interfaz."""
import hashlib
import json
from decimal import Decimal
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsManager
from Control_VENTAS.pos import empleado_activo
from HOME.models import (Compras, Detalle_Compras, Estados, Historial_Stock, Productos,
                         Proveedores, Stocks, Tipos_Movimientos)
from Auditoria.services import crear_registro
from .models import OperacionCompra


class ProveedorEntrada(serializers.ModelSerializer):
    class Meta:
        model = Proveedores
        fields = ('id_proveedor', 'nombre_proveedor', 'razon_social_proveedor', 'telefono_proveedor',
                  'cuit_proveedor', 'correo_proveedor')
        read_only_fields = ('id_proveedor',)

    def validate_cuit_proveedor(self, value):
        qs = Proveedores.objects.filter(cuit_proveedor=value, DELETE_Prov=False)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('El identificador ya está registrado.')
        return value

    def create(self, validated_data):
        activo = Estados.objects.filter(nombre_estado='ACTIVO', DELETE_Est=False).first()
        if not activo:
            raise serializers.ValidationError('Prepara el estado ACTIVO.')
        return Proveedores.objects.create(estado_proveedor=activo, **validated_data)


class ProveedoresOperativosView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        qs = Proveedores.objects.filter(DELETE_Prov=False)
        if q:
            qs = qs.filter(nombre_proveedor__icontains=q)
        return Response(ProveedorEntrada(qs.order_by('nombre_proveedor')[:100], many=True).data)

    def post(self, request):
        entrada = ProveedorEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        return Response(ProveedorEntrada(entrada.save()).data, status=status.HTTP_201_CREATED)

    def put(self, request, pk=None):
        if pk is None:
            return Response(status=status.HTTP_405_METHOD_NOT_ALLOWED)
        proveedor = Proveedores.objects.filter(pk=pk, DELETE_Prov=False).first()
        if not proveedor:
            return Response(status=status.HTTP_404_NOT_FOUND)
        entrada = ProveedorEntrada(proveedor, data=request.data)
        entrada.is_valid(raise_exception=True)
        return Response(ProveedorEntrada(entrada.save()).data)


class CatalogoCompraView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        from django.db.models import Q
        qs = Productos.objects.filter(DELETE_Prod=False)
        if q:
            qs = qs.filter(Q(nombre_producto__icontains=q) | Q(barcode__icontains=q))
        return Response([{'id': p.pk, 'nombre': p.nombre_producto, 'costo': str(p.precio_unitario_compra_producto)}
                         for p in qs.order_by('nombre_producto')[:100]])


class ItemCompra(serializers.Serializer):
    producto = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1, max_value=100000)
    precio = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))


class EntradaCompra(serializers.Serializer):
    clave = serializers.UUIDField()
    proveedor = serializers.IntegerField(min_value=1)
    items = ItemCompra(many=True, allow_empty=False, max_length=100)
    fecha_limite = serializers.DateTimeField(required=False, allow_null=True)

    def validate_items(self, items):
        if len({x['producto'] for x in items}) != len(items):
            raise serializers.ValidationError('No repitas productos.')
        return items


def compra_resumen(compra):
    return {'id': compra.pk, 'proveedor': compra.proveedor_compra.nombre_proveedor,
            'fecha': compra.fecha_compra, 'estado': compra.estado_compra.nombre_estado,
            'total': str(compra.total_compra),
            'items': [{'producto': d.producto_dt_comp.nombre_producto, 'cantidad': d.cant_det_comp,
                       'precio': str(d.precio_unidad_det_comp)} for d in compra.detalles.all()]}


class ComprasOperativasView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        compras = Compras.objects.filter(DELETE_Comp=False).select_related(
            'proveedor_compra', 'estado_compra').prefetch_related('detalles__producto_dt_comp').order_by('-pk')[:100]
        return Response([compra_resumen(c) for c in compras])

    @transaction.atomic
    def post(self, request):
        entrada = EntradaCompra(data=request.data)
        entrada.is_valid(raise_exception=True)
        data = entrada.validated_data
        items = sorted(data['items'], key=lambda x: x['producto'])
        huella = hashlib.sha256(json.dumps({'proveedor': data['proveedor'], 'items': items,
            'fecha_limite': str(data.get('fecha_limite'))}, sort_keys=True, default=str).encode()).hexdigest()
        op, _ = OperacionCompra.objects.get_or_create(clave=data['clave'],
            defaults={'usuario': request.user, 'huella': huella})
        op = OperacionCompra.objects.select_for_update().get(pk=op.pk)
        if op.usuario_id != request.user.pk or op.huella != huella:
            raise serializers.ValidationError({'detail': 'La clave corresponde a otra compra.'})
        if op.compra_id:
            return Response(compra_resumen(op.compra))
        proveedor = Proveedores.objects.filter(pk=data['proveedor'], DELETE_Prov=False).first()
        productos = {p.pk: p for p in Productos.objects.filter(pk__in=[x['producto'] for x in items], DELETE_Prod=False)}
        pendiente = Estados.objects.filter(nombre_estado='PENDIENTE', DELETE_Est=False).first()
        if not proveedor or len(productos) != len(items) or not pendiente:
            raise serializers.ValidationError({'detail': 'Proveedor, productos o estado pendiente no disponibles.'})
        total = sum((x['precio'] * x['cantidad'] for x in items), Decimal('0'))
        if total > Decimal('99999999.99'):
            raise serializers.ValidationError({'items': 'El total supera el máximo permitido.'})
        compra = Compras.objects.create(proveedor_compra=proveedor, estado_compra=pendiente,
                                         total_compra=total, fecha_limite=data.get('fecha_limite'))
        for x in items:
            Detalle_Compras.objects.create(compra_dt_comp=compra, producto_dt_comp=productos[x['producto']],
                cant_det_comp=x['cantidad'], precio_unidad_det_comp=x['precio'])
        op.compra = compra
        op.save(update_fields=['compra'])
        crear_registro(usuario=request.user, accion='COMPRA_NUEVA', detalles={'compra_id': compra.pk, 'total': str(total)})
        return Response(compra_resumen(compra), status=status.HTTP_201_CREATED)


class RecibirCompraView(APIView):
    permission_classes = [IsManager]

    @transaction.atomic
    def post(self, request, pk):
        empleado = empleado_activo(request.user)
        compra = Compras.objects.select_for_update().filter(pk=pk, DELETE_Comp=False).first()
        if not compra:
            return Response({'detail': 'Compra no encontrada.'}, status=status.HTTP_404_NOT_FOUND)
        if compra.estado_compra.nombre_estado == 'RECIBIDA':
            return Response(compra_resumen(compra))
        if compra.estado_compra.nombre_estado != 'PENDIENTE':
            raise serializers.ValidationError({'detail': 'Solo se reciben compras pendientes.'})
        recibida = Estados.objects.filter(nombre_estado='RECIBIDA', DELETE_Est=False).first()
        tipo = Tipos_Movimientos.objects.filter(nombre_movimiento='COMPRA A PROVEEDOR', DELETE_TM=False).first()
        detalles = list(compra.detalles.filter(DELETE_Det_Comp=False).order_by('producto_dt_comp_id'))
        if not recibida or not tipo or not detalles:
            raise serializers.ValidationError({'detail': 'Faltan referencias o detalles de compra.'})
        ids = sorted({d.producto_dt_comp_id for d in detalles})
        list(Productos.objects.select_for_update().filter(pk__in=ids).order_by('pk'))
        for d in detalles:
            stocks = list(Stocks.objects.select_for_update().filter(producto_en_stock_id=d.producto_dt_comp_id,
                                                                      DELETE_Stock=False).order_by('pk')[:2])
            if len(stocks) > 1:
                raise serializers.ValidationError({'detail': 'El producto tiene varios lotes. Requiere recepción por lote.'})
            stock = stocks[0] if stocks else Stocks.objects.create(producto_en_stock_id=d.producto_dt_comp_id,
                cantidad_actual_stock=0, lote_stock=1, observaciones_stock='Recepción de compra')
            anterior = stock.cantidad_actual_stock
            if anterior + d.cant_det_comp > 2147483647:
                raise serializers.ValidationError({'detail': 'Stock fuera de rango.'})
            stock.cantidad_actual_stock += d.cant_det_comp
            stock.save(update_fields=['cantidad_actual_stock'])
            Historial_Stock.objects.create(stock_hs=stock, empleado_hs=empleado, tipo_movimiento_hs=tipo,
                cantidad_hstock=str(d.cant_det_comp), stock_anterior_hstock=anterior,
                stock_nuevo_hstock=stock.cantidad_actual_stock, observaciones_hstock=f'Compra #{compra.pk}')
        compra.estado_compra = recibida
        compra.save(update_fields=['estado_compra'])
        crear_registro(usuario=request.user, accion='COMPRA_RECIBIDA', detalles={'compra_id': compra.pk})
        return Response(compra_resumen(compra))
