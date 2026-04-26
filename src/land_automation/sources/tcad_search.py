"""TCAD property search via the Prodigy CAD public JSON API.

Reverse-engineered from https://travis.prodigycad.com/property-search.

Endpoints:
  POST /trueprodigy/cadpublic/auth/token        body: {"office":"Travis"}
  GET  /public/config/defaultyear
  POST /public/property/searchfulltext?page=1&pageSize=20
       body: {"pYear":{"operator":"=","value":"<year>"},
              "fullTextSearch":{"operator":"match","value":"<query>"}}

The fulltext "match" operator does NOT match leading numeric tokens reliably,
so we search by street name only, then post-filter by streetNum locally.
"""
from __future__ import annotations
import time
from typing import Any
from ..utils import http, cache

BASE = "https://prod-container.trueprodigyapi.com"
PORTAL_HEADERS = {
    "Origin":  "https://travis.prodigycad.com",
    "Referer": "https://travis.prodigycad.com/",
    "Content-Type": "application/json",
}

_token_cache: dict = {"token": None, "exp": 0}


def _token() -> str:
    now = time.time()
    if _token_cache["token"] and _token_cache["exp"] - 30 > now:
        return _token_cache["token"]
    r = http.post(f"{BASE}/trueprodigy/cadpublic/auth/token",
                  json={"office": "Travis"}, headers=PORTAL_HEADERS, timeout=20)
    tok = r.json()["user"]["token"]
    _token_cache["token"] = tok
    _token_cache["exp"] = now + 270
    return tok


def _default_year() -> str:
    cached = cache.get("tcad_meta", "year", ttl_s=86400)
    if cached:
        return str(cached)
    r = http.get(f"{BASE}/public/config/defaultyear",
                 headers={"Authorization": _token(), **PORTAL_HEADERS}, timeout=15)
    yr = str(r.json().get("results", {}).get("year") or 2025)
    cache.set("tcad_meta", "year", yr)
    return yr


def search(query: str, page_size: int = 50) -> list[dict]:
    if not query:
        return []
    ck = f"{_default_year()}|{query}|{page_size}"
    cached = cache.get("tcad_search_v2", ck, ttl_s=14 * 86400)
    if cached is not None:
        return cached
    headers = {"Authorization": _token(), **PORTAL_HEADERS}
    body = {
        "pYear": {"operator": "=", "value": _default_year()},
        "fullTextSearch": {"operator": "match", "value": query},
    }
    r = http.post(f"{BASE}/public/property/searchfulltext?page=1&pageSize={page_size}",
                  json=body, headers=headers, timeout=30)
    results = r.json().get("results", []) if r.status_code == 200 else []
    cache.set("tcad_search_v2", ck, results)
    return results


def split_address(full_addr: str) -> tuple[str, str]:
    parts = full_addr.strip().split(maxsplit=1)
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], parts[1]


def _street_root(street: str) -> str:
    """Strip directional + suffix tokens to maximize fulltext recall.
    'Travis Heights Blvd' -> 'TRAVIS HEIGHTS' """
    if not street:
        return ""
    t = street.upper().split()
    drop_tokens = {"BLVD", "ST", "AVE", "AV", "RD", "DR", "LN", "CT", "PL", "CIR",
                   "PKWY", "HWY", "WAY", "TRL", "TRAIL", "PATH", "TER", "TERRACE",
                   "N", "S", "E", "W", "NE", "NW", "SE", "SW"}
    while t and t[-1] in drop_tokens:
        t.pop()
    return " ".join(t).strip()


def lookup_by_address(street_number: str, street_name: str) -> dict | None:
    """Strict address lookup: must match streetNum exactly AND street_name as
    a substring of the API's streetName field. Returns None if no match."""
    root = _street_root(street_name)
    if not root:
        return None
    candidates = search(root, page_size=100)
    sn = str(street_number).strip()
    exact = []
    for c in candidates:
        api_num = str(c.get("streetNum") or "").strip()
        api_street = (c.get("streetName") or "").upper().strip()
        if api_num != sn:
            continue
        # require token overlap on the street name
        toks = set(root.split())
        if toks and not toks.issubset(set(api_street.split())) and root not in api_street:
            continue
        exact.append(c)
    if not exact:
        return None
    return normalize(exact[0])


def fetch_detail(pid: int, account_id: int) -> dict:
    """Pull the rich per-property records (improvement, land, deeds, general)."""
    ck = f"{pid}|{account_id}"
    cached = cache.get("tcad_detail_v1", ck, ttl_s=14 * 86400)
    if cached is not None:
        return cached
    H = {"Authorization": _token(), **PORTAL_HEADERS}
    out: dict = {}
    try:
        r = http.get(f"{BASE}/public/propertyaccount/{account_id}/improvement", headers=H, timeout=20)
        out["improvement"] = r.json().get("results", []) if r.status_code == 200 else []
    except Exception:
        out["improvement"] = []
    try:
        r = http.get(f"{BASE}/public/propertyaccount/{account_id}/land", headers=H, timeout=20)
        out["land"] = r.json().get("results", []) if r.status_code == 200 else []
    except Exception:
        out["land"] = []
    try:
        r = http.get(f"{BASE}/public/propertyaccount/{account_id}/general", headers=H, timeout=20)
        out["general"] = r.json().get("results", []) if r.status_code == 200 else []
    except Exception:
        out["general"] = []
    try:
        r = http.get(f"{BASE}/public/property/{pid}/deeds", headers=H, timeout=20)
        out["deeds"] = r.json().get("results", []) if r.status_code == 200 else []
    except Exception:
        out["deeds"] = []
    cache.set("tcad_detail_v1", ck, out)
    return out


def merge_detail(lead: dict, detail: dict) -> dict:
    """Project the rich detail records into the flat lead schema."""
    imps = detail.get("improvement", [])
    yr_built = None
    classes: list[str] = []
    for imp in imps:
        for d in imp.get("details", []) or []:
            for k in ("actualYearBuilt", "effYearBuilt"):
                v = d.get(k)
                if v:
                    try:
                        y = int(str(v)[:4])
                        if 1800 < y < 2100:
                            yr_built = min(yr_built, y) if yr_built else y
                    except Exception:
                        pass
            if d.get("class"):
                classes.append(str(d["class"]))
    if yr_built:
        lead["year_built"] = yr_built

    # TCAD condition class codes: R1=Low, R2=Below avg, R3=Average, R4=Good,
    # R5=Very good, R6=Excellent. We map to a coarse condition string.
    if classes:
        canon = sorted(classes)[0]
        cmap = {"R1": "POOR", "R2": "FAIR", "R3": "AVERAGE",
                "R4": "GOOD", "R5": "VERY GOOD", "R6": "EXCELLENT"}
        lead["condition"] = cmap.get(canon, canon)

    if detail.get("land"):
        l0 = detail["land"][0]
        try:
            sqft = float(l0.get("sizeSqft") or 0)
            if sqft:
                lead["lot_sqft"] = sqft
                lead["lot_acres"] = sqft / 43560
        except Exception:
            pass

    deeds = detail.get("deeds", [])
    if deeds:
        # The most-recent transfer to current owner = first deed where buyer
        # matches owner_name (or simply the first deed in the list).
        owner = (lead.get("owner_name") or "").upper()
        chosen = None
        for d in deeds:
            buyer = (d.get("buyer") or "").upper()
            if owner and owner.split()[0] in buyer:
                chosen = d
                break
        chosen = chosen or deeds[0]
        lead["last_sale_date"] = chosen.get("deedDt")

    if detail.get("general"):
        g0 = detail["general"][0]
        # Homestead exemption marker
        ex = (g0.get("exemptionList") or "").upper()
        lead["homestead"] = "HS" in ex or "HOMESTEAD" in ex

    return lead


def lookup_full(street_number: str, street_name: str) -> dict | None:
    """Search + detail in one call. Returns enriched lead or None."""
    base = lookup_by_address(street_number, street_name)
    if not base:
        return None
    api = base.get("_api") or {}
    pid = api.get("pid")
    acct = api.get("pAccountID")
    if pid and acct:
        try:
            detail = fetch_detail(int(pid), int(acct))
            base = merge_detail(base, detail)
        except Exception:
            pass
    return base


def normalize(api_row: dict) -> dict:
    """API row → flat lead schema used by scorer/storage."""
    def f(v):
        try:
            return float(v) if v not in (None, "") else None
        except Exception:
            return None
    lat = f(api_row.get("latitude"))
    lon = f(api_row.get("longitude"))
    return {
        "parcel_id":        api_row.get("pid"),
        "geo_id":           api_row.get("geoID"),
        "situs_addr":       api_row.get("fullSitus") or api_row.get("streetPrimary"),
        "situs_city":       api_row.get("city"),
        "situs_zip":        api_row.get("zip"),
        "owner_name":       api_row.get("displayName") or api_row.get("name"),
        "owner_addr":       (api_row.get("addrDeliveryLine") or "").strip(),
        "owner_city":       api_row.get("addrCity"),
        "owner_state":      api_row.get("addrState"),
        "owner_zip":        api_row.get("addrZip"),
        "land_value":       f(api_row.get("landValue")),
        "improvement_value":f(api_row.get("improvementValue")),
        "total_value":      f(api_row.get("marketValue")),
        "appraised_value":  f(api_row.get("appraisedValue")),
        "year_built":       None,                  # not in search result; needs detail call
        "lot_acres":        f(api_row.get("legalAcreage")),
        "lot_sqft":         (f(api_row.get("legalAcreage")) or 0) * 43560 or None,
        "land_use_code":    api_row.get("propType"),  # 'R' = Residential category
        "zoning":           api_row.get("zoning"),
        "condition":        None,
        "last_sale_date":   None,
        "last_sale_price":  None,
        "lat":              lat,
        "lon":              lon,
        "_api":             api_row,
    }
