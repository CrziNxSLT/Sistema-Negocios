"""Resumen de ventas completadas y compras recibidas por período."""
from datetime import datetime, time, timedelta
from django.db.models import Sum, Count
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsManager
from HOME.models import Ventas, Compras, Detalle_Ventas


class ResumenOperativoView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        try:
            inicio = parse_date(request.query_params.get('desde', ''))
            fin = parse_date(request.query_params.get('hasta', ''))
            if not inicio or not fin or fin < inicio or (fin - inicio).days > 366:
                raise ValueError
            desde = timezone.make_aware(datetime.combine(inicio, time.min))
            hasta = timezone.make_aware(datetime.combine(fin + timedelta(days=1), time.min))
        except (ValueError, OverflowError):
            raise serializers.ValidationError({'detail': 'Indica fechas válidas, con un máximo de 367 días.'})
        ventas = Ventas.objects.filter(DELETE_Vent=False, estado_venta__nombre_estado='COMPLETADA',
                                      fecha_venta__gte=desde, fecha_venta__lt=hasta)
        compras = Compras.objects.filter(DELETE_Comp=False, estado_compra__nombre_estado='RECIBIDA',
                                        fecha_compra__gte=desde, fecha_compra__lt=hasta)
        ventas_total = ventas.aggregate(total=Sum('total_venta'), cantidad=Count('pk'))
        compras_total = compras.aggregate(total=Sum('total_compra'), cantidad=Count('pk'))
        top = (Detalle_Ventas.objects.filter(venta_det_vent__in=ventas, DELETE_Det_Vent=False)
               .values('producto_det_vent__nombre_producto')
               .annotate(unidades=Sum('cantidad_det_vent'), total=Sum('subtotal_det_vent'))
               .order_by('-total')[:10])
        return Response({'ventas': f"{ventas_total['total'] or 0:.2f}", 'tickets': ventas_total['cantidad'],
                         'compras_recibidas': f"{compras_total['total'] or 0:.2f}", 'compras': compras_total['cantidad'],
                         'productos': [{'nombre': x['producto_det_vent__nombre_producto'], 'unidades': x['unidades'],
                                        'total': str(x['total'])} for x in top]})
