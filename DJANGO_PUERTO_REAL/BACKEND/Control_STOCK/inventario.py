"""Consulta por lote y ajustes de inventario con empleado autenticado."""
from django.db import transaction
from django.db.models import Q
from rest_framework import pagination, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsManager, IsOperationalUser
from Control_VENTAS.pos import empleado_activo
from HOME.models import Historial_Stock, Stocks, Tipos_Movimientos


class Ajuste(serializers.Serializer):
    stock = serializers.IntegerField(min_value=1)
    cantidad = serializers.IntegerField(min_value=-100000, max_value=100000)
    motivo = serializers.CharField(max_length=300)

    def validate_cantidad(self, value):
        if value == 0:
            raise serializers.ValidationError('La cantidad debe ser distinta de cero.')
        return value


class PaginaInventario(pagination.PageNumberPagination):
    page_size = 50


class InventarioView(APIView):
    permission_classes = [IsOperationalUser]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        stocks = Stocks.objects.filter(DELETE_Stock=False, producto_en_stock__DELETE_Prod=False).select_related('producto_en_stock')
        if q:
            stocks = stocks.filter(Q(producto_en_stock__nombre_producto__icontains=q) |
                                   Q(producto_en_stock__barcode__icontains=q))
        pagina = PaginaInventario()
        items = pagina.paginate_queryset(stocks.order_by('producto_en_stock__nombre_producto', 'pk'), request, view=self)
        data = [{'id': s.pk, 'producto': s.producto_en_stock.nombre_producto, 'lote': s.lote_stock,
                 'cantidad': s.cantidad_actual_stock, 'umbral': s.producto_en_stock.low_stock_threshold}
                for s in items]
        return pagina.get_paginated_response(data)


class AjusteInventarioView(APIView):
    permission_classes = [IsManager]

    @transaction.atomic
    def post(self, request):
        empleado = empleado_activo(request.user)
        entrada = Ajuste(data=request.data)
        entrada.is_valid(raise_exception=True)
        data = entrada.validated_data
        stock = Stocks.objects.select_for_update().filter(pk=data['stock'], DELETE_Stock=False,
                                                          producto_en_stock__DELETE_Prod=False).first()
        if not stock:
            return Response({'detail': 'Lote no disponible.'}, status=status.HTTP_404_NOT_FOUND)
        tipo = Tipos_Movimientos.objects.filter(nombre_movimiento='MOV_STOCK_AJUSTE').first()
        if not tipo:
            raise serializers.ValidationError({'detail': 'Falta el tipo MOV_STOCK_AJUSTE.'})
        anterior = stock.cantidad_actual_stock
        nuevo = anterior + data['cantidad']
        if not 0 <= nuevo <= 2147483647:
            raise serializers.ValidationError({'cantidad': 'El stock resultante está fuera de rango.'})
        stock.cantidad_actual_stock = nuevo
        stock.save(update_fields=['cantidad_actual_stock'])
        Historial_Stock.objects.create(cantidad_hstock=str(abs(data['cantidad'])), stock_hs=stock,
                                       empleado_hs=empleado, tipo_movimiento_hs=tipo,
                                       stock_anterior_hstock=anterior, stock_nuevo_hstock=nuevo,
                                       observaciones_hstock=data['motivo'])
        return Response({'id': stock.pk, 'cantidad': nuevo})
