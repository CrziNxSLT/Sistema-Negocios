"""Punto de venta en efectivo para usuarios operativos."""
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsOperationalUser
from HOME.models import (
    Cajas, Clientes, Estados, Historial_Caja, Metodos_Pago, Productos,
    Stocks, Tipos_Movimientos, Venta_MetodoPago,
)
from .models import OperacionPOS
from .serializers import VentaSerializer


class ItemPOS(serializers.Serializer):
    producto = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=1, max_value=100000)


class VentaPOSInput(serializers.Serializer):
    clave = serializers.UUIDField()
    cliente = serializers.IntegerField(min_value=1)
    items = ItemPOS(many=True, allow_empty=False, max_length=100)
    efectivo = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))
    total_esperado = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0.01'))

    def validate_items(self, items):
        if len({item['producto'] for item in items}) != len(items):
            raise serializers.ValidationError('No repitas productos.')
        return items


def empleado_activo(user):
    empleado = getattr(user, 'empleado', None)
    if not empleado or empleado.DELETE_Emple or empleado.fecha_baja_empleado:
        raise serializers.ValidationError({'detail': 'El usuario necesita un empleado activo.'})
    return empleado


def caja_abierta(empleado, lock=False):
    ids = Historial_Caja.objects.filter(
        empleado_hc=empleado, tipo_event_caja__nombre_evento='APERTURA',
        DELETE_Hcaja=False,
    ).values('caja_hc_id')
    cajas = Cajas.objects.filter(
        pk__in=ids, estado_caja__nombre_estado='ABIERTO', DELETE_Caja=False,
    ).order_by('pk')
    if lock:
        cajas = cajas.select_for_update()
    found = list(cajas[:2])
    if len(found) != 1:
        raise serializers.ValidationError({'detail': 'Se requiere una única caja abierta para este empleado.'})
    return found[0]


def catalogo():
    stock_activo = Q(
        stocks__DELETE_Stock=False,
        stocks__cantidad_actual_stock__gt=0,
    )
    return (Productos.objects.filter(DELETE_Prod=False)
        .filter(Q(fecha_vencimiento_producto__isnull=True) | Q(fecha_vencimiento_producto__gt=timezone.now()))
        .annotate(
            lotes=Count('stocks', filter=stock_activo),
            disponible=Sum('stocks__cantidad_actual_stock', filter=stock_activo),
        )
        .filter(lotes__gt=0, disponible__gt=0, precio_unitario_venta_producto__gt=0))


class OperacionPOSView(APIView):
    permission_classes = [IsOperationalUser]

    def get(self, request):
        caja = caja_abierta(empleado_activo(request.user))
        return Response({'caja': caja.pk})

    @transaction.atomic
    def post(self, request):
        entrada = VentaPOSInput(data=request.data)
        entrada.is_valid(raise_exception=True)
        data = entrada.validated_data
        empleado = empleado_activo(request.user)
        huella = hashlib.sha256(json.dumps({
            'cliente': data['cliente'], 'items': sorted(data['items'], key=lambda x: x['producto']),
            'efectivo': str(data['efectivo']), 'total_esperado': str(data['total_esperado']),
        }, sort_keys=True).encode()).hexdigest()
        operacion, _ = OperacionPOS.objects.get_or_create(
            clave=data['clave'], defaults={'usuario': request.user, 'huella': huella}
        )
        operacion = OperacionPOS.objects.select_for_update().get(pk=operacion.pk)
        if operacion.usuario_id != request.user.pk or operacion.huella != huella:
            raise serializers.ValidationError({'detail': 'La clave ya corresponde a otra operación.'})
        if operacion.venta_id:
            return Response({'id_venta': operacion.venta_id, 'total': str(operacion.venta.total_venta),
                             'vuelto': str(operacion.venta.vuelto_entregado)}, status=status.HTTP_200_OK)

        caja_id = caja_abierta(empleado).pk
        cliente = Clientes.objects.filter(pk=data['cliente'], DELETE_Cli=False, user_cliente__is_active=True).first()
        if not cliente:
            raise serializers.ValidationError({'cliente': 'Cliente no disponible.'})
        ids = sorted(item['producto'] for item in data['items'])
        # Bloquear los productos y sus existencias en orden estable.
        productos = {p.pk: p for p in Productos.objects.select_for_update().filter(pk__in=ids).order_by('pk')}
        cantidades = {item['producto']: item['cantidad'] for item in data['items']}
        disponibles = set(catalogo().filter(pk__in=ids).values_list('pk', flat=True))
        if disponibles != set(ids):
            raise serializers.ValidationError({'items': 'Hay productos no disponibles.'})
        stocks = list(
            Stocks.objects.select_for_update()
            .filter(
                producto_en_stock_id__in=ids,
                producto_en_stock__DELETE_Prod=False,
                cantidad_actual_stock__gt=0,
                DELETE_Stock=False,
            )
            .order_by(
                'producto_en_stock_id',
                'producto_en_stock__fecha_vencimiento_producto',
                'lote_stock',
                'id_stock',
            )
        )
        lotes_por_producto = defaultdict(list)
        for stock in stocks:
            lotes_por_producto[stock.producto_en_stock_id].append(stock)
        if any(
            sum(lote.cantidad_actual_stock for lote in lotes_por_producto[producto_id]) < cantidad
            for producto_id, cantidad in cantidades.items()
        ):
            raise serializers.ValidationError({'items': 'Stock insuficiente.'})
        total = sum((productos[pk].precio_unitario_venta_producto * cantidades[pk] for pk in ids), Decimal('0.00'))
        if total > Decimal('99999999.99'):
            raise serializers.ValidationError({'items': 'El total supera el máximo permitido.'})
        if total != data['total_esperado']:
            raise serializers.ValidationError({'total_esperado': 'Cambió el precio. Actualiza el carrito antes de cobrar.'})
        if data['efectivo'] < total:
            raise serializers.ValidationError({'efectivo': 'El efectivo es insuficiente.'})
        caja = caja_abierta(empleado, lock=True)
        if caja.pk != caja_id:
            raise serializers.ValidationError({'detail': 'La caja abierta cambió. Actualiza el punto de venta.'})
        estado = Estados.objects.filter(nombre_estado='COMPLETADA', DELETE_Est=False).first()
        metodo = Metodos_Pago.objects.filter(nombre_metodo='EFECTIVO', DELETE_Met=False).first()
        if not estado or not metodo or not Tipos_Movimientos.objects.filter(nombre_movimiento='VENTA').exists():
            raise serializers.ValidationError({'detail': 'Faltan los datos de referencia del punto de venta.'})
        serializer = VentaSerializer(data={
            'cliente_venta': cliente.pk, 'empleado_venta': empleado.pk, 'caja_venta': caja.pk,
            'estado_venta': estado.pk, 'detalles': [
                {'producto_det_vent': pk, 'cantidad_det_vent': cantidades[pk],
                 'precio_unitario_det_vent': str(productos[pk].precio_unitario_venta_producto)}
                for pk in ids
            ],
        }, context={'request': request})
        serializer.is_valid(raise_exception=True)
        vuelto = data['efectivo'] - total
        venta = serializer.save(empleado_venta=empleado, vuelto_entregado=vuelto)
        Venta_MetodoPago.objects.create(venta_vent_metpag=venta, metodopago_vent_metpag=metodo)
        operacion.venta = venta
        operacion.save(update_fields=['venta'])
        return Response({'id_venta': venta.pk, 'total': str(venta.total_venta), 'vuelto': str(vuelto)},
                        status=status.HTTP_201_CREATED)


class CatalogoPOSView(APIView):
    permission_classes = [IsOperationalUser]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        productos = catalogo()
        if q:
            productos = productos.filter(Q(nombre_producto__icontains=q) | Q(barcode__icontains=q))
        return Response([{'id': p.pk, 'nombre': p.nombre_producto, 'precio': str(p.precio_unitario_venta_producto),
                          'stock': p.disponible} for p in productos.order_by('nombre_producto', 'pk')[:100]])


class ClientesPOSView(APIView):
    permission_classes = [IsOperationalUser]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        if len(q) < 2:
            return Response([])
        clientes = Clientes.objects.filter(DELETE_Cli=False, user_cliente__is_active=True).filter(
            Q(user_cliente__username__icontains=q) | Q(user_cliente__first_name__icontains=q)
            | Q(user_cliente__last_name__icontains=q)
        ).select_related('user_cliente').order_by('pk')[:20]
        return Response([{'id': c.pk, 'nombre': c.user_cliente.get_full_name() or c.user_cliente.username}
                         for c in clientes])

