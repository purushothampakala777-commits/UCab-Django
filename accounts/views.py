from django.contrib.auth import authenticate
from django.db import transaction
from django.db.models import F
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import User
from .permissions import IsPassenger
from .serializers import (ChangePasswordSerializer, LoginSerializer,
                          ProfileSerializer, RegisterSerializer,
                          UserSerializer, WalletTopUpSerializer)


def token_response(user, status_code=status.HTTP_200_OK):
    refresh = RefreshToken.for_user(user)
    return Response({"user": UserSerializer(user).data,
                     "access": str(refresh.access_token),
                     "refresh": str(refresh)},
                    status=status_code)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return token_response(user, status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request,
                            email=serializer.validated_data["email"].strip().lower(),
                            password=serializer.validated_data["password"])
        if user is None:
            return Response({"detail": "Invalid email or password."},
                            status=status.HTTP_401_UNAUTHORIZED)
        return token_response(user)


class MeView(APIView):
    def get(self, request):
        data = UserSerializer(request.user).data
        if hasattr(request.user, "driver_profile"):
            from drivers.serializers import DriverSerializer
            data["driver"] = DriverSerializer(request.user.driver_profile).data
        return Response(data)


class ProfileView(APIView):
    def put(self, request):
        serializer = ProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    def put(self, request):
        serializer = ChangePasswordSerializer(data=request.data,
                                              context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response({"detail": "Password updated successfully."})


class WalletTopUpView(APIView):
    permission_classes = [IsPassenger]

    def post(self, request):
        serializer = WalletTopUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            User.objects.filter(pk=request.user.pk).update(
                wallet_balance=F("wallet_balance") + serializer.validated_data["amount"])
        request.user.refresh_from_db()
        return Response(UserSerializer(request.user).data)
