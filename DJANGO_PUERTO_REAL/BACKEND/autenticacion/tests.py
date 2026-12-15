from rest_framework.test import APITestCase
from HOME.test_helpers import user_with_role


class LoginIntegrationTests(APITestCase):
    def test_login_returns_role_and_reuses_token(self):
        user, _, token = user_with_role("empleado", "EMPLEADO")
        response = self.client.post("/auth/api/login/", {"username": user.username,
            "password": "test-password"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rol"], "EMPLEADO")
        self.assertEqual(response.data["token"], token.key)

    def test_invalid_password_is_rejected(self):
        user, _, _ = user_with_role("empleado", "EMPLEADO")
        response = self.client.post("/auth/api/login/", {"username": user.username,
            "password": "incorrecta"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.data)
