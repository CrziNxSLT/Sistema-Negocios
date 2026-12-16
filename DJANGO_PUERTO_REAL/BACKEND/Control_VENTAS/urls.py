from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .pos import OperacionPOSView, CatalogoPOSView, ClientesPOSView
# Importa SOLO las vistas que pertenecen a Ventas
from .views import (
    VentaViewSet, 
    VentasDashboardView,
    VentaView
)


app_name = 'ventas'

# Router para la API
router = DefaultRouter()
router.register(r'ventas', VentaViewSet)

# URLs para las páginas web (plantillas de Django)
urlpatterns = [
    path('pos/', VentaView.as_view(), name='pos'),
    path('venta/', VentaView.as_view(), name='venta'),
    path('dashboard/', VentasDashboardView.as_view(), name='ventas_dashboard'),
]

# URLs para la API
api_urlpatterns = [
    path('pos/', OperacionPOSView.as_view(), name='pos-operacion'),
    path('pos/catalogo/', CatalogoPOSView.as_view(), name='pos-catalogo'),
    path('pos/clientes/', ClientesPOSView.as_view(), name='pos-clientes'),
    path('', include(router.urls)), 
]
