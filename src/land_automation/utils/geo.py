from __future__ import annotations
from math import radians, sin, cos, asin, sqrt


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    R = 3958.7613
    lat1, lon1, lat2, lon2 = map(radians, (lat1, lon1, lat2, lon2))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * R * asin(sqrt(a))


def in_geofence(lat: float, lon: float, center_lat: float, center_lon: float, radius_miles: float) -> bool:
    if lat is None or lon is None:
        return False
    return haversine_miles(lat, lon, center_lat, center_lon) <= radius_miles
