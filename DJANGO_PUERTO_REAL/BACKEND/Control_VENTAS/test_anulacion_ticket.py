from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from uuid import uuid4

from django.core.management import call_command
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APITestCase

from Abrir_Cerrar_CAJA.services import abrir_caja_service, cerrar_caja_service, retiro_service
from Auditoria.models import RegistroAuditoria
from HOME.models import Clientes, Estados, Historial_Caja, Ventas
from HOME.test_helpers import product_with_stock, user_with_role


class VentaRegistradaTests(APITestCase):
    def setUp(self):
        call_command('cargar_referencias', verbosity=0)
        self.user, self.empleado, self.token = user_with_role('cajero', 'EMPLEADO')
        cliente_user, _, _ = user_with_role('cliente', 'CLIENTE')
        self.cliente = Clientes.objects.create(user_cliente=cliente_user, dni_cliente='1', telefono_cliente='')
        self.producto, self.stock = product_with_stock(Estados.objects.get(nombre_estado='ACTIVO'), 5)
        self.caja = abrir_caja_service(Decimal('100.00'), 'Prueba', self.empleado)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {self.token.key}')
        response = self.client.post('/api/ventas/pos/', {
            'clave': str(uuid4()), 'cliente': self.cliente.pk,
            'items': [{'producto': self.producto.pk, 'cantidad': 2}],
            'efectivo': '100.00', 'total_esperado': '60.00'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.venta = Ventas.objects.get(pk=response.data['id_venta'])
        self.url = f'/api/ventas/ventas/{self.venta.pk}/'
        self.anulada = Estados.objects.get(nombre_estado='ANULADA')

    def anular(self):
        return self.client.patch(self.url, {'estado_venta': self.anulada.pk}, format='json')

    def comprobar(self, saldo, stock, estado):
        self.caja.refresh_from_db()
        self.stock.refresh_from_db()
        self.venta.refresh_from_db()
        self.assertEqual(self.caja.monto_teorico_caja, Decimal(saldo))
        self.assertEqual(self.stock.cantidad_actual_stock, stock)
        self.assertEqual(self.venta.estado_venta.nombre_estado, estado)

    def test_anular_venta_con_vuelto_deja_la_caja_como_antes(self):
        response = self.anular()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['estado_venta'], self.anulada.pk)
        self.comprobar('100.00', 5, 'ANULADA')
        self.assertEqual(Historial_Caja.objects.order_by('-pk').first().nuevo_saldo_hcaja, Decimal('100.00'))

    def test_repetir_la_anulacion_no_duplica_movimientos(self):
        self.anular()
        self.assertEqual(self.anular().status_code, 200)
        self.comprobar('100.00', 5, 'ANULADA')

    def test_no_se_anula_con_la_caja_cerrada_ni_quedan_rastros(self):
        cerrar_caja_service(Decimal('160.00'), '', self.empleado)
        response = self.anular()
        self.assertEqual(response.status_code, 409, response.data)
        self.comprobar('160.00', 3, 'COMPLETADA')
        self.assertFalse(RegistroAuditoria.objects.filter(accion='ANULACION_VENTA').exists())

    def test_no_se_anula_despues_de_veinte_minutos(self):
        Ventas.objects.filter(pk=self.venta.pk).update(fecha_venta=timezone.now() - timedelta(minutes=21))
        self.assertEqual(self.anular().status_code, 403)
        self.comprobar('160.00', 3, 'COMPLETADA')

    def test_una_venta_registrada_no_admite_otros_cambios(self):
        pendiente = Estados.objects.get(nombre_estado='PENDIENTE')
        for datos in ({'estado_venta': pendiente.pk}, {'estado_venta': None}, {}, {'cliente_venta': self.cliente.pk},
                      {'estado_venta': self.anulada.pk, 'cliente_venta': self.cliente.pk}):
            for metodo in (self.client.patch, self.client.put):
                response = metodo(self.url, datos, format='json')
                self.assertEqual(response.status_code, 400, (datos, response.data))
        self.comprobar('160.00', 3, 'COMPLETADA')

    def test_una_venta_anulada_no_vuelve_a_completada(self):
        self.anular()
        completada = Estados.objects.get(nombre_estado='COMPLETADA')
        response = self.client.patch(self.url, {'estado_venta': completada.pk}, format='json')
        self.assertEqual(response.status_code, 400, response.data)
        self.comprobar('100.00', 5, 'ANULADA')

    def test_anular_en_caja_ajena_no_confunde_la_caja_propia(self):
        _, otro, token = user_with_role('otro', 'EMPLEADO')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.anular().status_code, 200)
        propia = abrir_caja_service(Decimal('50.00'), '', otro)
        retiro_service(Decimal('10.00'), 'Gasto', 'OTRO', '', otro)
        propia.refresh_from_db()
        self.assertEqual(propia.monto_teorico_caja, Decimal('40.00'))
        self.comprobar('100.00', 5, 'ANULADA')

    def texto_ticket(self):
        response = self.client.get(f'{self.url}generate_ticket_pdf/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        return ' '.join(p.extract_text() for p in PdfReader(BytesIO(response.content)).pages)

    def test_ticket_pdf_muestra_la_venta(self):
        texto = self.texto_ticket()
        for esperado in (f'#{self.venta.pk}', 'Producto', '2 x $ 30,00', '60,00', '40,00', 'cajero', 'cliente'):
            self.assertIn(esperado, texto)
        self.assertNotIn('ANULADA', texto)

    def test_ticket_de_venta_anulada_lo_indica(self):
        self.anular()
        self.assertIn('VENTA ANULADA', self.texto_ticket())
