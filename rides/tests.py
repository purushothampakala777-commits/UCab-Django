from decimal import Decimal

from asgiref.sync import async_to_sync
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import User
from drivers.models import Driver

from .fare import calculate_fare, haversine_km
from .models import Ride

PICKUP = {"pickup_address": "MG Road, Bengaluru", "pickup_lat": 12.9756, "pickup_lng": 77.6050}
DROP = {"drop_address": "Koramangala, Bengaluru", "drop_lat": 12.9352, "drop_lng": 77.6245}


def make_passenger(email="p@test.com", wallet=0):
    return User.objects.create_user(username=email, email=email, password="pass123",
                                    name="Passenger", phone="9000000001",
                                    role="user", wallet_balance=Decimal(wallet))


def make_driver(email="d@test.com", verified=True, vehicle_type="sedan", number="KA01AA0001"):
    user = User.objects.create_user(username=email, email=email, password="pass123",
                                    name="Driver", phone="9000000002", role="driver")
    return Driver.objects.create(user=user, vehicle_type=vehicle_type, vehicle_name="Dzire",
                                 vehicle_number=number, vehicle_color="White",
                                 licence_number=f"LIC{number}", is_verified=verified,
                                 is_available=verified)


class FareTests(APITestCase):
    def test_calculate_fare(self):
        fare = calculate_fare("sedan", 5, 10)   # 50 + 12*5 + 1.5*10
        self.assertEqual(fare["total"], Decimal("125.00"))
        self.assertEqual(calculate_fare("auto", 5, 10)["total"], Decimal("80.00"))
        self.assertEqual(calculate_fare("bike", 2.5, 5)["total"], Decimal("35.00"))

    def test_haversine(self):
        self.assertEqual(haversine_km(0, 0, 0, 0), 0)
        # Bengaluru MG Road -> Koramangala is roughly 5 km in a straight line
        self.assertAlmostEqual(haversine_km(12.9756, 77.6050, 12.9352, 77.6245), 4.98, delta=0.1)

    def test_estimate_endpoint(self):
        self.client.force_authenticate(make_passenger())
        res = self.client.post("/api/rides/estimate/", {**PICKUP, **DROP}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual({o["vehicle_type"] for o in res.data["options"]}, {"bike", "auto", "sedan", "suv"})


class RideLifecycleTests(APITestCase):
    def setUp(self):
        self.passenger = make_passenger(wallet=1000)
        self.driver = make_driver()
        self.p = APIClient(); self.p.force_authenticate(self.passenger)
        self.d = APIClient(); self.d.force_authenticate(self.driver.user)

    def book(self, **extra):
        return self.p.post("/api/rides/book/", {**PICKUP, **DROP, "vehicle_type": "sedan", **extra}, format="json")

    def test_full_ride_flow(self):
        res = self.book()
        self.assertEqual(res.status_code, 201, res.data)
        ride_id, otp = res.data["id"], res.data["otp"]
        self.assertEqual(len(otp), 4)
        self.assertEqual(res.data["status"], "requested")

        # driver sees the request but not the OTP
        self.assertEqual([r["id"] for r in self.d.get("/api/rides/available/").data], [ride_id])
        self.assertNotIn("otp", self.d.get(f"/api/rides/{ride_id}/").data)

        acc = self.d.put(f"/api/rides/{ride_id}/accept/")
        self.assertEqual(acc.status_code, 200, acc.data)
        self.assertEqual(acc.data["status"], "accepted")
        self.driver.refresh_from_db()
        self.assertFalse(self.driver.is_available)

        wrong = "0000" if otp != "0000" else "1111"
        self.assertEqual(self.d.put(f"/api/rides/{ride_id}/start/", {"otp": wrong}, format="json").status_code, 400)
        start = self.d.put(f"/api/rides/{ride_id}/start/", {"otp": otp}, format="json")
        self.assertEqual(start.data["status"], "in_progress")

        # an in-progress ride cannot be cancelled
        self.assertEqual(self.p.put(f"/api/rides/{ride_id}/cancel/", {}, format="json").status_code, 400)

        done = self.d.put(f"/api/rides/{ride_id}/complete/")
        self.assertEqual(done.data["status"], "completed")
        self.driver.refresh_from_db()
        self.assertEqual(self.driver.total_rides, 1)
        self.assertEqual(self.driver.total_earnings, Decimal(done.data["fare"]))
        self.assertTrue(self.driver.is_available)

        pay = self.p.put(f"/api/rides/{ride_id}/pay/", {"method": "cash"}, format="json")
        self.assertEqual(pay.data["payment_status"], "completed")
        self.assertEqual(self.p.put(f"/api/rides/{ride_id}/pay/", {"method": "cash"}, format="json").status_code, 400)

        rate = self.p.put(f"/api/rides/{ride_id}/rate/", {"rating": 4, "review": "Good"}, format="json")
        self.assertEqual(rate.data["rating"], 4)
        self.driver.refresh_from_db()
        self.assertEqual(self.driver.rating, Decimal("4.0"))
        self.assertEqual(self.p.put(f"/api/rides/{ride_id}/rate/", {"rating": 5}, format="json").status_code, 400)

        hist = self.p.get("/api/rides/history/?status=completed")
        self.assertEqual(hist.data["count"], 1)

    def test_fare_is_computed_on_server(self):
        res = self.book(fare="1.00", distance_km="0.1")
        self.assertEqual(res.status_code, 201)
        self.assertGreater(Decimal(res.data["fare"]), Decimal("100"))

    def test_only_one_active_ride(self):
        self.book()
        self.assertEqual(self.book().status_code, 400)

    def test_wallet_payment_is_debited_on_completion(self):
        ride = self.book(payment_method="wallet").data
        self.d.put(f"/api/rides/{ride['id']}/accept/")
        self.d.put(f"/api/rides/{ride['id']}/start/", {"otp": ride["otp"]}, format="json")
        done = self.d.put(f"/api/rides/{ride['id']}/complete/").data
        self.assertEqual(done["payment_status"], "completed")
        self.passenger.refresh_from_db()
        self.assertEqual(self.passenger.wallet_balance, Decimal("1000") - Decimal(done["fare"]))

    def test_wallet_booking_needs_balance(self):
        self.passenger.wallet_balance = 0
        self.passenger.save()
        self.assertEqual(self.book(payment_method="wallet").status_code, 400)

    def test_unverified_driver_cannot_accept(self):
        ride_id = self.book().data["id"]
        other = make_driver("x@test.com", verified=False, number="KA01ZZ9999")
        c = APIClient(); c.force_authenticate(other.user)
        self.assertEqual(c.put(f"/api/rides/{ride_id}/accept/").status_code, 403)

    def test_second_driver_cannot_take_accepted_ride(self):
        ride_id = self.book().data["id"]
        self.d.put(f"/api/rides/{ride_id}/accept/")
        other = make_driver("y@test.com", number="KA01YY0002")
        c = APIClient(); c.force_authenticate(other.user)
        self.assertEqual(c.put(f"/api/rides/{ride_id}/accept/").status_code, 409)

    def test_wrong_vehicle_type_cannot_accept(self):
        ride_id = self.book(vehicle_type="bike").data["id"]
        self.assertEqual(self.d.put(f"/api/rides/{ride_id}/accept/").status_code, 400)

    def test_passenger_cancel_frees_driver(self):
        ride_id = self.book().data["id"]
        self.d.put(f"/api/rides/{ride_id}/accept/")
        res = self.p.put(f"/api/rides/{ride_id}/cancel/", {"reason": "Changed plans"}, format="json")
        self.assertEqual(res.data["status"], "cancelled")
        self.driver.refresh_from_db()
        self.assertTrue(self.driver.is_available)

    def test_stranger_cannot_view_ride(self):
        ride_id = self.book().data["id"]
        c = APIClient(); c.force_authenticate(make_passenger("other@test.com"))
        self.assertEqual(c.get(f"/api/rides/{ride_id}/").status_code, 403)

    def test_driver_cannot_book(self):
        res = self.d.post("/api/rides/book/", {**PICKUP, **DROP, "vehicle_type": "sedan"}, format="json")
        self.assertEqual(res.status_code, 403)


class WebSocketTests(TransactionTestCase):
    """Real-time events over Django Channels (in-memory channel layer)."""

    def ws(self, path, user):
        from ucab.asgi import application
        token = str(RefreshToken.for_user(user).access_token) if user else ""
        return WebsocketCommunicator(application, f"{path}?token={token}",
                                     headers=[(b"origin", b"http://localhost")])

    def test_driver_receives_new_request_and_passenger_gets_status(self):
        passenger, driver = make_passenger(), make_driver()

        async def scenario():
            drv = self.ws("/ws/drivers/", driver.user)
            connected, _ = await drv.connect()
            self.assertTrue(connected)

            from channels.db import database_sync_to_async

            @database_sync_to_async
            def book():
                c = APIClient(); c.force_authenticate(passenger)
                return c.post("/api/rides/book/", {**PICKUP, **DROP, "vehicle_type": "sedan"}, format="json").data

            ride = await book()
            msg = await drv.receive_json_from(timeout=3)
            self.assertEqual(msg["type"], "new_ride_request")
            self.assertEqual(msg["data"]["id"], ride["id"])
            self.assertNotIn("otp", msg["data"])

            pax = self.ws(f"/ws/rides/{ride['id']}/", passenger)
            self.assertTrue((await pax.connect())[0])

            @database_sync_to_async
            def accept():
                c = APIClient(); c.force_authenticate(driver.user)
                return c.put(f"/api/rides/{ride['id']}/accept/").status_code

            self.assertEqual(await accept(), 200)
            removed = await drv.receive_json_from(timeout=3)
            self.assertEqual(removed["type"], "request_removed")
            status_msg = await pax.receive_json_from(timeout=3)
            self.assertEqual(status_msg["data"]["status"], "accepted")
            updated = await pax.receive_json_from(timeout=3)
            self.assertEqual(updated["type"], "ride_updated")

            # driver location is relayed to the passenger
            ride_drv = self.ws(f"/ws/rides/{ride['id']}/", driver.user)
            self.assertTrue((await ride_drv.connect())[0])
            await ride_drv.send_json_to({"type": "update_location", "lat": 12.97, "lng": 77.59})
            loc = await pax.receive_json_from(timeout=3)
            self.assertEqual(loc["type"], "driver_location")
            self.assertEqual(loc["data"]["lat"], 12.97)

            for c in (drv, pax, ride_drv):
                await c.disconnect()

        async_to_sync(scenario)()

    def test_ride_socket_rejects_strangers_and_anonymous(self):
        passenger = make_passenger()
        ride = Ride.objects.create(passenger=passenger, vehicle_type="sedan", distance_km=5,
                                   fare=125, **PICKUP, **DROP)
        stranger = make_passenger("s@test.com")

        async def scenario():
            for user in (stranger, None):
                comm = self.ws(f"/ws/rides/{ride.id}/", user)
                connected, _ = await comm.connect()
                self.assertFalse(connected)

        async_to_sync(scenario)()
