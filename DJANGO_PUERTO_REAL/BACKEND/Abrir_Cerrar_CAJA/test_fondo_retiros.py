from decimal import Decimal

from django.core.management import call_command
from rest_framework.test import APITestCase

from Analizar_INGRESOS_EGRESOS.reports import TIPO_MOVIMIENTO_SALIDA
from HOME.models import Fondo_Pagos, Historial_Caja, Movimiento_Fondo
from HOME.test_helpers import user_with_role
from .services import abrir_caja_service


class RetirosYFondoTests(APITestCase):
    def setUp(self):
        call_command('cargar_referencias', verbosity=0)
        _, self.empleado, token = user_with_role('cajero', 'EMPLEADO')
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.caja = abrir_caja_service(Decimal('100.00'), 'Prueba', self.empleado)

    def retirar(self, monto, destino='OTRO'):
        return self.client.post('/api/caja/retiro/',
                                {'monto_retiro': monto, 'motivo': 'Prueba', 'destino': destino}, format='json')

    def mover(self, monto, tipo):
        return self.client.post('/api/fondo/movimiento/', {'monto': monto, 'tipo': tipo}, format='json')

    def saldo(self):
        self.caja.refresh_from_db()
        return self.caja.monto_teorico_caja

    def test_rechaza_montos_no_positivos_y_destinos_desconocidos(self):
        self.assertEqual(self.retirar('30.00', 'PARA_PAGOS_FONDO').status_code, 200)
        historial = Historial_Caja.objects.count()
        for monto in ('-1000', '0'):
            self.assertEqual(self.retirar(monto).status_code, 400)
            self.assertEqual(self.client.post('/api/caja/rendir/', {'monto_a_devolver': monto}, format='json').status_code, 400)
            for tipo in ('ENTRADA', 'SALIDA'):
                self.assertEqual(self.mover(monto, tipo).status_code, 400)
        self.assertEqual(self.retirar('10', 'FONDO').status_code, 400)
        self.assertEqual(self.client.post('/api/caja/cerrar/', {'monto_cierre_real': '-1'}, format='json').status_code, 400)
        self.assertEqual(self.saldo(), Decimal('70.00'))
        self.assertEqual(Fondo_Pagos.objects.get().saldo_fp, Decimal('30.00'))
        self.assertEqual(Historial_Caja.objects.count(), historial)

    def test_no_se_retira_mas_que_el_saldo(self):
        self.assertEqual(self.retirar('100.01').status_code, 400)
        self.assertEqual(self.saldo(), Decimal('100.00'))

    def test_traslado_al_fondo_y_rendicion_a_caja(self):
        response = self.retirar('40.00', 'PARA_PAGOS_FONDO')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.saldo(), Decimal('60.00'))
        self.assertEqual(self.caja.total_gastos_caja, Decimal('0.00'))
        self.assertEqual(Fondo_Pagos.objects.get().saldo_fp, Decimal('40.00'))

        response = self.client.post('/api/caja/rendir/', {'monto_a_devolver': '15.00'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(self.saldo(), Decimal('75.00'))
        self.assertEqual(Fondo_Pagos.objects.get().saldo_fp, Decimal('25.00'))
        # Rendir es un traslado: no debe aparecer como gasto en los reportes.
        self.assertFalse(Movimiento_Fondo.objects.filter(
            tipo_mov_fp__nombre_movimiento=TIPO_MOVIMIENTO_SALIDA).exists())

    def test_movimientos_directos_del_fondo(self):
        self.assertEqual(self.mover('10', 'ENTRADA').status_code, 400)  # Aún no hay fondo.
        self.retirar('40.00', 'PARA_PAGOS_FONDO')
        self.assertEqual(self.mover('10', 'ENTRADA').status_code, 200)
        response = self.mover('20', 'SALIDA')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['saldo_actual_fondo'], Decimal('30.00'))
        self.assertEqual(self.mover('30.01', 'SALIDA').status_code, 400)
        self.assertEqual(Fondo_Pagos.objects.get().saldo_fp, Decimal('30.00'))
        historial = self.client.get('/api/fondo/historial/')
        self.assertEqual([m['tipo_mov_fp']['nombre_movimiento'] for m in historial.data],
                         ['SALIDA', 'ENTRADA', 'ENTRADA'])

    def test_operar_sin_caja_abierta_responde_error_claro(self):
        self.assertEqual(self.client.post('/api/caja/cerrar/', {'monto_cierre_real': '100'}, format='json').status_code, 200)
        self.assertEqual(self.retirar('10').status_code, 400)
        self.assertEqual(self.client.post('/api/caja/cerrar/', {'monto_cierre_real': '100'}, format='json').status_code, 400)
        self.assertEqual(self.client.get('/api/caja/estado/').status_code, 404)
        self.assertEqual(self.client.get('/api/caja/historial/').data, [])
