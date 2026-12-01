from rest_framework import serializers

from drivers.models import Driver
from drivers.serializers import PublicDriverSerializer

from .models import Ride


class PassengerMiniSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    phone = serializers.CharField()


class RideSerializer(serializers.ModelSerializer):
    passenger = PassengerMiniSerializer(read_only=True)
    driver = PublicDriverSerializer(read_only=True)

    class Meta:
        model = Ride
        fields = ["id", "passenger", "driver", "pickup_address", "pickup_lat",
                  "pickup_lng", "drop_address", "drop_lat", "drop_lng",
                  "vehicle_type", "distance_km", "duration_min", "base_fare",
                  "distance_fare", "time_fare", "fare", "status", "otp",
                  "payment_method", "payment_status", "rating", "review",
                  "cancel_reason", "created_at", "accepted_at", "started_at",
                  "completed_at"]
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Only the passenger ever sees the pickup OTP; the driver must ask for it.
        user = self.context.get("user")
        if user is None or user.pk != instance.passenger_id:
            data.pop("otp", None)
        return data


class RideRequestSerializer(serializers.ModelSerializer):
    """Compact ride info broadcast to drivers (no passenger phone number)."""
    passenger_name = serializers.CharField(source="passenger.name")

    class Meta:
        model = Ride
        fields = ["id", "passenger_name", "pickup_address", "pickup_lat",
                  "pickup_lng", "drop_address", "drop_lat", "drop_lng",
                  "vehicle_type", "distance_km", "duration_min", "fare",
                  "payment_method", "created_at"]


class CoordinatesMixin(serializers.Serializer):
    pickup_lat = serializers.FloatField(min_value=-90, max_value=90)
    pickup_lng = serializers.FloatField(min_value=-180, max_value=180)
    drop_lat = serializers.FloatField(min_value=-90, max_value=90)
    drop_lng = serializers.FloatField(min_value=-180, max_value=180)


class EstimateSerializer(CoordinatesMixin):
    pass


class BookRideSerializer(CoordinatesMixin):
    pickup_address = serializers.CharField(max_length=255)
    drop_address = serializers.CharField(max_length=255)
    vehicle_type = serializers.ChoiceField(choices=Driver.VehicleType.choices)
    payment_method = serializers.ChoiceField(choices=Ride.PaymentMethod.choices,
                                             default=Ride.PaymentMethod.CASH)


class StartRideSerializer(serializers.Serializer):
    otp = serializers.RegexField(r"^\d{4}$", error_messages={"invalid": "Enter the 4-digit OTP."})


class CancelRideSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=200, required=False, allow_blank=True)


class RateRideSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    review = serializers.CharField(max_length=500, required=False, allow_blank=True)


class PayRideSerializer(serializers.Serializer):
    method = serializers.ChoiceField(choices=Ride.PaymentMethod.choices)
