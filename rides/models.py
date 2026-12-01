import random

from django.conf import settings
from django.db import models


def generate_otp():
    return f"{random.randint(0, 9999):04d}"


class Ride(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        ACCEPTED = "accepted", "Accepted"
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        WALLET = "wallet", "Wallet"

    class PaymentStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"

    ACTIVE_STATUSES = (Status.REQUESTED, Status.ACCEPTED, Status.IN_PROGRESS)

    passenger = models.ForeignKey(settings.AUTH_USER_MODEL,
                                  on_delete=models.CASCADE,
                                  related_name="rides")
    driver = models.ForeignKey("drivers.Driver", null=True, blank=True,
                               on_delete=models.SET_NULL,
                               related_name="rides")
    pickup_address = models.CharField(max_length=255)
    pickup_lat = models.FloatField()
    pickup_lng = models.FloatField()
    drop_address = models.CharField(max_length=255)
    drop_lat = models.FloatField()
    drop_lng = models.FloatField()
    vehicle_type = models.CharField(max_length=10)  # bike / auto / sedan / suv
    distance_km = models.DecimalField(max_digits=6, decimal_places=2)
    duration_min = models.PositiveIntegerField(default=0)
    base_fare = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    distance_fare = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    time_fare = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    fare = models.DecimalField(max_digits=8, decimal_places=2)
    status = models.CharField(max_length=12, choices=Status.choices,
                              default=Status.REQUESTED)
    otp = models.CharField(max_length=4, default=generate_otp)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices,
                                      default=PaymentMethod.CASH)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices,
                                      default=PaymentStatus.PENDING)
    rating = models.PositiveSmallIntegerField(null=True, blank=True)
    review = models.CharField(max_length=500, blank=True)
    cancel_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Ride #{self.pk} ({self.status})"
