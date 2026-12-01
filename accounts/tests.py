from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APITestCase

from drivers.models import Driver

from .models import User

VEHICLE = {"vehicle_type": "sedan", "vehicle_name": "Swift Dzire",
           "vehicle_number": "ap03ab1234", "vehicle_color": "White",
           "licence_number": "ap0320200001234"}


class AuthTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset login/register throttling between tests

    def register(self, **extra):
        body = {"name": "Test User", "email": "Test@Example.com", "phone": "9000000000",
                "password": "secret123", "role": "user", **extra}
        return self.client.post("/api/auth/register/", body, format="json")

    def test_register_passenger_returns_tokens_and_hashes_password(self):
        res = self.register()
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", res.data)
        self.assertIn("refresh", res.data)
        user = User.objects.get(email="test@example.com")
        self.assertEqual(user.role, "user")
        self.assertNotEqual(user.password, "secret123")
        self.assertTrue(user.check_password("secret123"))

    def test_register_driver_creates_unverified_driver_profile(self):
        res = self.register(role="driver", vehicle=VEHICLE)
        self.assertEqual(res.status_code, status.HTTP_201_CREATED, res.data)
        driver = Driver.objects.get(user__email="test@example.com")
        self.assertEqual(driver.vehicle_number, "AP03AB1234")
        self.assertFalse(driver.is_verified)

    def test_driver_registration_requires_vehicle(self):
        res = self.register(role="driver")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.exists())

    def test_cannot_self_register_as_admin(self):
        res = self.register(role="admin")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_email_rejected(self):
        self.register()
        res = self.register(email="test@example.com")
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login(self):
        self.register()
        ok = self.client.post("/api/auth/login/", {"email": "TEST@example.com", "password": "secret123"}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data["user"]["email"], "test@example.com")
        bad = self.client.post("/api/auth/login/", {"email": "test@example.com", "password": "nope"}, format="json")
        self.assertEqual(bad.status_code, 401)

    def test_me_requires_token(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        token = self.register().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get("/api/auth/me/").data["name"], "Test User")

    def test_change_password(self):
        token = self.register().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        wrong = self.client.put("/api/auth/change-password/",
                                {"current_password": "x", "new_password": "newpass1"}, format="json")
        self.assertEqual(wrong.status_code, 400)
        ok = self.client.put("/api/auth/change-password/",
                             {"current_password": "secret123", "new_password": "newpass1"}, format="json")
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(User.objects.get().check_password("newpass1"))

    def test_wallet_topup(self):
        token = self.register().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        res = self.client.post("/api/auth/wallet/topup/", {"amount": "250"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["wallet_balance"], "250.00")
        too_much = self.client.post("/api/auth/wallet/topup/", {"amount": "999999"}, format="json")
        self.assertEqual(too_much.status_code, 400)
