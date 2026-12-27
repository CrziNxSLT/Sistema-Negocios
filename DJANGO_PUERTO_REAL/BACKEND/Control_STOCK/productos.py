"""Alta y edición de productos y categorías desde la interfaz."""
from datetime import datetime, time
from decimal import Decimal
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsManager
from HOME.models import Categorias_Productos, Estados, Productos
from .inventario import PaginaInventario

CODIGO_REPETIDO = 'Otro producto ya usa ese código de barras.'


class CategoriaEntrada(serializers.Serializer):
    nombre = serializers.CharField(max_length=150)

    def validate_nombre(self, value):
        if Categorias_Productos.objects.filter(nombre_categoria__iexact=value, DELETE_CateP=False).exists():
            raise serializers.ValidationError('La categoría ya existe.')
        return value


class ProductoEntrada(serializers.Serializer):
    nombre = serializers.CharField(max_length=200)
    descripcion = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    categoria = serializers.PrimaryKeyRelatedField(
        queryset=Categorias_Productos.objects.filter(DELETE_CateP=False))
    costo = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal('0'))
    precio = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=Decimal('0.01'))
    umbral = serializers.IntegerField(min_value=0, max_value=1000000, required=False, default=0)
    codigo = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True, default=None)
    vencimiento = serializers.DateField(required=False, allow_null=True, default=None)

    def validate_codigo(self, value):
        # El código es único en la base, también frente a productos dados de baja.
        if not value:
            return None
        repetidos = Productos.objects.filter(barcode=value)
        if self.instance:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError(CODIGO_REPETIDO)
        return value

    def _campos(self, data):
        vence = data['vencimiento']
        return {
            'nombre_producto': data['nombre'], 'descripcion_producto': data['descripcion'],
            'categoria_producto': data['categoria'], 'precio_unitario_compra_producto': data['costo'],
            'precio_unitario_venta_producto': data['precio'], 'low_stock_threshold': data['umbral'],
            'barcode': data['codigo'],
            # Se puede vender durante todo el día indicado.
            'fecha_vencimiento_producto': timezone.make_aware(datetime.combine(vence, time(23, 59, 59))) if vence else None,
        }

    def create(self, data):
        activo = Estados.objects.filter(nombre_estado='ACTIVO', DELETE_Est=False).first()
        if not activo:
            raise serializers.ValidationError({'detail': 'Prepara el estado ACTIVO.'})
        return Productos.objects.create(estado_producto=activo, **self._campos(data))

    def update(self, producto, data):
        campos = self._campos(data)
        for campo, valor in campos.items():
            setattr(producto, campo, valor)
        producto.save(update_fields=list(campos))
        return producto


def resumen(producto, stock):
    vence = producto.fecha_vencimiento_producto
    return {'id': producto.pk, 'nombre': producto.nombre_producto, 'descripcion': producto.descripcion_producto,
            'categoria': producto.categoria_producto_id, 'categoria_nombre': producto.categoria_producto.nombre_categoria,
            'costo': str(producto.precio_unitario_compra_producto), 'precio': str(producto.precio_unitario_venta_producto),
            'umbral': producto.low_stock_threshold, 'codigo': producto.barcode or '',
            'vencimiento': timezone.localtime(vence).date().isoformat() if vence else None, 'stock': stock or 0}


def con_stock():
    return Productos.objects.filter(DELETE_Prod=False).select_related('categoria_producto').annotate(
        existencias=Sum('stocks__cantidad_actual_stock', filter=Q(stocks__DELETE_Stock=False)))


def guardar(entrada):
    entrada.is_valid(raise_exception=True)
    try:
        with transaction.atomic():
            producto = entrada.save()
    except IntegrityError as exc:
        raise serializers.ValidationError({'codigo': CODIGO_REPETIDO}) from exc
    producto = con_stock().get(pk=producto.pk)
    return resumen(producto, producto.existencias)


class ProductosOperativosView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        productos = con_stock()
        if q:
            productos = productos.filter(Q(nombre_producto__icontains=q) | Q(barcode__icontains=q))
        pagina = PaginaInventario()
        items = pagina.paginate_queryset(productos.order_by('nombre_producto', 'pk'), request, view=self)
        return pagina.get_paginated_response([resumen(p, p.existencias) for p in items])

    def post(self, request):
        return Response(guardar(ProductoEntrada(data=request.data)), status=status.HTTP_201_CREATED)


class ProductoOperativoView(APIView):
    permission_classes = [IsManager]

    @transaction.atomic
    def put(self, request, pk):
        producto = Productos.objects.select_for_update().filter(pk=pk, DELETE_Prod=False).first()
        if not producto:
            return Response({'detail': 'Producto no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(guardar(ProductoEntrada(producto, data=request.data)))


class CategoriasOperativasView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        return Response([{'id': c.pk, 'nombre': c.nombre_categoria} for c in
                         Categorias_Productos.objects.filter(DELETE_CateP=False).order_by('nombre_categoria', 'pk')])

    def post(self, request):
        entrada = CategoriaEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        categoria = Categorias_Productos.objects.create(nombre_categoria=entrada.validated_data['nombre'])
        return Response({'id': categoria.pk, 'nombre': categoria.nombre_categoria}, status=status.HTTP_201_CREATED)
