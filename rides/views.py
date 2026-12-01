from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, F, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsDriver, IsPassenger
from drivers.models import Driver

from . import events
from .fare import calculate_fare, estimate_all, estimate_duration_min, haversine_km
from .models import Ride
from .serializers import (BookRideSerializer, CancelRideSerializer,
                          EstimateSerializer, PayRideSerializer,
                          RateRideSerializer, RideRequestSerializer,
                          RideSerializer, StartRideSerializer)


def ride_response(ride, user, status_code=status.HTTP_200_OK):
    return Response(RideSerializer(ride, context={"user": user}).data, status=status_code)


def error(message, status_code=status.HTTP_400_BAD_REQUEST):
    return Response({"detail": message}, status=status_code)


class EstimateView(APIView):
    """POST /api/rides/estimate/ – fares for every vehicle type."""

    def post(self, request):
        s = EstimateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        return Response(estimate_all(**s.validated_data))


class BookRideView(APIView):
    permission_classes = [IsPassenger]

    def post(self, request):
        s = BookRideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        if Ride.objects.filter(passenger=request.user,
                               status__in=Ride.ACTIVE_STATUSES).exists():
            return error("You already have an active ride.")
        distance = haversine_km(d["pickup_lat"], d["pickup_lng"], d["drop_lat"], d["drop_lng"])
        if distance < 0.2:
            return error("Pickup and drop locations are too close.")
        if distance > 150:
            return error("Rides longer than 150 km are not supported.")
        duration = estimate_duration_min(distance)
        fare = calculate_fare(d["vehicle_type"], distance, duration)
        if (d["payment_method"] == Ride.PaymentMethod.WALLET
                and request.user.wallet_balance < fare["total"]):
            return error("Insufficient wallet balance. Top up your wallet or pick another payment method.")
        ride = Ride.objects.create(
            passenger=request.user, distance_km=Decimal(str(distance)),
            duration_min=duration, base_fare=fare["base_fare"],
            distance_fare=fare["distance_fare"], time_fare=fare["time_fare"],
            fare=fare["total"], **d)
        events.new_ride_request(ride)
        return ride_response(ride, request.user, status.HTTP_201_CREATED)


class RideHistoryPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class RideHistoryView(generics.ListAPIView):
    """GET /api/rides/history/?status=completed,cancelled&page=1"""
    serializer_class = RideSerializer
    pagination_class = RideHistoryPagination

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.DRIVER and hasattr(user, "driver_profile"):
            qs = Ride.objects.filter(driver=user.driver_profile)
        else:
            qs = Ride.objects.filter(passenger=user)
        statuses = self.request.query_params.get("status")
        if statuses:
            qs = qs.filter(status__in=[s.strip() for s in statuses.split(",")])
        return qs.select_related("passenger", "driver__user")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "user": self.request.user}


class PassengerSummaryView(APIView):
    permission_classes = [IsPassenger]

    def get(self, request):
        rides = Ride.objects.filter(passenger=request.user)
        completed = rides.filter(status=Ride.Status.COMPLETED)
        active = rides.filter(status__in=Ride.ACTIVE_STATUSES).first()
        return Response({
            "total_rides": rides.count(),
            "completed_rides": completed.count(),
            "total_spent": completed.aggregate(s=Sum("fare"))["s"] or 0,
            "wallet_balance": request.user.wallet_balance,
            "member_since": request.user.date_joined,
            "active_ride_id": active.id if active else None,
        })


class AvailableRidesView(APIView):
    """Open ride requests a verified driver can accept."""
    permission_classes = [IsDriver]

    def get(self, request):
        driver = request.user.driver_profile
        if not driver.is_verified:
            return Response([])
        rides = Ride.objects.filter(status=Ride.Status.REQUESTED,
                                    vehicle_type=driver.vehicle_type
                                    ).select_related("passenger")[:20]
        return Response(RideRequestSerializer(rides, many=True).data)


class RideDetailView(APIView):
    def get(self, request, pk):
        ride = get_object_or_404(Ride.objects.select_related("passenger", "driver__user"), pk=pk)
        user = request.user
        driver = getattr(user, "driver_profile", None)
        allowed = (
            ride.passenger_id == user.pk
            or user.is_admin_role
            or (driver is not None and ride.driver_id == driver.pk)
            or (driver is not None and driver.is_verified
                and ride.status == Ride.Status.REQUESTED
                and ride.vehicle_type == driver.vehicle_type)
        )
        if not allowed:
            return error("You do not have access to this ride.", status.HTTP_403_FORBIDDEN)
        return ride_response(ride, user)


class AcceptRideView(APIView):
    permission_classes = [IsDriver]

    def put(self, request, pk):
        with transaction.atomic():
            driver = Driver.objects.select_for_update().get(user=request.user)
            if not driver.is_verified:
                return error("Your account is awaiting admin verification.", status.HTTP_403_FORBIDDEN)
            if Ride.objects.filter(driver=driver, status__in=Ride.ACTIVE_STATUSES).exists():
                return error("Finish your current ride first.")
            ride = get_object_or_404(Ride.objects.select_for_update(), pk=pk)
            if ride.status != Ride.Status.REQUESTED:
                return error("This ride is no longer available.", status.HTTP_409_CONFLICT)
            if ride.vehicle_type != driver.vehicle_type:
                return error("This ride needs a different vehicle type.")
            ride.driver = driver
            ride.status = Ride.Status.ACCEPTED
            ride.accepted_at = timezone.now()
            ride.save()
            driver.is_available = False
            driver.save(update_fields=["is_available"])
            events.request_removed(ride)
            events.ride_changed(ride)
        return ride_response(ride, request.user)


def _assigned_ride(request, pk):
    """Lock and return a ride assigned to the requesting driver."""
    return get_object_or_404(Ride.objects.select_for_update(), pk=pk,
                             driver__user=request.user)


class StartRideView(APIView):
    permission_classes = [IsDriver]

    def put(self, request, pk):
        s = StartRideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            ride = _assigned_ride(request, pk)
            if ride.status != Ride.Status.ACCEPTED:
                return error("Only an accepted ride can be started.")
            if s.validated_data["otp"] != ride.otp:
                return error("Incorrect OTP. Please check with the passenger.")
            ride.status = Ride.Status.IN_PROGRESS
            ride.started_at = timezone.now()
            ride.save()
            events.ride_changed(ride)
        return ride_response(ride, request.user)


class CompleteRideView(APIView):
    permission_classes = [IsDriver]

    def put(self, request, pk):
        with transaction.atomic():
            ride = _assigned_ride(request, pk)
            if ride.status != Ride.Status.IN_PROGRESS:
                return error("Only a ride in progress can be completed.")
            ride.status = Ride.Status.COMPLETED
            ride.completed_at = timezone.now()
            if ride.payment_method == Ride.PaymentMethod.WALLET:
                paid = User.objects.filter(pk=ride.passenger_id,
                                           wallet_balance__gte=ride.fare
                                           ).update(wallet_balance=F("wallet_balance") - ride.fare)
                if paid:
                    ride.payment_status = Ride.PaymentStatus.COMPLETED
            ride.save()
            Driver.objects.filter(pk=ride.driver_id).update(
                total_rides=F("total_rides") + 1,
                total_earnings=F("total_earnings") + ride.fare,
                is_available=True)
            events.ride_changed(ride)
        return ride_response(ride, request.user)


class CancelRideView(APIView):
    def put(self, request, pk):
        s = CancelRideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            ride = get_object_or_404(Ride.objects.select_for_update(), pk=pk)
            driver = getattr(request.user, "driver_profile", None)
            is_passenger = ride.passenger_id == request.user.pk
            is_driver = driver is not None and ride.driver_id == driver.pk
            if not (is_passenger or is_driver):
                return error("You cannot cancel this ride.", status.HTTP_403_FORBIDDEN)
            if ride.status not in (Ride.Status.REQUESTED, Ride.Status.ACCEPTED):
                return error("This ride can no longer be cancelled.")
            was_requested = ride.status == Ride.Status.REQUESTED
            ride.status = Ride.Status.CANCELLED
            default_reason = "Cancelled by passenger" if is_passenger else "Cancelled by driver"
            ride.cancel_reason = s.validated_data.get("reason") or default_reason
            ride.save()
            if ride.driver_id:
                Driver.objects.filter(pk=ride.driver_id).update(is_available=True)
            if was_requested:
                events.request_removed(ride)
            events.ride_changed(ride)
        return ride_response(ride, request.user)


class RateRideView(APIView):
    permission_classes = [IsPassenger]

    def put(self, request, pk):
        s = RateRideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        with transaction.atomic():
            ride = get_object_or_404(Ride.objects.select_for_update(), pk=pk,
                                     passenger=request.user)
            if ride.status != Ride.Status.COMPLETED:
                return error("You can only rate a completed ride.")
            if ride.rating:
                return error("You have already rated this ride.")
            ride.rating = s.validated_data["rating"]
            ride.review = s.validated_data.get("review", "")
            ride.save(update_fields=["rating", "review"])
            if ride.driver_id:
                avg = Ride.objects.filter(driver_id=ride.driver_id, rating__isnull=False
                                          ).aggregate(a=Avg("rating"))["a"]
                Driver.objects.filter(pk=ride.driver_id).update(rating=round(avg, 1))
        return ride_response(ride, request.user)


class PayRideView(APIView):
    """Settle a completed ride (cash / card, or wallet if not auto-debited)."""
    permission_classes = [IsPassenger]

    def put(self, request, pk):
        s = PayRideSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        method = s.validated_data["method"]
        with transaction.atomic():
            ride = get_object_or_404(Ride.objects.select_for_update(), pk=pk,
                                     passenger=request.user)
            if ride.status != Ride.Status.COMPLETED:
                return error("You can pay only after the ride is completed.")
            if ride.payment_status == Ride.PaymentStatus.COMPLETED:
                return error("This ride is already paid.")
            if method == Ride.PaymentMethod.WALLET:
                paid = User.objects.filter(pk=request.user.pk,
                                           wallet_balance__gte=ride.fare
                                           ).update(wallet_balance=F("wallet_balance") - ride.fare)
                if not paid:
                    return error("Insufficient wallet balance.")
            ride.payment_method = method
            ride.payment_status = Ride.PaymentStatus.COMPLETED
            ride.save(update_fields=["payment_method", "payment_status"])
            events.ride_changed(ride)
        return ride_response(ride, request.user)
