from rest_framework.test import APITestCase

from accounts.models import User
from drivers.models import Driver


class AdminApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(username="a@t.com", email="a@t.com", password="x123456",
                                                   name="Admin", role="admin")
        self.passenger = User.objects.create_user(username="p@t.com", email="p@t.com", password="x123456",
                                                  name="P", role="user")
        driver_user = User.objects.create_user(username="d@t.com", email="d@t.com", password="x123456",
                                               name="D", role="driver")
        self.driver = Driver.objects.create(user=driver_user, vehicle_type="auto", vehicle_name="Bajaj RE",
                                            vehicle_number="AP03TA1111", vehicle_color="Yellow",
                                            licence_number="L1")

    def test_non_admin_forbidden(self):
        self.client.force_authenticate(self.passenger)
        self.assertEqual(self.client.get("/api/admin/stats/").status_code, 403)

    def test_stats_and_verify(self):
        self.client.force_authenticate(self.admin)
        stats = self.client.get("/api/admin/stats/").data
        self.assertEqual(stats["total_users"], 1)
        self.assertEqual(stats["pending_verifications"], 1)
        res = self.client.put(f"/api/admin/drivers/{self.driver.id}/verify/", {"action": "verify"}, format="json")
        self.assertTrue(res.data["is_verified"])
        self.assertEqual(self.client.get("/api/admin/stats/").data["pending_verifications"], 0)
        self.assertEqual(self.client.get("/api/admin/users/?q=p@t").data["count"], 1)


class PageTests(APITestCase):
    def test_pages_render(self):
        for url in ["/", "/login/", "/register/", "/help/", "/dashboard/", "/book/",
                    "/rides/1/track/", "/history/", "/profile/", "/driver/",
                    "/driver/rides/1/", "/driver/earnings/", "/admin-panel/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_health(self):
        self.assertEqual(self.client.get("/api/health/").json()["status"], "ok")
