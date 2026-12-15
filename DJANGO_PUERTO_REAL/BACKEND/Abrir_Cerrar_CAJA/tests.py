from rest_framework.test import APITestCase
from HOME.models import Cajas, Historial_Caja, Tipo_Evento
from HOME.test_helpers import user_with_role, state


class CajaIntegrationTests(APITestCase):
    def setUp(self):
        self.open_state = state("ABIERTO")
        self.closed_state = state("CERRADO")
        Tipo_Evento.objects.create(nombre_evento="APERTURA")
        Tipo_Evento.objects.create(nombre_evento="CIERRE")
        self.user, self.employee, self.token = user_with_role("cajero", "EMPLEADO")

    def test_open_and_close_with_difference(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post("/api/caja/abrir/", {"monto_inicial": "100.00"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        duplicate = self.client.post("/api/caja/abrir/", {"monto_inicial": "100.00"}, format="json")
        self.assertEqual(duplicate.status_code, 400)
        response = self.client.post("/api/caja/cerrar/", {"monto_cierre_real": "95.00"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        caja = Cajas.objects.get()
        self.assertEqual(caja.estado_caja, self.closed_state)
        self.assertEqual(caja.diferencia_caja, -5)
        self.assertEqual(Historial_Caja.objects.filter(caja_hc=caja).count(), 2)

    def test_customer_cannot_open_cash_register(self):
        _, _, token = user_with_role("cliente", "CLIENTE")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post("/api/caja/abrir/", {"monto_inicial": "100.00"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Cajas.objects.exists())
