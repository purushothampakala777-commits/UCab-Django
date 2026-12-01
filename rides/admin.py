from django.contrib import admin

from .models import Ride


@admin.register(Ride)
class RideAdmin(admin.ModelAdmin):
    list_display = ("id", "passenger", "driver", "vehicle_type", "status",
                    "fare", "payment_method", "payment_status", "created_at")
    list_filter = ("status", "vehicle_type", "payment_method", "payment_status")
    search_fields = ("passenger__email", "driver__user__email",
                     "pickup_address", "drop_address")
    readonly_fields = ("otp", "created_at")
