"""FEMA NFHL flood zone lookup at lat/lon (free, no key)."""
from __future__ import annotations
from ..utils import http, cache

NFHL = "https://hazards.fema.gov/gis/nfhl/rest/services/public/NFHL/MapServer/28/query"


def flood_zone(lat: float, lon: float) -> str | None:
    if lat is None or lon is None:
        return None
    ck = f"{lat:.5f},{lon:.5f}"
    cached = cache.get("fema", ck, ttl_s=30 * 86400)
    if cached is not None:
        return cached or None
    params = {
        "geometry": f"{lon},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "FLD_ZONE",
        "returnGeometry": "false",
        "f": "json",
    }
    try:
        r = http.get(NFHL, params=params)
        feats = r.json().get("features", [])
        zone = feats[0]["attributes"]["FLD_ZONE"] if feats else ""
    except Exception:
        zone = ""
    cache.set("fema", ck, zone)
    return zone or None
