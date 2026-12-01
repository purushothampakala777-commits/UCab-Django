"""WebSocket consumers (Django Channels).

/ws/drivers/      – verified drivers receive new_ride_request / request_removed
                    for their vehicle type.
/ws/rides/<id>/   – the ride's passenger and driver receive ride_status_changed,
                    ride_updated and driver_location; the driver sends
                    {"type": "update_location", "lat": .., "lng": ..}.
"""
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from drivers.models import Driver

from .events import drivers_group, ride_group
from .models import Ride

UNAUTHORISED = 4401
FORBIDDEN = 4403


class EventForwardMixin:
    async def ride_event(self, event):
        await self.send_json({"type": event["event"], "data": event["data"]})


class DriverConsumer(EventForwardMixin, AsyncJsonWebsocketConsumer):
    group_name = None

    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close(code=UNAUTHORISED)
            return
        driver = await self.get_driver(user)
        if driver is None or not driver.is_verified:
            await self.close(code=FORBIDDEN)
            return
        self.group_name = drivers_group(driver.vehicle_type)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    @database_sync_to_async
    def get_driver(self, user):
        return Driver.objects.filter(user=user).first()


class RideConsumer(EventForwardMixin, AsyncJsonWebsocketConsumer):
    group_name = None
    is_driver = False

    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close(code=UNAUTHORISED)
            return
        self.ride_id = int(self.scope["url_route"]["kwargs"]["ride_id"])
        role = await self.role_in_ride(user, self.ride_id)
        if role is None:
            await self.close(code=FORBIDDEN)
            return
        self.is_driver = role == "driver"
        self.group_name = ride_group(self.ride_id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        if self.group_name:
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") != "update_location" or not self.is_driver:
            return
        try:
            lat, lng = float(content["lat"]), float(content["lng"])
        except (KeyError, TypeError, ValueError):
            return
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return
        await self.save_location(lat, lng)
        await self.channel_layer.group_send(self.group_name, {
            "type": "ride.event", "event": "driver_location",
            "data": {"ride_id": self.ride_id, "lat": lat, "lng": lng},
        })

    @database_sync_to_async
    def role_in_ride(self, user, ride_id):
        ride = Ride.objects.filter(pk=ride_id).select_related("driver").first()
        if ride is None:
            return None
        if ride.passenger_id == user.pk:
            return "passenger"
        if ride.driver is not None and ride.driver.user_id == user.pk:
            return "driver"
        if user.is_admin_role:
            return "admin"
        return None

    @database_sync_to_async
    def save_location(self, lat, lng):
        Driver.objects.filter(user=self.scope["user"]).update(current_lat=lat, current_lng=lng)
