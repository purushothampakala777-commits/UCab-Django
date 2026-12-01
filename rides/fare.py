"""Distance and fare calculation for UCAB rides.

Fare = base fare + (per-km rate x distance) + (per-minute rate x duration)
Distance is the straight-line (Haversine) distance between pickup and drop.
"""
import math
from decimal import ROUND_HALF_UP, Decimal

# vehicle type: (base fare, per km, per minute) in INR
RATES = {
    "bike": (Decimal("20"), Decimal("5"), Decimal("0.5")),
    "auto": (Decimal("30"), Decimal("8"), Decimal("1")),
    "sedan": (Decimal("50"), Decimal("12"), Decimal("1.5")),
    "suv": (Decimal("80"), Decimal("18"), Decimal("2")),
}

VEHICLES = {
    "bike": {"label": "Bike", "seats": 1, "tagline": "Fastest", "icon": "🏍️"},
    "auto": {"label": "Auto", "seats": 3, "tagline": "Economical", "icon": "🛺"},
    "sedan": {"label": "Sedan", "seats": 4, "tagline": "Comfortable", "icon": "🚗"},
    "suv": {"label": "SUV", "seats": 6, "tagline": "Premium", "icon": "🚙"},
}

EARTH_RADIUS_KM = 6371.0
CENT = Decimal("0.01")


def haversine_km(lat1, lng1, lat2, lng2):
    """Great-circle distance between two points in kilometres (2 dp)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_lat = p2 - p1
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lng / 2) ** 2
    return round(EARTH_RADIUS_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def estimate_duration_min(distance_km):
    """Rough city-traffic estimate: 2 minutes per kilometre."""
    return max(1, round(distance_km * 2))


def calculate_fare(vehicle_type, distance_km, duration_min):
    base, per_km, per_min = RATES[vehicle_type]
    distance_fare = (per_km * Decimal(str(distance_km))).quantize(CENT, ROUND_HALF_UP)
    time_fare = (per_min * Decimal(duration_min)).quantize(CENT, ROUND_HALF_UP)
    total = (base + distance_fare + time_fare).quantize(CENT, ROUND_HALF_UP)
    return {"base_fare": base.quantize(CENT), "distance_fare": distance_fare,
            "time_fare": time_fare, "total": total}


def estimate_all(pickup_lat, pickup_lng, drop_lat, drop_lng):
    distance = haversine_km(pickup_lat, pickup_lng, drop_lat, drop_lng)
    duration = estimate_duration_min(distance)
    options = []
    for vtype, info in VEHICLES.items():
        fare = calculate_fare(vtype, distance, duration)
        options.append({"vehicle_type": vtype, **info, "fare": fare["total"]})
    return {"distance_km": distance, "duration_min": duration, "options": options}
