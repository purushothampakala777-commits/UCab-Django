from django.conf import settings
from django.db import models


class Driver(models.Model):
    class VehicleType(models.TextChoices):
        AUTO = "auto", "Auto"
        BIKE = "bike", "Bike"
        SEDAN = "sedan", "Sedan"
        SUV = "suv", "SUV"

    user = models.OneToOneField(settings.AUTH_USER_MODEL,
                                on_delete=models.CASCADE,
                                related_name="driver_profile")
    vehicle_type = models.CharField(max_length=10, choices=VehicleType.choices)
    vehicle_name = models.CharField(max_length=60)
    vehicle_number = models.CharField(max_length=20, unique=True)
    vehicle_color = models.CharField(max_length=30)
    licence_number = models.CharField(max_length=30, unique=True)
    is_available = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    current_lat = models.FloatField(null=True, blank=True)
    current_lng = models.FloatField(null=True, blank=True)
    rating = models.DecimalField(max_digits=2, decimal_places=1, default=5.0)
    total_rides = models.PositiveIntegerField(default=0)
    total_earnings = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.vehicle_number = self.vehicle_number.upper().strip()
        self.licence_number = self.licence_number.upper().strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.name} – {self.vehicle_number}"
