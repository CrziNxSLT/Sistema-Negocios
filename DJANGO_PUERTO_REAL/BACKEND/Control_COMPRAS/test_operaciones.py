from uuid import uuid4
from rest_framework.test import APITestCase
from django.utils import timezone
from Control_VENTAS.referencias import preparar_referencias
from HOME.models import Compras, Estados, Historial_Stock, Proveedores, Stocks
from HOME.test_helpers import user_with_role, product_with_stock


class OperacionesComercialesTests(APITestCase):
    def setUp(self):
        preparar_referencias()
        _, self.jefe, self.token = user_with_role('jefe', 'JEFE')
        self.producto, self.stock = product_with_stock(Estados.objects.get(nombre_estado='COMPLETADA'))
        self.proveedor = Proveedores.objects.create(nombre_proveedor='Proveedor', razon_social_proveedor='Proveedor',
            telefono_proveedor='123', cuit_proveedor='123', correo_proveedor='p@example.com',
            estado_proveedor=Estados.objects.get(nombre_estado='ACTIVO'))
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')

    def test_compra_reintento_recepcion_y_reporte(self):
        Stocks.objects.create(
            producto_en_stock=self.producto,
            cantidad_actual_stock=2,
            lote_stock=2,
            observaciones_stock='Lote anterior',
        )
        data = {'clave': str(uuid4()), 'proveedor': self.proveedor.pk,
                'items': [{'producto': self.producto.pk, 'cantidad': 3, 'precio': '20.00'}]}
        first = self.client.post('/api/compras/operaciones/', data, format='json')
        self.assertEqual(first.status_code, 201, first.data)
        again = self.client.post('/api/compras/operaciones/', data, format='json')
        self.assertEqual(again.data['id'], first.data['id'])
        self.assertEqual(Compras.objects.count(), 1)
        url = f"/api/compras/operaciones/{first.data['id']}/recibir/"
        for _ in range(2):
            response = self.client.post(url, {}, format='json')
            self.assertEqual(response.status_code, 200, response.data)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 5)
        lots = list(Stocks.objects.filter(producto_en_stock=self.producto).order_by('lote_stock'))
        self.assertEqual([lot.cantidad_actual_stock for lot in lots], [5, 2, 3])
        self.assertEqual(lots[-1].lote_stock, 3)
        self.assertEqual(Historial_Stock.objects.filter(stock_hs=lots[-1]).count(), 1)
        hoy = timezone.localdate().isoformat()
        report = self.client.get('/analisis/api/report/resumen/', {'desde': hoy, 'hasta': hoy})
        self.assertEqual(report.status_code, 200, report.data)
        self.assertEqual(report.data['compras_recibidas'], '60.00')

    def test_clientes_y_perfil_aislado(self):
        data = {'usuario': 'cliente_nuevo', 'clave': 'ClaveSegura!83725', 'nombre': 'Ana',
                'apellido': 'Prueba', 'email': 'ana@example.com', 'dni': '123', 'telefono': '456'}
        creado = self.client.post('/api/fidelizacion/gestion-clientes/', data, format='json')
        self.assertEqual(creado.status_code, 201, creado.data)
        self.assertNotIn('clave', creado.data)
        id_cliente = creado.data['id']
        cambios = {k: v for k, v in data.items() if k not in ('usuario', 'clave')}
        cambios['telefono'] = '789'
        self.assertEqual(self.client.put(f'/api/fidelizacion/gestion-clientes/{id_cliente}/', cambios, format='json').status_code, 200)
        _, _, empleado_token = user_with_role('empleado', 'EMPLEADO')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {empleado_token.key}')
        self.assertEqual(self.client.get('/api/fidelizacion/gestion-clientes/').status_code, 403)
        self.assertEqual(self.client.get('/analisis/api/report/resumen/', {'desde': '2025-01-01', 'hasta': '2025-01-02'}).status_code, 403)

    def test_rechaza_datos_invalidos(self):
        self.assertEqual(self.client.get('/analisis/api/report/resumen/', {'desde': 'mal', 'hasta': '2025-01-01'}).status_code, 400)
        data = {'clave': str(uuid4()), 'proveedor': self.proveedor.pk,
                'items': [{'producto': self.producto.pk, 'cantidad': -1, 'precio': '20.00'}]}
        self.assertEqual(self.client.post('/api/compras/operaciones/', data, format='json').status_code, 400)

    def test_catalogo_cliente_solo_expone_precio_venta(self):
        self.producto.estado_producto = Estados.objects.get(nombre_estado='ACTIVO')
        self.producto.save(update_fields=['estado_producto'])
        _, _, token = user_with_role('cliente_catalogo', 'CLIENTE')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        response = self.client.get('/api/fidelizacion/catalogo/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data)
        self.assertEqual(set(response.data[0]), {'id', 'nombre', 'descripcion', 'precio'})
        _, _, empleado = user_with_role('empleado_catalogo', 'EMPLEADO')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {empleado.key}')
        self.assertEqual(self.client.get('/api/fidelizacion/catalogo/').status_code, 403)
