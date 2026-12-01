# 1. Technical Architecture

```mermaid
flowchart LR
    B[Browser<br/>Django templates + Bootstrap + JS] -- REST / JSON + JWT --> U[Django URLs]
    U --> V[DRF views & serializers]
    V --> O[Django ORM]
    O --> DB[(SQLite / PostgreSQL)]
    B <-- WebSocket ?token=JWT --> C[Django Channels consumers]
    V -- group_send --> L[(Channel layer<br/>in-memory / Redis)]
    L --> C
    B -- geocoding --> N[OpenStreetMap Nominatim]
    B -- map tiles --> T[OpenStreetMap tiles via Leaflet]
```

| Concern | Implementation |
|---|---|
| HTTP + WebSocket server | Daphne (ASGI) – `ucab/asgi.py` |
| REST API | Django REST Framework (`accounts`, `drivers`, `rides`, `dashboard` apps) |
| Authentication | SimpleJWT access/refresh tokens; WebSockets use `ucab/ws_auth.py` |
| Real-time | Channels groups `drivers_<vehicle_type>` and `ride_<id>` |
| Events after DB writes | `rides/events.py` sends with `transaction.on_commit` |
| Static files | WhiteNoise |

## Apps

- **accounts** – custom `User` model (email login, `role`, `phone`, `wallet_balance`), register/login/profile/password/wallet APIs, role permissions, `create_admin` command.
- **drivers** – `Driver` model (vehicle, verification, availability, location, rating, earnings), availability/location/stats/nearby APIs.
- **rides** – `Ride` model, fare logic (`fare.py`), booking and lifecycle APIs, WebSocket consumers, `seed_data` command.
- **dashboard** – admin statistics, users/drivers/rides listings and driver verification.
