from decimal import Decimal
from rest_framework.test import APITestCase
from HOME.models import Compras, Detalle_Compras, Proveedores, Historial_Stock, Tipos_Movimientos
from HOME.test_helpers import user_with_role, state, product_with_stock


class CompraIntegrationTests(APITestCase):
    def setUp(self):
        self.pending = state("PENDIENTE")
        self.received = state("RECIBIDA")
        self.product, self.stock = product_with_stock(self.pending)
        self.user, self.employee, self.token = user_with_role("jefe", "JEFE")
        self.provider = Proveedores.objects.create(nombre_proveedor="Proveedor",
            razon_social_proveedor="Proveedor", telefono_proveedor="123", cuit_proveedor="123",
            correo_proveedor="proveedor@example.com", estado_proveedor=self.pending)
        self.purchase = Compras.objects.create(proveedor_compra=self.provider,
            estado_compra=self.pending, total_compra="40.00")
        Detalle_Compras.objects.create(compra_dt_comp=self.purchase, producto_dt_comp=self.product,
            cant_det_comp=2, precio_unidad_det_comp=Decimal("20.00"))
        Tipos_Movimientos.objects.create(nombre_movimiento="COMPRA A PROVEEDOR")

    def test_only_manager_can_receive_and_stock_is_added_once(self):
        url = f"/api/compras/compras/{self.purchase.pk}/"
        _, _, employee_token = user_with_role("empleado", "EMPLEADO")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {employee_token.key}")
        self.assertEqual(self.client.patch(url, {"estado_compra": self.received.pk}, format="json").status_code, 403)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        for _ in range(2):
            response = self.client.patch(url, {"estado_compra": self.received.pk}, format="json")
            self.assertEqual(response.status_code, 200, response.data)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 7)
        self.assertEqual(Historial_Stock.objects.filter(stock_hs=self.stock).count(), 1)

    def test_invalid_receipt_does_not_modify_stock(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.patch(f"/api/compras/compras/{self.purchase.pk}/",
            {"estado_compra": self.received.pk, "proveedor_compra": -1}, format="json")
        self.assertEqual(response.status_code, 400)
        self.stock.refresh_from_db()
        self.purchase.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 5)
        self.assertEqual(self.purchase.estado_compra, self.pending)
        self.assertFalse(Historial_Stock.objects.exists())
