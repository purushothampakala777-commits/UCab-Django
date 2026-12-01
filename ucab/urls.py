from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from django.utils import timezone
from django.views.generic import TemplateView


def health(request):
    return JsonResponse({"status": "ok", "message": "UCAB API is running",
                         "timestamp": timezone.now().isoformat()})


def page(template, **extra):
    return TemplateView.as_view(template_name=template, extra_context=extra)


api_patterns = [
    path("health/", health, name="health"),
    path("auth/", include("accounts.urls")),
    path("drivers/", include("drivers.urls")),
    path("rides/", include("rides.urls")),
    path("admin/", include("dashboard.urls")),
]

page_patterns = [
    path("", page("landing.html"), name="landing"),
    path("login/", page("login.html"), name="login-page"),
    path("register/", page("register.html"), name="register-page"),
    path("help/", page("help.html"), name="help-page"),
    # passenger
    path("dashboard/", page("dashboard.html"), name="dashboard-page"),
    path("book/", page("book_ride.html"), name="book-page"),
    path("rides/<int:ride_id>/track/", page("ride_tracking.html"), name="track-page"),
    path("history/", page("history.html"), name="history-page"),
    path("profile/", page("profile.html"), name="profile-page"),
    # driver
    path("driver/", page("driver_dashboard.html"), name="driver-page"),
    path("driver/rides/<int:ride_id>/", page("driver_ride.html"), name="driver-ride-page"),
    path("driver/earnings/", page("driver_earnings.html"), name="driver-earnings-page"),
    # admin
    path("admin-panel/", page("admin_dashboard.html"), name="admin-panel-page"),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include(api_patterns)),
    *page_patterns,
]
