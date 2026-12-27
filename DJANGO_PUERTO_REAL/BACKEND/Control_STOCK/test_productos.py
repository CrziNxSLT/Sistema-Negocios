from decimal import Decimal

from django.core.management import call_command
from rest_framework.test import APITestCase

from HOME.models import Categorias_Productos, Estados, Productos
from HOME.test_helpers import product_with_stock, user_with_role


class ProductosOperativosTests(APITestCase):
    url = '/api/stock/gestion-productos/'
    url_categorias = '/api/stock/gestion-categorias/'

    def setUp(self):
        call_command('cargar_referencias', verbosity=0)
        self.entrar('jefe', 'JEFE')
        self.categoria = Categorias_Productos.objects.create(nombre_categoria='Vinos')
        self.datos = {'nombre': 'Malbec', 'descripcion': '', 'categoria': self.categoria.pk, 'costo': '1000.00',
                      'precio': '1500.50', 'umbral': 3, 'codigo': '779001', 'vencimiento': None}

    def entrar(self, nombre, rol):
        _, _, token = user_with_role(nombre, rol)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def crear(self, **cambios):
        return self.client.post(self.url, {**self.datos, **cambios}, format='json')

    def test_crear_deja_el_producto_activo_y_listo_para_comprar(self):
        response = self.crear()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual((response.data['precio'], response.data['stock'], response.data['categoria_nombre']),
                         ('1500.50', 0, 'Vinos'))
        self.assertEqual(Productos.objects.get().estado_producto.nombre_estado, 'ACTIVO')
        catalogo = self.client.get('/api/compras/catalogo-operativo/?q=Malbec')
        self.assertEqual([p['id'] for p in catalogo.data], [response.data['id']])

    def test_editar_cambia_los_datos_y_conserva_estado_y_stock(self):
        estado = Estados.objects.get(nombre_estado='INACTIVO')
        producto, _ = product_with_stock(estado, 7)
        response = self.client.put(f'{self.url}{producto.pk}/', self.datos, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['stock'], 7)
        producto.refresh_from_db()
        self.assertEqual((producto.nombre_producto, producto.precio_unitario_venta_producto, producto.barcode),
                         ('Malbec', Decimal('1500.50'), '779001'))
        self.assertEqual(producto.estado_producto, estado)

    def test_codigo_unico_y_opcional(self):
        primero = self.crear()
        self.assertEqual(self.crear(nombre='Otro').status_code, 400)
        for nombre in ('Sin código 1', 'Sin código 2'):
            self.assertEqual(self.crear(nombre=nombre, codigo='').status_code, 201)
        propio = self.client.put(f"{self.url}{primero.data['id']}/", self.datos, format='json')
        self.assertEqual(propio.status_code, 200, propio.data)
        Productos.objects.filter(pk=primero.data['id']).update(DELETE_Prod=True)
        self.assertEqual(self.crear().status_code, 400)

    def test_rechaza_datos_invalidos(self):
        for cambios in ({'nombre': ' '}, {'precio': '0'}, {'precio': '-1'}, {'costo': '-1'}, {'precio': '1000000'},
                        {'umbral': -1}, {'categoria': 99999}, {'vencimiento': 'ayer'}):
            self.assertEqual(self.crear(**cambios).status_code, 400, cambios)
        self.assertFalse(Productos.objects.exists())

    def test_vencimiento_conserva_el_dia_indicado(self):
        response = self.crear(vencimiento='2030-05-10')
        self.assertEqual(response.data['vencimiento'], '2030-05-10')
        quitado = self.client.put(f"{self.url}{response.data['id']}/", self.datos, format='json')
        self.assertIsNone(quitado.data['vencimiento'])

    def test_busca_por_nombre_o_codigo_y_omite_bajas(self):
        self.crear()
        self.crear(nombre='Torrontés', codigo='779002')
        baja = self.crear(nombre='Malbec viejo', codigo='779003').data['id']
        Productos.objects.filter(pk=baja).update(DELETE_Prod=True)
        for q, nombres in (('', ['Malbec', 'Torrontés']), ('malbec', ['Malbec']), ('779002', ['Torrontés'])):
            response = self.client.get(self.url, {'q': q})
            self.assertEqual([p['nombre'] for p in response.data['results']], nombres)
        self.assertEqual(self.client.put(f'{self.url}{baja}/', self.datos, format='json').status_code, 404)

    def test_categorias_sin_repetir(self):
        self.assertEqual(self.client.post(self.url_categorias, {'nombre': 'Cervezas'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(self.url_categorias, {'nombre': 'cervezas'}, format='json').status_code, 400)
        self.assertEqual([c['nombre'] for c in self.client.get(self.url_categorias).data], ['Cervezas', 'Vinos'])

    def test_solo_el_jefe_gestiona_productos(self):
        for rol in ('EMPLEADO', 'CLIENTE'):
            self.entrar(rol.lower(), rol)
            for url in (self.url, self.url_categorias):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, self.datos, format='json').status_code, 403)
            self.assertEqual(self.client.put(f'{self.url}1/', self.datos, format='json').status_code, 403)
