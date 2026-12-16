from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from HOME.models import (Clientes, Tipos_Estados, Estados, Categorias_Productos,
                         Productos, Stocks, Empleados, Cajas, Tipos_Movimientos, Ventas)


class AccessTests(APITestCase):
    def make_user(self, username, role):
        user = get_user_model().objects.create_user(username=username, password='test-password')
        user.perfil.rol = role
        user.perfil.save()
        return user, Token.objects.create(user=user)

    def authorize(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def test_financial_reports_require_manager(self):
        url = '/analisis/api/report/financial/'
        self.assertEqual(self.client.get(url).status_code, 401)
        _, employee = self.make_user('employee', 'EMPLEADO')
        self.authorize(employee)
        self.assertEqual(self.client.get(url).status_code, 403)
        _, manager = self.make_user('manager', 'JEFE')
        self.authorize(manager)
        self.assertEqual(self.client.get(url).status_code, 400)

    def test_stock_adjustment_requires_manager(self):
        url = '/api/stock/stock/adjust/'
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 401)
        _, employee = self.make_user('employee', 'EMPLEADO')
        self.authorize(employee)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 403)
        _, manager = self.make_user('manager', 'JEFE')
        self.authorize(manager)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 400)

    def test_customer_cannot_access_other_customers_or_sales(self):
        user, token = self.make_user('customer', 'CLIENTE')
        other, _ = self.make_user('other', 'CLIENTE')
        own = Clientes.objects.create(user_cliente=user, dni_cliente='1', telefono_cliente='1')
        target = Clientes.objects.create(user_cliente=other, dni_cliente='2', telefono_cliente='2')
        self.authorize(token)
        self.assertEqual(self.client.get('/api/ventas/ventas/').status_code, 403)
        self.assertEqual(self.client.get(f'/api/fidelizacion/clientes/{own.pk}/mis_puntos/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/fidelizacion/clientes/{target.pk}/mis_puntos/').status_code, 404)

    def test_employee_can_create_and_cancel_sale(self):
        user, token = self.make_user('cashier', 'EMPLEADO')
        employee = Empleados.objects.create(user_empleado=user, dni_empleado='1', telefono_empleado='1')
        customer_user, _ = self.make_user('buyer', 'CLIENTE')
        customer = Clientes.objects.create(user_cliente=customer_user, dni_cliente='2', telefono_cliente='2')
        kind = Tipos_Estados.objects.create(nombre_tipo_estado='Prueba')
        active = Estados.objects.create(nombre_estado='ACTIVA', tipo_estado=kind)
        completed = Estados.objects.create(nombre_estado='COMPLETADA', tipo_estado=kind)
        cancelled = Estados.objects.create(nombre_estado='ANULADA', tipo_estado=kind)
        opened = Estados.objects.create(nombre_estado='ABIERTO', tipo_estado=kind)
        category = Categorias_Productos.objects.create(nombre_categoria='Prueba')
        product = Productos.objects.create(nombre_producto='Producto', descripcion_producto='',
            precio_unitario_compra_producto='20.00', precio_unitario_venta_producto='30.00',
            categoria_producto=category, estado_producto=active)
        stock = Stocks.objects.create(producto_en_stock=product, cantidad_actual_stock=5, lote_stock=1, observaciones_stock='')
        cash = Cajas.objects.create(estado_caja=opened, total_gastos_caja=0, monto_apertura_caja=0,
            monto_cierre_caja=0, monto_teorico_caja=0, diferencia_caja=0, observaciones_caja='')
        Tipos_Movimientos.objects.create(nombre_movimiento='VENTA')
        Tipos_Movimientos.objects.create(nombre_movimiento='MOV_STOCK_ENTRADA')
        self.authorize(token)
        response = self.client.post('/api/ventas/ventas/', {
            'cliente_venta': customer.pk, 'empleado_venta': employee.pk, 'caja_venta': cash.pk,
            'estado_venta': completed.pk, 'detalles': [{'producto_det_vent': product.pk,
            'cantidad_det_vent': 2, 'precio_unitario_det_vent': '30.00'}]}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        stock.refresh_from_db()
        self.assertEqual(stock.cantidad_actual_stock, 3)
        sale = Ventas.objects.get(pk=response.data['id_venta'])
        self.assertEqual(sale.detalles.get().subtotal_det_vent, 60)
        response = self.client.patch(f'/api/ventas/ventas/{sale.pk}/', {'estado_venta': cancelled.pk}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        stock.refresh_from_db()
        self.assertEqual(stock.cantidad_actual_stock, 5)
        duplicate = self.client.post('/api/ventas/ventas/', {
            'cliente_venta': customer.pk, 'empleado_venta': employee.pk, 'caja_venta': cash.pk,
            'estado_venta': completed.pk, 'detalles': [
                {'producto_det_vent': product.pk, 'cantidad_det_vent': 3, 'precio_unitario_det_vent': '30.00'},
                {'producto_det_vent': product.pk, 'cantidad_det_vent': 3, 'precio_unitario_det_vent': '30.00'},
            ]}, format='json')
        self.assertEqual(duplicate.status_code, 400)
        stock.refresh_from_db()
        self.assertEqual(stock.cantidad_actual_stock, 5)
        self.assertEqual(Ventas.objects.count(), 1)
