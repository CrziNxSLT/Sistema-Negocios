from uuid import uuid4
from decimal import Decimal
from rest_framework.test import APITestCase
from HOME.models import Clientes, Historial_Stock, Stocks, Venta_MetodoPago, Ventas
from HOME.test_helpers import user_with_role, product_with_stock
from Control_VENTAS.referencias import preparar_referencias
from HOME.models import Estados
from Abrir_Cerrar_CAJA.services import abrir_caja_service


class PuntoVentaTests(APITestCase):
    def setUp(self):
        preparar_referencias()
        self.user, self.empleado, self.token = user_with_role('cajero', 'EMPLEADO')
        cliente_user, _, _ = user_with_role('cliente', 'CLIENTE')
        self.cliente = Clientes.objects.create(user_cliente=cliente_user, dni_cliente='1', telefono_cliente='')
        self.producto, self.stock = product_with_stock(Estados.objects.get(nombre_estado='COMPLETADA'), 5)
        self.caja = abrir_caja_service(Decimal('100.00'), 'Prueba', self.empleado)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        self.data = {'clave': str(uuid4()), 'cliente': self.cliente.pk,
                     'items': [{'producto': self.producto.pk, 'cantidad': 2}],
                     'efectivo': '100.00', 'total_esperado': '60.00'}

    def test_venta_y_reintento_no_duplican_movimientos(self):
        first = self.client.post('/api/ventas/pos/', self.data, format='json')
        self.assertEqual(first.status_code, 201, first.data)
        again = self.client.post('/api/ventas/pos/', self.data, format='json')
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(first.data['id_venta'], again.data['id_venta'])
        self.assertEqual(first.data['vuelto'], '40.00')
        self.stock.refresh_from_db()
        self.caja.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 3)
        self.assertEqual(self.caja.monto_teorico_caja, Decimal('160.00'))
        self.assertEqual(Ventas.objects.count(), 1)
        self.assertEqual(Venta_MetodoPago.objects.count(), 1)
        self.assertEqual(Historial_Stock.objects.count(), 1)

    def test_rechaza_precio_viejo_efectivo_y_stock_insuficientes(self):
        for changes in [
            {'total_esperado': '1.00'}, {'efectivo': '1.00'},
            {'items': [{'producto': self.producto.pk, 'cantidad': 6}]},
        ]:
            response = self.client.post('/api/ventas/pos/', {**self.data, **changes}, format='json')
            self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(Ventas.objects.exists())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 5)

    def test_rechaza_reutilizar_clave_con_otro_contenido(self):
        self.assertEqual(self.client.post('/api/ventas/pos/', self.data, format='json').status_code, 201)
        response = self.client.post('/api/ventas/pos/', {**self.data, 'efectivo': '90.00'}, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Ventas.objects.count(), 1)

    def test_venta_consumes_multiple_stock_lots_in_expiry_order(self):
        second_lot = Stocks.objects.create(
            producto_en_stock=self.producto,
            cantidad_actual_stock=3,
            lote_stock=2,
            observaciones_stock='Segundo lote',
        )
        payload = {
            **self.data,
            'items': [{'producto': self.producto.pk, 'cantidad': 6}],
            'efectivo': '200.00',
            'total_esperado': '180.00',
        }

        response = self.client.post('/api/ventas/pos/', payload, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        self.stock.refresh_from_db()
        second_lot.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 0)
        self.assertEqual(second_lot.cantidad_actual_stock, 2)
        self.assertEqual(
            list(Historial_Stock.objects.order_by('id_historial_stock').values_list('cantidad_hstock', flat=True)),
            ['-5', '-1'],
        )

    def test_cliente_sin_permiso_y_empleado_sin_caja(self):
        _, _, token = user_with_role('otro', 'EMPLEADO')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.client.post('/api/ventas/pos/', self.data, format='json').status_code, 400)
        _, _, token = user_with_role('cliente2', 'CLIENTE')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.client.get('/api/ventas/pos/catalogo/').status_code, 403)
        self.assertEqual(self.client.post('/api/ventas/pos/', self.data, format='json').status_code, 403)
        self.assertFalse(Ventas.objects.exists())

    def test_catalogo_y_busqueda_cliente(self):
        catalogo = self.client.get('/api/ventas/pos/catalogo/')
        self.assertEqual(catalogo.status_code, 200)
        self.assertEqual(catalogo.data[0]['stock'], 5)
        clientes = self.client.get('/api/ventas/pos/clientes/?q=cliente')
        self.assertEqual(clientes.data, [{'id': self.cliente.pk, 'nombre': 'cliente'}])

