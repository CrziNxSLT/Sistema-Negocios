from celery import shared_task
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce
from .models import Productos


@shared_task
def revisar_stock_bajo():
    """Return IDs and quantities for active products at or below their threshold."""
    products = (
        Productos.objects.filter(DELETE_Prod=False)
        .annotate(total_stock=Coalesce(
            Sum('stocks__cantidad_actual_stock', filter=Q(stocks__DELETE_Stock=False)), 0
        ))
        .filter(total_stock__lte=F('low_stock_threshold'))
        .order_by('id_producto')
        .values('id_producto', 'total_stock')
    )
    return list(products)
