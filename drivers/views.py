from django.db.models import Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsDriver
from rides.fare import haversine_km
from rides.models import Ride

from .models import Driver
from .serializers import (AvailabilitySerializer, DriverSerializer,
                          LocationSerializer, PublicDriverSerializer)


class NearbyDriversView(APIView):
    """GET /api/drivers/nearby/?lat=..&lng=..&radius=5&vehicle_type=sedan"""

    def get(self, request):
        try:
            lat = float(request.query_params["lat"])
            lng = float(request.query_params["lng"])
            radius = min(float(request.query_params.get("radius", 5)), 50)
        except (KeyError, ValueError):
            return Response({"detail": "lat and lng are required numbers."},
                            status=status.HTTP_400_BAD_REQUEST)
        drivers = Driver.objects.select_related("user").filter(
            is_available=True, is_verified=True,
            current_lat__isnull=False, current_lng__isnull=False)
        vehicle_type = request.query_params.get("vehicle_type")
        if vehicle_type:
            drivers = drivers.filter(vehicle_type=vehicle_type)
        nearby = []
        for d in drivers:
            dist = haversine_km(lat, lng, d.current_lat, d.current_lng)
            if dist <= radius:
                item = PublicDriverSerializer(d).data
                item.pop("phone")
                item["distance_km"] = dist
                nearby.append(item)
        nearby.sort(key=lambda x: x["distance_km"])
        return Response(nearby)


class DriverStatsView(APIView):
    permission_classes = [IsDriver]

    def get(self, request):
        driver = request.user.driver_profile
        completed = Ride.objects.filter(driver=driver, status=Ride.Status.COMPLETED)
        today = timezone.localdate()
        today_earnings = completed.filter(
            completed_at__date=today).aggregate(s=Sum("fare"))["s"] or 0
        active = Ride.objects.filter(driver=driver, status__in=Ride.ACTIVE_STATUSES).first()
        return Response({
            "driver": DriverSerializer(driver).data,
            "today_earnings": today_earnings,
            "today_rides": completed.filter(completed_at__date=today).count(),
            "total_earnings": driver.total_earnings,
            "total_rides": driver.total_rides,
            "rating": driver.rating,
            "active_ride_id": active.id if active else None,
        })


class AvailabilityView(APIView):
    permission_classes = [IsDriver]

    def put(self, request):
        driver = request.user.driver_profile
        serializer = AvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        want = serializer.validated_data["is_available"]
        if want and not driver.is_verified:
            return Response({"detail": "Your account is awaiting admin verification."},
                            status=status.HTTP_403_FORBIDDEN)
        if want and Ride.objects.filter(driver=driver,
                                        status__in=Ride.ACTIVE_STATUSES).exists():
            return Response({"detail": "Finish your current ride first."},
                            status=status.HTTP_400_BAD_REQUEST)
        driver.is_available = want
        if "lat" in serializer.validated_data and "lng" in serializer.validated_data:
            driver.current_lat = serializer.validated_data["lat"]
            driver.current_lng = serializer.validated_data["lng"]
        driver.save()
        return Response(DriverSerializer(driver).data)


class DriverLocationView(APIView):
    permission_classes = [IsDriver]

    def put(self, request):
        serializer = LocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        driver = request.user.driver_profile
        driver.current_lat = serializer.validated_data["lat"]
        driver.current_lng = serializer.validated_data["lng"]
        driver.save(update_fields=["current_lat", "current_lng"])
        return Response({"detail": "Location updated."})
