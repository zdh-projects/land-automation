"""TCAD (Travis Central Appraisal District) parcel source.

Strategy: TCAD parcels are exposed via City of Austin / Travis County ArcGIS
Feature Services. We query the parcels layer with a spatial filter (geofence
bounding box), then post-filter on attributes.

Endpoint discovery happens at runtime via the ArcGIS catalog so we don't hard-
code a brittle layer index. The two known canonical hosts:

  * https://services9.arcgis.com/.../arcgis/rest/services/...  (TCAD)
  * https://maps.austintexas.gov/arcgis/rest/services/...      (City of Austin)

If both fail we fall back to TCAD's annual certified-roll bulk CSV (manual
drop into data/raw/).
"""
from __future__ import annotations
from typing import Iterable
from pathlib import Path
import csv, json, math
from ..utils import http, cache
from ..config import AUSTIN, DATA_DIR

TCAD_FEATURE_SERVICES = [
    # City of Austin's published TCAD parcels layer (renamed 2025).
    # Sparse — usually only PROP_ID + polygon — so we treat it as a fallback.
    "https://services.arcgis.com/0L95CJ0VTaxqcmED/arcgis/rest/services/EXTERNAL_tcad_parcel/FeatureServer/0",
]

# Default Austin ZIP set used for bulk fetch via Prodigy (the rich data source).
DEFAULT_AUSTIN_ZIPS = [
    "78701", "78702", "78703", "78704", "78705", "78721", "78722",
    "78723", "78724", "78741", "78745", "78746", "78751", "78752",
    "78753", "78754", "78756", "78757", "78758", "78759",
]

ROLL_DIR = DATA_DIR / "raw" / "tcad_roll"


def _bbox_from_geofence() -> tuple[float, float, float, float]:
    g = AUSTIN["geofence"]
    lat, lon, r = g["center_lat"], g["center_lon"], g["radius_miles"]
    # Approx degree deltas
    dlat = r / 69.0
    dlon = r / (69.0 * math.cos(math.radians(lat)))
    return (lon - dlon, lat - dlat, lon + dlon, lat + dlat)


def query_arcgis_parcels(limit: int = 5000) -> list[dict]:
    """Try each candidate ArcGIS service; return raw parcel features."""
    xmin, ymin, xmax, ymax = _bbox_from_geofence()
    params = {
        "where": "1=1",
        "outFields": "*",
        "geometry": f"{xmin},{ymin},{xmax},{ymax}",
        "geometryType": "esriGeometryEnvelope",
        "inSR": "4326",
        "outSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "f": "geojson",
        "resultRecordCount": min(limit, 2000),
    }
    last_err = None
    for base in TCAD_FEATURE_SERVICES:
        try:
            ck = f"{base}|{json.dumps(params, sort_keys=True)}"
            cached = cache.get("tcad", ck, ttl_s=7 * 86400)
            if cached:
                return cached
            r = http.get(f"{base}/query", params=params)
            data = r.json()
            feats = data.get("features", [])
            if feats:
                cache.set("tcad", ck, feats)
                return feats
        except Exception as e:
            last_err = e
            continue
    if last_err:
        print(f"[tcad] all ArcGIS endpoints failed: {last_err}")
    return []


def load_local_roll() -> list[dict]:
    """Fallback: read any CSVs the user dropped into data/raw/tcad_roll/."""
    if not ROLL_DIR.exists():
        return []
    rows: list[dict] = []
    for p in ROLL_DIR.glob("*.csv"):
        with p.open() as f:
            for row in csv.DictReader(f):
                rows.append(row)
    return rows


def normalize(feature: dict) -> dict:
    """ArcGIS feature → flat lead record. Field names vary per service; we map
    the common ones and pass through the rest."""
    props = feature.get("properties") or feature.get("attributes") or {}
    geom = feature.get("geometry") or {}
    centroid = None
    if geom.get("type") == "Polygon" and geom.get("coordinates"):
        # quick centroid of first ring
        ring = geom["coordinates"][0]
        if ring:
            xs = [p[0] for p in ring]
            ys = [p[1] for p in ring]
            centroid = (sum(ys) / len(ys), sum(xs) / len(xs))

    def pick(*keys, default=None):
        for k in keys:
            for variant in (k, k.upper(), k.lower()):
                if variant in props and props[variant] not in (None, ""):
                    return props[variant]
        return default

    return {
        "parcel_id":        pick("PROP_ID", "PROP_ID_TX", "PARCEL_ID", "PIN", "GEO_ID"),
        "situs_addr":       pick("SITUS", "SITUS_ADDR", "SITE_ADDR", "PROPERTY_ADDRESS"),
        "situs_city":       pick("SITUS_CITY", "CITY"),
        "situs_zip":        pick("SITUS_ZIP", "ZIP"),
        "owner_name":       pick("OWNER_NAME", "OWNER", "OWNERNAME"),
        "owner_addr":       pick("OWNER_ADDR", "MAILING_ADDR", "MAIL_ADDR1"),
        "owner_city":       pick("OWNER_CITY", "MAIL_CITY"),
        "owner_state":      pick("OWNER_STATE", "MAIL_STATE"),
        "owner_zip":        pick("OWNER_ZIP", "MAIL_ZIP"),
        "land_value":       pick("LAND_VALUE", "LAND_MKT_VAL", "LAND_VAL"),
        "improvement_value":pick("IMP_VALUE", "IMP_MKT_VAL", "IMPRVMNT_VAL"),
        "total_value":      pick("TOTAL_VALUE", "TOTAL_MKT_VAL", "MARKET_VAL"),
        "year_built":       pick("YEAR_BUILT", "YR_BUILT"),
        "lot_sqft":         pick("LAND_SQFT", "LOT_SQFT", "LAND_AREA_SQFT"),
        "lot_acres":        pick("LAND_ACRES", "ACRES"),
        "land_use_code":    pick("LAND_USE_CD", "STATE_CD", "PROP_TYPE_CD"),
        "zoning":           pick("ZONING", "ZONE"),
        "homestead":        pick("HS_EXEMPT", "HOMESTEAD"),
        "last_sale_date":   pick("DEED_DT", "LAST_SALE_DT", "SALE_DATE"),
        "last_sale_price":  pick("DEED_PRICE", "LAST_SALE_PR", "SALE_PRICE"),
        "condition":        pick("CONDITION", "COND_CD"),
        "lat":              centroid[0] if centroid else None,
        "lon":              centroid[1] if centroid else None,
        "_raw":             props,
    }


def fetch_by_zips(zips: list[str], per_zip: int = 200) -> list[dict]:
    """Pull parcels from Travis CAD's Prodigy API ZIP-by-ZIP. This is the
    primary parcel source — the historical ArcGIS bulk layer was retired and
    even the renamed replacement (EXTERNAL_tcad_parcel) only exposes
    PROP_ID + polygon, not owner/value/year-built. Prodigy returns the rich
    schema directly."""
    from . import tcad_search
    seen: set = set()
    out: list[dict] = []
    for z in zips:
        z = str(z).strip()
        if not z:
            continue
        try:
            hits = tcad_search.search(z, page_size=per_zip)
        except Exception:
            continue
        for h in hits:
            if str(h.get("zip") or "").strip() != z:
                continue
            pid = h.get("pid")
            if pid in seen:
                continue
            seen.add(pid)
            out.append(tcad_search.normalize(h))
    return out


def fetch() -> list[dict]:
    """Primary path: Prodigy-by-ZIP (rich schema).
    Fallback: local CSV roll. ArcGIS is no longer a viable bulk source."""
    parcels = fetch_by_zips(DEFAULT_AUSTIN_ZIPS)
    if parcels:
        return parcels
    rows = load_local_roll()
    return [{**r, "_raw": r} for r in rows] if rows else []
