"""Push real-time events to WebSocket groups (sent after the DB commit)."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from rest_framework.utils.encoders import JSONEncoder
import json


def drivers_group(vehicle_type):
    return f"drivers_{vehicle_type}"


def ride_group(ride_id):
    return f"ride_{ride_id}"


def _jsonable(data):
    # Decimals / datetimes -> plain JSON values
    return json.loads(json.dumps(data, cls=JSONEncoder))


def send(group, event, data):
    payload = {"type": "ride.event", "event": event, "data": _jsonable(data)}

    def _send():
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(group, payload)

    transaction.on_commit(_send)


def new_ride_request(ride):
    from .serializers import RideRequestSerializer
    send(drivers_group(ride.vehicle_type), "new_ride_request",
         RideRequestSerializer(ride).data)


def request_removed(ride):
    send(drivers_group(ride.vehicle_type), "request_removed", {"ride_id": ride.id})


def ride_changed(ride):
    """Notify everyone watching a ride: a status event plus the full ride."""
    from .serializers import RideSerializer
    send(ride_group(ride.id), "ride_status_changed",
         {"ride_id": ride.id, "status": ride.status})
    send(ride_group(ride.id), "ride_updated", RideSerializer(ride).data)
