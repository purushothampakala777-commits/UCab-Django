from django.contrib import admin

from .models import Driver


@admin.register(Driver)
class DriverAdmin(admin.ModelAdmin):
    list_display = ("user", "vehicle_type", "vehicle_number", "is_verified",
                    "is_available", "rating", "total_rides", "total_earnings")
    list_filter = ("vehicle_type", "is_verified", "is_available")
    search_fields = ("user__name", "user__email", "vehicle_number", "licence_number")
    list_editable = ("is_verified",)
