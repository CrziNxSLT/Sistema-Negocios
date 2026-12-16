from decimal import Decimal
from rest_framework.test import APITestCase
from HOME.test_helpers import user_with_role, product_with_stock
from HOME.models import Estados, Historial_Stock
from Control_VENTAS.referencias import preparar_referencias


class PanelOperativoTests(APITestCase):
    def setUp(self):
        preparar_referencias()
        _, self.empleado, self.token = user_with_role('operador', 'EMPLEADO')
        _, self.jefe, self.token_jefe = user_with_role('jefe', 'JEFE')
        self.producto, self.stock = product_with_stock(Estados.objects.get(nombre_estado='COMPLETADA'), 5)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_caja_abre_con_cero_y_cierra_con_diferencia(self):
        self.assertIsNone(self.client.get('/api/caja/panel/').data['caja'])
        abrir = self.client.post('/api/caja/panel/', {'accion': 'abrir', 'monto_inicial': '0.00'}, format='json')
        self.assertEqual(abrir.status_code, 201, abrir.data)
        self.assertEqual(self.client.get('/api/caja/panel/').data['teorico'], '0.00')
        repetida = self.client.post('/api/caja/panel/', {'accion': 'abrir', 'monto_inicial': '1.00'}, format='json')
        self.assertEqual(repetida.status_code, 400)
        cierre = self.client.post('/api/caja/panel/', {'accion': 'cerrar', 'caja': abrir.data['caja'], 'monto_cierre_real': '2.00'}, format='json')
        self.assertEqual(cierre.status_code, 200, cierre.data)
        self.assertEqual(Decimal(cierre.data['diferencia']), Decimal('2.00'))
        self.assertIsNone(self.client.get('/api/caja/panel/').data['caja'])

    def test_inventario_ajuste_solo_jefe_y_auditado(self):
        listado = self.client.get('/api/stock/inventario/?q=Producto')
        self.assertEqual(listado.status_code, 200)
        self.assertEqual(listado.data['count'], 1)
        datos = {'stock': self.stock.pk, 'cantidad': -2, 'motivo': 'Conteo físico'}
        self.assertEqual(self.client.post('/api/stock/inventario/ajuste/', datos, format='json').status_code, 403)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token_jefe.key}')
        ajuste = self.client.post('/api/stock/inventario/ajuste/', datos, format='json')
        self.assertEqual(ajuste.status_code, 200, ajuste.data)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 3)
        self.assertEqual(Historial_Stock.objects.get().empleado_hs, self.jefe)
        self.assertEqual(self.client.post('/api/stock/inventario/ajuste/', {**datos, 'cantidad': -4}, format='json').status_code, 400)

    def test_cliente_no_accede_a_paneles(self):
        _, _, token = user_with_role('cliente', 'CLIENTE')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.client.get('/api/stock/inventario/').status_code, 403)
        self.assertEqual(self.client.get('/api/caja/panel/').status_code, 403)
