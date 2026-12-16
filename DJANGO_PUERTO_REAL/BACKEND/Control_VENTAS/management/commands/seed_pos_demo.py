import secrets
from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from Control_VENTAS.referencias import preparar_referencias
from Abrir_Cerrar_CAJA.services import abrir_caja_service
from HOME.models import Categorias_Productos, Clientes, Empleados, Estados, Productos, Stocks, Proveedores


class Command(BaseCommand):
    help = 'Carga datos ficticios en la base SQLite de demostración.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not getattr(settings, 'DEMO_POS_ENABLED', False):
            raise CommandError('Usa exclusivamente DJANGO_PUERTO_REAL.demo_settings.')
        if get_user_model().objects.filter(username__in=['demo_cajero', 'demo_cliente', 'demo_jefe']).exists():
            raise CommandError('Las cuentas de demostración ya existen. No se modificaron sus claves.')
        preparar_referencias()
        User = get_user_model()
        password = secrets.token_urlsafe(18)
        cajero = User.objects.create_user(username='demo_cajero', password=password, first_name='Cajero Demo')
        cajero.perfil.rol = 'EMPLEADO'
        cajero.perfil.save()
        empleado = Empleados.objects.create(user_empleado=cajero, dni_empleado='DEMO', telefono_empleado='')
        clave_cliente, clave_jefe = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
        usuario = User.objects.create_user(username='demo_cliente', password=clave_cliente, first_name='Cliente Demo')
        Clientes.objects.create(user_cliente=usuario, dni_cliente='DEMO', telefono_cliente='')
        jefe = User.objects.create_user(username='demo_jefe', password=clave_jefe, first_name='Jefe Demo')
        jefe.perfil.rol = 'JEFE'
        jefe.perfil.save()
        Empleados.objects.create(user_empleado=jefe, dni_empleado='DEMO-JEFE', telefono_empleado='')
        categoria, _ = Categorias_Productos.objects.get_or_create(nombre_categoria='Demostración')
        estado = Estados.objects.get(nombre_estado='COMPLETADA')
        producto = Productos.objects.create(nombre_producto='Producto Demo', descripcion_producto='Ejemplo',
            precio_unitario_compra_producto=Decimal('10.00'), precio_unitario_venta_producto=Decimal('15.00'),
            categoria_producto=categoria, estado_producto=estado)
        Stocks.objects.create(producto_en_stock=producto, cantidad_actual_stock=20, lote_stock=1, observaciones_stock='Demo')
        Proveedores.objects.get_or_create(cuit_proveedor='DEMO', defaults={'nombre_proveedor': 'Proveedor Demo',
            'razon_social_proveedor': 'Proveedor Demo', 'telefono_proveedor': '000',
            'correo_proveedor': 'proveedor@example.com', 'estado_proveedor': Estados.objects.get(nombre_estado='ACTIVO')})
        abrir_caja_service(Decimal('100.00'), 'Demostración', empleado)
        self.stdout.write(f'Usuario demo_cajero, contraseña temporal {password}')
        self.stdout.write(f'Usuario demo_jefe, contraseña temporal {clave_jefe}')
        self.stdout.write(f'Usuario demo_cliente, contraseña temporal {clave_cliente}')

