# 🚗 UCAB — You Cab (Django)

A full-stack cab-booking platform built with **Python and Django**. UCAB connects
passengers, drivers and administrators in one system, with real-time ride
tracking over WebSockets, JWT authentication, OTP-verified pickups and
role-based dashboards.

Built during the **Full Stack Development with Python** online short-term
internship (Datavalley India Pvt. Ltd. in collaboration with APSCHE, 2026).

![UCAB landing page](screenshots/landing.png)

---

## ✨ Features

**Passenger**
- Register / log in with JWT authentication
- Book rides with live address autocomplete (OpenStreetMap Nominatim) or by tapping the map
- Upfront fare estimates for Bike, Auto, Sedan and SUV
- Live ride tracking – driver location streamed over WebSockets
- 4-digit OTP shown after a driver accepts, required to start the ride
- Booking history with status filters, payment (cash / card / wallet) and ratings
- Profile editing, password change and wallet top-up

**Driver**
- Register with vehicle details (type, model, number, colour, licence)
- Admin verification before going online
- Online / offline availability toggle
- Live ride requests for their vehicle type — no page refresh
- Accept or reject requests, verify the passenger's OTP, complete rides
- Daily and total earnings, ride history and rating

**Admin**
- Overview: users, drivers, active rides, completed rides, revenue, pending verifications
- Verify or revoke drivers
- Browse users (search), drivers and rides (status filter)
- Full Django admin site at `/django-admin/`

---

## 🛠 Tech stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Backend | Django 5.2, Django REST Framework |
| Auth | Django auth (PBKDF2 password hashing) + SimpleJWT |
| Real-time | Django Channels (WebSockets), Daphne ASGI server, Redis channel layer (optional) |
| Database | SQLite for development, PostgreSQL for production (via `DATABASE_URL`) |
| Frontend | Django templates, Bootstrap 5, vanilla JavaScript (Fetch + WebSocket APIs) |
| Maps | Leaflet, OpenStreetMap tiles, Nominatim geocoding (no API key) |
| Static files | WhiteNoise |

---

## 🏗 Architecture

UCAB follows Django's **MVT (Model–View–Template)** pattern. Each feature is a
separate Django app; the browser talks to a REST API and to WebSockets.

```
ucab/                     # Project configuration
├── settings.py           # Apps, database, Channels, JWT settings
├── urls.py               # API + page routing
├── asgi.py               # HTTP + WebSocket entry point
└── ws_auth.py            # JWT authentication for WebSockets
accounts/                 # Custom User model, register/login/profile APIs
drivers/                  # Driver model, availability, location, stats
rides/                    # Ride model, fare logic, booking APIs
├── fare.py               # Haversine distance + fare calculation
├── consumers.py          # WebSocket consumers (Channels)
├── routing.py            # WebSocket URL routing
└── events.py             # Real-time event broadcasting
dashboard/                # Admin statistics and driver verification APIs
templates/                # HTML templates (View layer)
static/                   # CSS and JavaScript (api.js + one file per page)
project_notes/            # Architecture, ER diagram, user flow, setup notes
```

**Data flow:** Browser → Django URLs → DRF views & serializers → Django ORM →
database → JSON → browser, with Django Channels pushing live ride events in
parallel.

---

## 🚀 Getting started

Prerequisites: **Python 3.11+** (Redis and PostgreSQL are optional).

```bash
git clone https://github.com/purushothampakala777-commits/UCab-Django.git
cd UCab-Django

python -m venv venv
venv\Scripts\activate            # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt

copy .env.example .env           # Linux/macOS: cp .env.example .env
python manage.py migrate
python manage.py seed_data       # optional demo passenger, driver and rides

set ADMIN_PASSWORD=choose-a-password      # Linux/macOS: export ADMIN_PASSWORD=...
python manage.py create_admin

python manage.py runserver       # runs Daphne (HTTP + WebSockets)
```

Open <http://127.0.0.1:8000>.

### Demo accounts (after `seed_data`)

| Role | Email | Password |
|---|---|---|
| Passenger | user@ucab.com | user123 |
| Driver | driver@ucab.com | driver123 |
| Admin | admin@ucab.com (or `ADMIN_EMAIL`) | the `ADMIN_PASSWORD` you set |

To try a full ride, log in as the passenger and as the driver in two different
browsers (or one normal + one private window): the driver goes online, the
passenger books a sedan, the driver accepts, the passenger reads out the OTP,
the driver starts and completes the ride, and the passenger pays and rates it.

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | dev key | Django secret key – **set in production** |
| `DEBUG` | `False` | Debug mode |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names |
| `CSRF_TRUSTED_ORIGINS` | – | e.g. `https://your-app.onrender.com` |
| `DATABASE_URL` | SQLite | e.g. `postgres://user:pass@host:5432/ucab` |
| `REDIS_URL` | – | Redis channel layer (needed with more than one server process) |
| `JWT_ACCESS_LIFETIME_MINUTES` | `1440` | Access-token lifetime |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | `admin@ucab.com` / – | Used by `create_admin` |

### Running tests

```bash
python manage.py test
```

29 tests cover registration and login, the full ride lifecycle (book → accept →
OTP start → complete → pay → rate), wallet payments, permissions, admin APIs,
page rendering, and the WebSocket events.

---

## 👥 User roles

| Role | Access |
|---|---|
| `user` | Book rides, track rides, view history, manage profile and wallet |
| `driver` | Receive ride requests, manage rides, view earnings |
| `admin` | Full platform oversight, driver verification |

Admins cannot sign up through the app; create one with `python manage.py create_admin`.

---

## 💰 Fare calculation

`fare = base + per_km × distance + per_min × duration`

Distance is the straight-line (Haversine) distance between pickup and drop;
duration is estimated at 2 minutes per km. Fares are always calculated on the
server.

| Vehicle | Base | Per km | Per min | Seats |
|---|---|---|---|---|
| Bike | ₹20 | ₹5 | ₹0.5 | 1 |
| Auto | ₹30 | ₹8 | ₹1 | 3 |
| Sedan | ₹50 | ₹12 | ₹1.5 | 4 |
| SUV | ₹80 | ₹18 | ₹2 | 6 |

---

## 📡 API overview

All endpoints are under `/api/` and use `Authorization: Bearer <access token>`
unless noted.

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register/` | Register passenger or driver (public) |
| POST | `/api/auth/login/` | Log in and receive JWT access/refresh tokens (public) |
| POST | `/api/auth/token/refresh/` | Refresh the access token (public) |
| GET | `/api/auth/me/` | Current user (and driver profile) |
| PUT | `/api/auth/profile/` | Update name / phone |
| PUT | `/api/auth/change-password/` | Change password |
| POST | `/api/auth/wallet/topup/` | Add money to the wallet (passenger) |
| POST | `/api/rides/estimate/` | Fare estimates for every vehicle type |
| POST | `/api/rides/book/` | Book a new ride (passenger) |
| GET | `/api/rides/history/` | Ride history (`?status=completed,cancelled&page=1`) |
| GET | `/api/rides/summary/` | Passenger stats and active ride |
| GET | `/api/rides/available/` | Open requests for a driver's vehicle type |
| GET | `/api/rides/<id>/` | Single ride |
| PUT | `/api/rides/<id>/accept/` | Driver accepts ride |
| PUT | `/api/rides/<id>/start/` | Verify OTP and start ride |
| PUT | `/api/rides/<id>/complete/` | Complete ride |
| PUT | `/api/rides/<id>/cancel/` | Cancel ride (before it starts) |
| PUT | `/api/rides/<id>/rate/` | Rate a completed ride |
| PUT | `/api/rides/<id>/pay/` | Pay for a completed ride |
| GET | `/api/drivers/nearby/` | Nearby available drivers (`?lat=&lng=&radius=`) |
| GET | `/api/drivers/stats/` | Driver earnings and stats |
| PUT | `/api/drivers/availability/` | Toggle driver availability |
| PUT | `/api/drivers/location/` | Update driver location |
| GET | `/api/admin/stats/` | Platform statistics |
| GET | `/api/admin/users/` | All users (`?q=` search, `?role=`) |
| GET | `/api/admin/drivers/` | All drivers (`?verified=true/false`) |
| PUT | `/api/admin/drivers/<id>/verify/` | Verify or revoke a driver (`{"action": "verify" \| "reject"}`) |
| GET | `/api/admin/rides/` | All rides (`?status=`) |
| GET | `/api/health/` | Health check (public) |

## 🔌 Real-time events (Django Channels)

WebSockets authenticate with the access token: `ws://host/ws/rides/12/?token=<access>`.

| Event | Socket | Direction | Description |
|---|---|---|---|
| `new_ride_request` | `/ws/drivers/` | Server → Driver | New ride booked for the driver's vehicle type |
| `request_removed` | `/ws/drivers/` | Server → Driver | Ride accepted by another driver or cancelled |
| `ride_status_changed` | `/ws/rides/<id>/` | Server → Passenger & Driver | Status update (accepted, in progress, completed, cancelled) |
| `ride_updated` | `/ws/rides/<id>/` | Server → Passenger & Driver | Full ride object update |
| `driver_location` | `/ws/rides/<id>/` | Server → Passenger | Driver location coordinates |
| `update_location` | `/ws/rides/<id>/` | Driver → Server | Driver sends `{"type": "update_location", "lat": .., "lng": ..}` |

Only the ride's passenger, its assigned driver and admins can join a ride socket;
only verified drivers can join the drivers socket.

---

## ☁️ Deployment (Render example)

1. Create a **Web Service** from this repository.
2. Build command: `./build.sh`
3. Start command: `daphne -b 0.0.0.0 -p $PORT ucab.asgi:application`
4. Environment: `SECRET_KEY`, `ALLOWED_HOSTS=<your-app>.onrender.com`,
   `CSRF_TRUSTED_ORIGINS=https://<your-app>.onrender.com`, `DATABASE_URL`
   (Render PostgreSQL), optionally `REDIS_URL` and `ADMIN_PASSWORD`.

---

## 📸 Screenshots

| Login | Passenger dashboard |
|---|---|
| ![Login](screenshots/login.png) | ![Passenger dashboard](screenshots/passenger-dashboard.png) |
| **Book a ride (fare estimates)** | **Live ride request on the driver dashboard** |
| ![Book a ride](screenshots/book-ride.png) | ![Driver dashboard](screenshots/driver-dashboard.png) |
| **Tracking with OTP** | **Completed, paid and rated** |
| ![Ride tracking](screenshots/ride-tracking.png) | ![Ride completed](screenshots/ride-completed.png) |
| **Driver earnings** | **Admin dashboard** |
| ![Driver earnings](screenshots/driver-earnings.png) | ![Admin dashboard](screenshots/admin-dashboard.png) |

---

## 👤 Author

**Pakala Purushotham** – B.Tech CSE, Annamacharya Institute of Technology and
Sciences, Tirupati.

## 📄 License

This project is for educational purposes.
