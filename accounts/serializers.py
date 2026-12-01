from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from drivers.models import Driver
from drivers.serializers import VehicleSerializer

from .models import User


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "name", "email", "phone", "role", "wallet_balance",
                  "date_joined"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    vehicle = serializers.DictField(required=False, write_only=True)

    class Meta:
        model = User
        fields = ["name", "email", "phone", "password", "role", "vehicle"]

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

    def validate_role(self, value):
        if value == User.Role.ADMIN:
            raise serializers.ValidationError(
                "Admin sign-up is not allowed.")
        return value

    def validate(self, attrs):
        if attrs.get("role") == User.Role.DRIVER:
            vehicle = VehicleSerializer(data=attrs.get("vehicle") or {})
            vehicle.is_valid(raise_exception=True)
            attrs["vehicle"] = vehicle.validated_data
        else:
            attrs.pop("vehicle", None)
        return attrs

    @transaction.atomic
    def create(self, data):
        vehicle = data.pop("vehicle", None)
        data["username"] = data["email"]
        user = User.objects.create_user(**data)   # hashes password
        if user.role == User.Role.DRIVER:
            Driver.objects.create(user=user, **(vehicle or {}))
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["name", "phone"]


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value


class WalletTopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=8, decimal_places=2,
                                      min_value=1, max_value=10000)
