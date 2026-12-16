from rest_framework.test import APITestCase
from decimal import Decimal
from django.utils import timezone
from HOME.models import Tipo_Evento
from HOME.test_helpers import user_with_role, state
from Abrir_Cerrar_CAJA.services import abrir_caja_service, retiro_service


class ReportesIntegrationTests(APITestCase):
    def test_cash_withdrawal_is_included_in_financial_report(self):
        state("ABIERTO")
        Tipo_Evento.objects.create(nombre_evento="APERTURA")
        Tipo_Evento.objects.create(nombre_evento="RETIRO_EFECTIVO")
        _, employee, token = user_with_role("jefe", "JEFE")
        abrir_caja_service(Decimal("100"), empleado_actual=employee)
        retiro_service(Decimal("10"), "Gasto", "OTRO", "", employee)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        today = timezone.localdate().isoformat()
        response = self.client.get("/analisis/api/report/financial/",
            {"start_date": today, "end_date": today})
        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertEqual(Decimal(str(response.json()["operational_expenses_caja"])), Decimal("10"))
        self.assertIsNotNone(response.json()["time_series_plot"])

    def test_empty_reports_are_available_to_manager(self):
        _, _, token = user_with_role("jefe", "JEFE")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        for path in ("financial", "expense-breakdown"):
            response = self.client.get(f"/analisis/api/report/{path}/",
                {"start_date": "2025-01-01", "end_date": "2025-01-31"})
            self.assertEqual(response.status_code, 200, response.content[:300])
        response = self.client.get("/analisis/api/report/product-sales-trends/", {"months": 1})
        self.assertEqual(response.status_code, 200)

    def test_invalid_dates_and_months_are_rejected(self):
        _, _, token = user_with_role("jefe", "JEFE")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.client.get("/analisis/api/report/financial/",
            {"start_date": "incorrecta", "end_date": "2025-01-31"}).status_code, 400)
        self.assertEqual(self.client.get("/analisis/api/report/product-sales-trends/",
            {"months": 0}).status_code, 400)
