"""Self-test of every external dependency the app touches.

Each check returns:
    {"name": str, "ok": bool, "ms": int, "detail": str}

The Welcome tab calls `run_checks()` on app load and renders the result.
A check fails CLOSED (ok=False) on any exception so the user sees ✗.

Add a new check by writing a `_check_x()` function and registering it in
the `CHECKS` list at the bottom.
"""
from __future__ import annotations
import time
from typing import Callable


def _timed(fn: Callable[[], tuple[bool, str]]) -> dict:
    """Run one check, capture time + any exception."""
    t = time.time()
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, f"{type(e).__name__}: {e}"
    return {"ok": bool(ok), "ms": int((time.time() - t) * 1000), "detail": detail}


# ─── Individual checks ──────────────────────────────────────────────────────

def _check_prodigy_auth() -> tuple[bool, str]:
    """Prodigy auth/token endpoint — proves Travis CAD's API server is up."""
    from ..sources import tcad_search
    tok = tcad_search._token()
    return bool(tok and len(tok) > 20), f"token len={len(tok or '')}"


def _check_prodigy_search() -> tuple[bool, str]:
    """A real ZIP search must return rows with the expected schema. This
    catches API contract drift (renamed fields, removed endpoints)."""
    from ..sources import tcad_search
    rows = tcad_search.search("78704", page_size=3)
    if not rows:
        return False, "0 results for 78704"
    needed = {"pid", "fullSitus", "zip", "displayName", "landValue"}
    missing = needed - set(rows[0].keys())
    if missing:
        return False, f"missing fields: {sorted(missing)}"
    return True, f"{len(rows)} rows, schema OK"


def _check_address_lookup() -> tuple[bool, str]:
    """Find tab's lookup flow. Self-consistent: pull an address from the
    same ZIP search the previous check just ran, then hit lookup_full().
    This avoids hardcoding a street that may not match the strict matcher."""
    from ..sources import tcad_search
    rows = tcad_search.search("78704", page_size=10)
    if not rows:
        return False, "no rows from canary ZIP search"
    for row in rows:
        num = str(row.get("streetNum") or "").strip()
        street = (row.get("streetName") or "").strip()
        if not num or not street:
            continue
        full = tcad_search.lookup_full(num, street)
        if full:
            return True, f"matched {num} {street}"
    return False, "lookup_full returned None for every search row"


def _check_socrata() -> tuple[bool, str]:
    """Austin Open Data — used for code violations + permits. We probe the
    catalog endpoint (stable across dataset renames) rather than a specific
    resource ID, which may rotate."""
    from ..utils import http
    r = http.get(
        "https://data.austintexas.gov/api/catalog/v1",
        params={"limit": 1},
        timeout=10,
    )
    return r.status_code == 200, f"HTTP {r.status_code}"


def _check_arcgis_fallback() -> tuple[bool, str]:
    """Renamed TCAD parcels layer. Sparse data but should exist if reachable."""
    from ..utils import http
    r = http.get(
        "https://services.arcgis.com/0L95CJ0VTaxqcmED/ArcGIS/rest/services/EXTERNAL_tcad_parcel/FeatureServer/0",
        params={"f": "json"},
        timeout=8,
    )
    if r.status_code != 200:
        return False, f"HTTP {r.status_code}"
    j = r.json()
    if "error" in j:
        return False, f"ArcGIS error: {j['error'].get('message','?')}"
    return True, f"layer: {j.get('name','?')}"


def _check_config() -> tuple[bool, str]:
    """Scoring config file present and well-formed."""
    import yaml
    from ..config import CONFIG_DIR
    p = CONFIG_DIR / "austin.yaml"
    if not p.exists():
        return False, "config/austin.yaml missing"
    cfg = yaml.safe_load(p.read_text())
    for k in ("primary", "secondary_weights", "geofence"):
        if k not in cfg:
            return False, f"missing section: {k}"
    return True, "config OK"


def _check_storage() -> tuple[bool, str]:
    """Lead database is readable."""
    from ..storage import db
    n = len(db.top(1))
    return True, f"db reachable ({n} sample rows)"


# ─── Registry ───────────────────────────────────────────────────────────────

CHECKS = [
    ("Travis CAD: auth",           _check_prodigy_auth),
    ("Travis CAD: ZIP search",     _check_prodigy_search),
    ("Travis CAD: address lookup", _check_address_lookup),
    ("Austin Open Data (Socrata)", _check_socrata),
    ("ArcGIS parcels (fallback)",  _check_arcgis_fallback),
    ("Scoring config",             _check_config),
    ("Lead database",              _check_storage),
]


def run_checks() -> list[dict]:
    """Run every registered check. Returns a list of dicts (see module docstring)."""
    out = []
    for name, fn in CHECKS:
        r = _timed(fn)
        r["name"] = name
        out.append(r)
    return out


def all_ok(results: list[dict]) -> bool:
    return all(r["ok"] for r in results)
