from django.test import TestCase
from django.contrib.auth import get_user_model
from Auditoria.models import RegistroAuditoria


class AuditoriaTests(TestCase):
    def test_only_staff_can_read_logs(self):
        user = get_user_model().objects.create_user(username="empleado", password="test-password")
        RegistroAuditoria.objects.create(usuario=user, accion="VENTA_NUEVA", detalles={"venta_id": 1})
        self.client.force_login(user)
        self.assertEqual(self.client.get("/auditoria/api/logs/").status_code, 403)
        user.is_staff = True
        user.save()
        response = self.client.get("/auditoria/api/logs/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["logs"][0]["accion"], "VENTA_NUEVA")
        self.assertEqual(response.json()["logs"][0]["detalles"]["venta_id"], 1)
