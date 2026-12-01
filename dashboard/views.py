"""Admin-only platform oversight APIs."""
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole
from accounts.serializers import UserSerializer
from drivers.models import Driver
from drivers.serializers import DriverSerializer
from rides.models import Ride
from rides.serializers import RideSerializer
from rides.views import RideHistoryPagination


class AdminStatsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        completed = Ride.objects.filter(status=Ride.Status.COMPLETED)
        return Response({
            "total_users": User.objects.filter(role=User.Role.USER).count(),
            "total_drivers": Driver.objects.count(),
            "online_drivers": Driver.objects.filter(is_available=True).count(),
            "active_rides": Ride.objects.filter(status__in=Ride.ACTIVE_STATUSES).count(),
            "completed_rides": completed.count(),
            "cancelled_rides": Ride.objects.filter(status=Ride.Status.CANCELLED).count(),
            "total_revenue": completed.aggregate(s=Sum("fare"))["s"] or 0,
            "pending_verifications": Driver.objects.filter(is_verified=False).count(),
        })


class AdminUsersView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = UserSerializer
    pagination_class = RideHistoryPagination

    def get_queryset(self):
        qs = User.objects.order_by("-date_joined")
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(role=role)
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q))
        return qs


class AdminDriversView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = DriverSerializer
    pagination_class = RideHistoryPagination

    def get_queryset(self):
        qs = Driver.objects.select_related("user").order_by("is_verified", "-created_at")
        verified = self.request.query_params.get("verified")
        if verified in ("true", "false"):
            qs = qs.filter(is_verified=verified == "true")
        return qs


class AdminRidesView(generics.ListAPIView):
    permission_classes = [IsAdminRole]
    serializer_class = RideSerializer
    pagination_class = RideHistoryPagination

    def get_queryset(self):
        qs = Ride.objects.select_related("passenger", "driver__user")
        st = self.request.query_params.get("status")
        if st:
            qs = qs.filter(status__in=st.split(","))
        return qs


class VerifySerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["verify", "reject"])


class VerifyDriverView(APIView):
    permission_classes = [IsAdminRole]

    def put(self, request, pk):
        s = VerifySerializer(data=request.data)
        s.is_valid(raise_exception=True)
        driver = get_object_or_404(Driver, pk=pk)
        driver.is_verified = s.validated_data["action"] == "verify"
        if not driver.is_verified:
            driver.is_available = False
        driver.save(update_fields=["is_verified", "is_available"])
        return Response(DriverSerializer(driver).data, status=status.HTTP_200_OK)
