from rest_framework import serializers

from .models import Driver


class VehicleSerializer(serializers.Serializer):
    """Vehicle details sent by a driver at registration."""
    vehicle_type = serializers.ChoiceField(choices=Driver.VehicleType.choices)
    vehicle_name = serializers.CharField(max_length=60)
    vehicle_number = serializers.CharField(max_length=20)
    vehicle_color = serializers.CharField(max_length=30)
    licence_number = serializers.CharField(max_length=30)

    def validate_vehicle_number(self, value):
        value = value.upper().strip()
        if Driver.objects.filter(vehicle_number=value).exists():
            raise serializers.ValidationError("This vehicle is already registered.")
        return value

    def validate_licence_number(self, value):
        value = value.upper().strip()
        if Driver.objects.filter(licence_number=value).exists():
            raise serializers.ValidationError("This licence is already registered.")
        return value


class DriverSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Driver
        fields = ["id", "name", "phone", "email", "vehicle_type", "vehicle_name",
                  "vehicle_number", "vehicle_color", "licence_number",
                  "is_available", "is_verified", "current_lat", "current_lng",
                  "rating", "total_rides", "total_earnings", "created_at"]
        read_only_fields = fields


class PublicDriverSerializer(serializers.ModelSerializer):
    """What a passenger may see about their driver."""
    name = serializers.CharField(source="user.name", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = Driver
        fields = ["id", "name", "phone", "vehicle_type", "vehicle_name",
                  "vehicle_number", "vehicle_color", "rating",
                  "current_lat", "current_lng"]
        read_only_fields = fields


class AvailabilitySerializer(serializers.Serializer):
    is_available = serializers.BooleanField()
    lat = serializers.FloatField(required=False, min_value=-90, max_value=90)
    lng = serializers.FloatField(required=False, min_value=-180, max_value=180)


class LocationSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lng = serializers.FloatField(min_value=-180, max_value=180)
