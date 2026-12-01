from django.urls import path

from . import consumers

websocket_urlpatterns = [
    path("ws/drivers/", consumers.DriverConsumer.as_asgi()),
    path("ws/rides/<int:ride_id>/", consumers.RideConsumer.as_asgi()),
]
