from decimal import Decimal

from django.core import signing
from rest_framework.test import APITestCase

from HOME.models import Cajas, Clientes, Tipos_Movimientos, Transacciones_Puntos, Ventas
from HOME.test_helpers import state, user_with_role


class LoadPointsQrTests(APITestCase):
    def setUp(self):
        self.customer_user, _, self.token = user_with_role("cliente-qr", "CLIENTE")
        self.customer = Clientes.objects.create(
            user_cliente=self.customer_user,
            dni_cliente="QR-123",
            telefono_cliente="123456789",
        )
        _, employee, _ = user_with_role("empleado-qr", "EMPLEADO")
        self.cashbox = Cajas.objects.create(
            total_gastos_caja=Decimal("0.00"),
            monto_apertura_caja=Decimal("0.00"),
            monto_cierre_caja=Decimal("0.00"),
            monto_teorico_caja=Decimal("0.00"),
            diferencia_caja=Decimal("0.00"),
            observaciones_caja="Prueba QR",
            estado_caja=state("ABIERTO"),
        )
        self.sale = Ventas.objects.create(
            total_venta=Decimal("550.00"),
            observaciones_venta="Prueba QR",
            cliente_venta=self.customer,
            empleado_venta=employee,
            estado_venta=state("COMPLETADA"),
            caja_venta=self.cashbox,
        )
        Tipos_Movimientos.objects.create(nombre_movimiento="ACUMULACION_COMPRA")
        self.signed_token = signing.dumps({"venta_id": self.sale.pk})
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_qr_points_are_loaded_once(self):
        first = self.client.post(
            "/api/fidelizacion/load_points_qr/",
            {"token": self.signed_token},
            format="json",
        )
        second = self.client.post(
            "/api/fidelizacion/load_points_qr/",
            {"token": self.signed_token},
            format="json",
        )

        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(second.status_code, 400, second.data)
        self.assertEqual(Transacciones_Puntos.objects.count(), 1)
        self.sale.refresh_from_db()
        self.assertTrue(self.sale.puntos_cargados_qr)
