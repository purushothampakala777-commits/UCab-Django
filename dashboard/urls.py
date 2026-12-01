from django.urls import path

from . import views

urlpatterns = [
    path("stats/", views.AdminStatsView.as_view(), name="admin-stats"),
    path("users/", views.AdminUsersView.as_view(), name="admin-users"),
    path("drivers/", views.AdminDriversView.as_view(), name="admin-drivers"),
    path("drivers/<int:pk>/verify/", views.VerifyDriverView.as_view(), name="admin-verify-driver"),
    path("rides/", views.AdminRidesView.as_view(), name="admin-rides"),
]
