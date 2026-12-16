from django.core.cache import cache
from rest_framework.test import APITestCase
from HOME.test_helpers import user_with_role


class LoginIntegrationTests(APITestCase):
    def setUp(self):
        cache.clear()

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

    def test_logout_revokes_the_presented_token(self):
        _, _, token = user_with_role("jefe", "JEFE")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

        response = self.client.post("/auth/api/logout/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(token.__class__.objects.filter(pk=token.pk).exists())
        response = self.client.post("/auth/api/logout/")
        self.assertEqual(response.status_code, 401)

    def test_legacy_login_route_cannot_bypass_rate_limit(self):
        cache.clear()
        user, _, _ = user_with_role("cliente", "CLIENTE")
        payload = {"username": user.username, "password": "test-password"}

        for attempt in range(10):
            url = "/api/token-auth/" if attempt == 0 else "/auth/api/login/"
            response = self.client.post(url, payload, format="json")
            self.assertEqual(response.status_code, 200, response.data)

        blocked = self.client.post("/api/token-auth/", payload, format="json")
        self.assertEqual(blocked.status_code, 429)
