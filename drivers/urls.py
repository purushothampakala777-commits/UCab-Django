from django.urls import path

from . import views

urlpatterns = [
    path("nearby/", views.NearbyDriversView.as_view(), name="drivers-nearby"),
    path("stats/", views.DriverStatsView.as_view(), name="drivers-stats"),
    path("availability/", views.AvailabilityView.as_view(), name="drivers-availability"),
    path("location/", views.DriverLocationView.as_view(), name="drivers-location"),
]
