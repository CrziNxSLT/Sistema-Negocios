from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from autenticacion.models import Perfil
from decimal import Decimal
from Control_VENTAS.referencias import preparar_referencias
from HOME.models import Categorias_Productos, Clientes, Empleados, Estados, Productos, Stocks, Historial_Caja, Proveedores
from Abrir_Cerrar_CAJA.services import abrir_caja_service


class Command(BaseCommand):
    help = 'Crea cuentas ficticias exclusivamente en la base aislada de E2E.'

    def handle(self, *args, **options):
        if not getattr(settings, 'E2E_ENABLED', False):
            raise CommandError('Usa la configuración e2e_settings.')
        for role in ('JEFE', 'EMPLEADO', 'CLIENTE'):
            user, _ = get_user_model().objects.get_or_create(username=f'e2e_{role.lower()}')
            user.set_password('e2e-test-password')
            user.save()
            Perfil.objects.filter(usuario=user).update(rol=role)
        preparar_referencias()
        cajero = get_user_model().objects.get(username='e2e_empleado')
        jefe = get_user_model().objects.get(username='e2e_jefe')
        Empleados.objects.get_or_create(user_empleado=jefe, defaults={'dni_empleado': 'E2E-JEFE', 'telefono_empleado': ''})
        Proveedores.objects.get_or_create(cuit_proveedor='E2E', defaults={
            'nombre_proveedor': 'Proveedor E2E', 'razon_social_proveedor': 'Proveedor E2E',
            'telefono_proveedor': '123', 'correo_proveedor': 'proveedor@example.com',
            'estado_proveedor': Estados.objects.get(nombre_estado='ACTIVO')})
        empleado, _ = Empleados.objects.get_or_create(user_empleado=cajero,
            defaults={'dni_empleado': 'E2E', 'telefono_empleado': ''})
        cliente = get_user_model().objects.get(username='e2e_cliente')
        Clientes.objects.get_or_create(user_cliente=cliente, defaults={'dni_cliente': 'E2E', 'telefono_cliente': ''})
        categoria, _ = Categorias_Productos.objects.get_or_create(nombre_categoria='E2E')
        producto, _ = Productos.objects.get_or_create(nombre_producto='Producto E2E', defaults={
            'descripcion_producto': 'Prueba', 'precio_unitario_compra_producto': Decimal('10.00'),
            'precio_unitario_venta_producto': Decimal('15.00'), 'categoria_producto': categoria,
            'estado_producto': Estados.objects.get(nombre_estado='COMPLETADA'),
        })
        Stocks.objects.update_or_create(producto_en_stock=producto, lote_stock=1,
            defaults={'cantidad_actual_stock': 100, 'observaciones_stock': 'E2E'})
        if not Historial_Caja.objects.filter(empleado_hc=empleado, caja_hc__estado_caja__nombre_estado='ABIERTO').exists():
            abrir_caja_service(Decimal('100.00'), 'E2E', empleado)
