from rest_framework.permissions import BasePermission


class IsPassenger(BasePermission):
    message = "Only passengers can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "user"


class IsDriver(BasePermission):
    message = "Only drivers can do this."

    def has_permission(self, request, view):
        return (request.user.is_authenticated and request.user.role == "driver"
                and hasattr(request.user, "driver_profile"))


class IsAdminRole(BasePermission):
    message = "Only administrators can do this."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_admin_role
