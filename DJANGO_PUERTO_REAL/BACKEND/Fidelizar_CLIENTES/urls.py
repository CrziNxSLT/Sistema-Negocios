from django.urls import path, include
from .clientes_operativos import CatalogoClienteView, ClientesOperativosView, MiPerfilView
from rest_framework.routers import DefaultRouter
from .views import (  
    HistorialPuntosViewSet, 
    ClientesViewSet, 
    load_points_qr,
    FidelizacionDashboardView,
    ClientePerfilView,
    ClienteListView
)

# Router para la API
router = DefaultRouter()
router.register(r'historial-puntos', HistorialPuntosViewSet)
router.register(r'clientes', ClientesViewSet)

# URLs para las páginas web (plantillas de Django)
urlpatterns = [
    path('dashboard/', FidelizacionDashboardView.as_view(), name='fidelizacion_dashboard'),
    path('cliente/<int:cliente_id>/', ClientePerfilView.as_view(), name='cliente_perfil'),
    path('clientes/', ClienteListView.as_view(), name='cliente_lista'),
]

# URLs para la API
api_urlpatterns = [
    path('gestion-clientes/', ClientesOperativosView.as_view()),
    path('gestion-clientes/<int:pk>/', ClientesOperativosView.as_view()),
    path('mi-perfil/', MiPerfilView.as_view()),
    path('catalogo/', CatalogoClienteView.as_view()),
    path('', include(router.urls)),
    path('load_points_qr/', load_points_qr, name='load_points_qr'),
]
