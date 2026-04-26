"""Austin Open Data (Socrata) — code violations, permits, zoning, historic, 311.

We use Socrata's catalog API to *discover* the dataset id at runtime by name,
so we don't hard-code ids that change between cycles. Cached for 7 days.
"""
from __future__ import annotations
from typing import Iterable
from ..utils import http, cache
from ..config import env

CATALOG = "https://api.us.socrata.com/api/catalog/v1"
HOST = "data.austintexas.gov"

DATASETS = {
    # query_name : search keywords (stable enough to find without an id)
    "code_cases":          "Code Cases",
    "permits":             "Issued Construction Permits",
    "service_requests":    "311 Unified Data",
    "zoning":              "Zoning",
    "historic_landmarks":  "Historic Landmarks",
    "demolitions":         "Demolition Permits",
}


def _headers() -> dict:
    h = {"Accept": "application/json"}
    tok = env("SOCRATA_APP_TOKEN")
    if tok:
        h["X-App-Token"] = tok
    return h


def discover_id(name: str) -> str | None:
    cached = cache.get("socrata_ids", name, ttl_s=30 * 86400)
    if cached:
        return cached
    q = DATASETS[name]
    r = http.get(CATALOG, params={"domains": HOST, "q": q, "limit": 5}, headers=_headers())
    for hit in r.json().get("results", []):
        res = hit.get("resource", {})
        if res.get("type") == "dataset":
            ds_id = res.get("id")
            cache.set("socrata_ids", name, ds_id)
            return ds_id
    return None


def query(name: str, where: str | None = None, select: str | None = None,
          limit: int = 50000) -> list[dict]:
    ds_id = discover_id(name)
    if not ds_id:
        return []
    url = f"https://{HOST}/resource/{ds_id}.json"
    params = {"$limit": limit}
    if where:
        params["$where"] = where
    if select:
        params["$select"] = select
    ck = f"{ds_id}|{where or ''}|{select or ''}|{limit}"
    cached = cache.get(f"socrata_{name}", ck, ttl_s=86400)
    if cached:
        return cached
    r = http.get(url, params=params, headers=_headers())
    data = r.json()
    cache.set(f"socrata_{name}", ck, data)
    return data


# Convenience helpers ---------------------------------------------------------

def code_violations_by_address(addr: str) -> list[dict]:
    addr = addr.upper().replace("'", "''")
    return query(
        "code_cases",
        where=f"upper(address) like '%{addr}%' OR upper(property_address) like '%{addr}%'",
        limit=200,
    )


def permits_by_address(addr: str) -> list[dict]:
    addr = addr.upper().replace("'", "''")
    return query(
        "permits",
        where=f"upper(original_address1) like '%{addr}%'",
        limit=200,
    )


def is_historic_landmark(addr: str) -> bool:
    addr = addr.upper().replace("'", "''")
    rows = query(
        "historic_landmarks",
        where=f"upper(address) like '%{addr}%' OR upper(property_address) like '%{addr}%'",
        limit=5,
    )
    return bool(rows)


def zoning_for(addr: str) -> str | None:
    addr = addr.upper().replace("'", "''")
    rows = query(
        "zoning",
        where=f"upper(address) like '%{addr}%'",
        limit=1,
    )
    if not rows:
        return None
    z = rows[0]
    return z.get("zoning_zty") or z.get("zoning") or z.get("zoning_zoning_type")
