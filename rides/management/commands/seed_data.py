"""Load demo data: one passenger, one verified driver and two completed rides.

    python manage.py seed_data            # add demo data (skips if present)
    python manage.py seed_data --reset    # delete demo accounts first

Demo accounts (for local testing only):
    passenger  user@ucab.com   / user123
    driver     driver@ucab.com / driver123
Create the admin separately with `python manage.py create_admin`.
"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from drivers.models import Driver
from rides.fare import calculate_fare, estimate_duration_min, haversine_km
from rides.models import Ride

PLACES = {
    "MG Road, Bengaluru": (12.9756, 77.6050),
    "Koramangala, Bengaluru": (12.9352, 77.6245),
    "Majestic Bus Stand, Bengaluru": (12.9767, 77.5713),
}


class Command(BaseCommand):
    help = "Create demo passenger, driver and sample rides"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="Delete the demo accounts before seeding")

    @transaction.atomic
    def handle(self, *args, **opts):
        emails = ["user@ucab.com", "driver@ucab.com"]
        if opts["reset"]:
            User.objects.filter(email__in=emails).delete()
        if User.objects.filter(email__in=emails).exists():
            self.stdout.write(self.style.WARNING("Demo data already exists (use --reset)."))
            return

        passenger = User.objects.create_user(
            username="user@ucab.com", email="user@ucab.com", password="user123",
            name="John Doe", phone="9876543210", role=User.Role.USER,
            wallet_balance=Decimal("500"))
        driver_user = User.objects.create_user(
            username="driver@ucab.com", email="driver@ucab.com", password="driver123",
            name="Rajesh Kumar", phone="9123456789", role=User.Role.DRIVER)
        driver = Driver.objects.create(
            user=driver_user, vehicle_type="sedan", vehicle_name="Maruti Swift Dzire",
            vehicle_number="KA01AB1234", vehicle_color="White",
            licence_number="KA0120210012345", is_verified=True, is_available=False,
            current_lat=12.9716, current_lng=77.5946)

        trips = [("MG Road, Bengaluru", "Koramangala, Bengaluru", 5, "cash"),
                 ("Koramangala, Bengaluru", "Majestic Bus Stand, Bengaluru", 4, "wallet")]
        for i, (src, dst, rating, method) in enumerate(trips):
            (plat, plng), (dlat, dlng) = PLACES[src], PLACES[dst]
            dist = haversine_km(plat, plng, dlat, dlng)
            dur = estimate_duration_min(dist)
            fare = calculate_fare("sedan", dist, dur)
            done = timezone.now() - timedelta(days=2 - i, hours=1)
            Ride.objects.create(
                passenger=passenger, driver=driver, pickup_address=src,
                pickup_lat=plat, pickup_lng=plng, drop_address=dst,
                drop_lat=dlat, drop_lng=dlng, vehicle_type="sedan",
                distance_km=Decimal(str(dist)), duration_min=dur,
                base_fare=fare["base_fare"], distance_fare=fare["distance_fare"],
                time_fare=fare["time_fare"], fare=fare["total"],
                status=Ride.Status.COMPLETED, payment_method=method,
                payment_status=Ride.PaymentStatus.COMPLETED, rating=rating,
                accepted_at=done - timedelta(minutes=dur + 5),
                started_at=done - timedelta(minutes=dur), completed_at=done)
            driver.total_rides += 1
            driver.total_earnings += fare["total"]
        driver.rating = Decimal("4.5")
        driver.save()
        self.stdout.write(self.style.SUCCESS(
            "Demo data created: user@ucab.com / user123, driver@ucab.com / driver123"))
