"""Distance and restaurant availability calculations for the six supported cities."""
from __future__ import annotations

import math
from datetime import datetime, time
from zoneinfo import ZoneInfo
from typing import Any

IST = ZoneInfo("Asia/Kolkata")
CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
}
AVERAGE_DELIVERY_SPEED_KMPH = 20.0


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius_km * math.asin(min(1.0, math.sqrt(a)))


def delivery_estimate(restaurant: dict[str, Any], profile: dict[str, Any], prep_minutes: int) -> dict[str, Any]:
    city = str(profile.get("city") or restaurant.get("city") or "").title()
    if profile.get("latitude") is not None and profile.get("longitude") is not None:
        user_lat, user_lng = float(profile["latitude"]), float(profile["longitude"])
        source = "profile_coordinates"
    else:
        user_lat, user_lng = CITY_CENTERS.get(city, (float(restaurant["lat"]), float(restaurant["lng"])))
        source = "city_center_estimate"

    distance = haversine_km(user_lat, user_lng, float(restaurant["lat"]), float(restaurant["lng"]))
    travel_minutes = max(5, math.ceil((distance / AVERAGE_DELIVERY_SPEED_KMPH) * 60))
    prep = int(prep_minutes)
    return {
        "distance_km": round(distance, 2),
        "prep_minutes": prep,
        "travel_minutes": travel_minutes,
        "eta_minutes": prep + travel_minutes,
        "distance_source": source,
    }


def restaurant_is_open(restaurant: dict[str, Any], now: datetime | None = None) -> bool:
    """Honor both dataset is_open flag and open_hours, including overnight hours."""
    if restaurant.get("is_open") is False:
        return False
    hours = restaurant.get("open_hours")
    if not hours or "-" not in str(hours):
        return bool(restaurant.get("is_open", True))
    try:
        start_raw, end_raw = str(hours).split("-", 1)
        start = time.fromisoformat(start_raw.strip())
        end = time.fromisoformat(end_raw.strip())
    except ValueError:
        return bool(restaurant.get("is_open", True))

    current = (now or datetime.now(IST)).astimezone(IST).time().replace(tzinfo=None)
    if start <= end:
        within_hours = start <= current < end
    else:  # e.g. 18:00-02:00
        within_hours = current >= start or current < end
    return bool(restaurant.get("is_open", True)) and within_hours
