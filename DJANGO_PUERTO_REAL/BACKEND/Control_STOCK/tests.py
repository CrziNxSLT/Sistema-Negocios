from rest_framework.test import APITestCase
from HOME.models import Historial_Stock, Tipos_Movimientos
from HOME.test_helpers import user_with_role, state, product_with_stock


class StockIntegrationTests(APITestCase):
    def setUp(self):
        self.product, self.stock = product_with_stock(state("ACTIVA"))
        self.user, self.employee, self.token = user_with_role("jefe", "JEFE")
        Tipos_Movimientos.objects.create(nombre_movimiento="MOV_STOCK_AJUSTE")
        self.url = "/api/stock/stock/adjust/"
        self.data = {"product_id": self.product.pk, "quantity": 2,
                     "movement_type": "MOV_STOCK_AJUSTE", "employee": self.employee.pk}

    def test_adjustment_records_history(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post(self.url, self.data, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 7)
        history = Historial_Stock.objects.get(stock_hs=self.stock)
        self.assertEqual((history.stock_anterior_hstock, history.stock_nuevo_hstock), (5, 7))

    def test_cannot_adjust_below_zero(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post(self.url, {**self.data, "quantity": -6}, format="json")
        self.assertEqual(response.status_code, 400)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.cantidad_actual_stock, 5)
        self.assertFalse(Historial_Stock.objects.exists())
