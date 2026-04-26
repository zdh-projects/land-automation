"""Tear-down scorer for Travis County parcels.

Pipeline:
  1. apply primary hard filters → drop ineligibles
  2. compute weighted secondary score (0–100)
  3. attach reasons + checklist for each lead
"""
from __future__ import annotations
from datetime import datetime
from typing import Any
from ..config import AUSTIN
from ..utils.geo import in_geofence

CFG = AUSTIN
P = CFG["primary"]
W = CFG["secondary_weights"]


def _f(x, default=None):
    try:
        return float(x) if x not in (None, "") else default
    except Exception:
        return default


def _i(x, default=None):
    try:
        return int(float(x)) if x not in (None, "") else default
    except Exception:
        return default


def _norm_zoning(z: str | None) -> str:
    if not z:
        return ""
    z = z.upper().strip().replace(" ", "")
    # Austin zoning often appears like "SF-3" or "SF3" or "SF-3-NP"
    if z.startswith("SF"):
        # take first segment after SF
        for cand in ("SF-2", "SF-3", "SF-6"):
            if cand.replace("-", "") in z.replace("-", ""):
                return cand
    return z


def _years_owned(last_sale_date: Any) -> int | None:
    if not last_sale_date:
        return None
    try:
        d = str(last_sale_date)[:10]
        for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
            try:
                dt = datetime.strptime(d, fmt)
                return datetime.utcnow().year - dt.year
            except ValueError:
                continue
    except Exception:
        return None
    return None


def primary_filter(lead: dict) -> tuple[bool, list[str]]:
    """Return (passes, list_of_failed_reasons)."""
    fails: list[str] = []
    g = CFG["geofence"]
    if not in_geofence(lead.get("lat"), lead.get("lon"), g["center_lat"], g["center_lon"], g["radius_miles"]):
        fails.append("outside_geofence")

    z = _norm_zoning(lead.get("zoning"))
    if z and z not in P["zoning_allowed"]:
        fails.append(f"zoning_{z}")

    if lead.get("historic_overlay") is True:
        fails.append("historic_overlay")

    yb = _i(lead.get("year_built"))
    if yb is not None and yb > P["year_built_max"]:
        fails.append(f"year_built_{yb}")

    sqft = _f(lead.get("lot_sqft")) or (_f(lead.get("lot_acres")) or 0) * 43560
    if sqft and sqft < P["lot_size_sqft_min"]:
        fails.append(f"lot_too_small_{int(sqft)}")
    max_sqft = P["lot_size_sqft_max_acres"] * 43560
    if sqft and sqft > max_sqft:
        fails.append(f"lot_too_big_{int(sqft)}")

    iv = _f(lead.get("improvement_value"))
    lv = _f(lead.get("land_value"))
    if iv is not None and lv and lv > 0:
        if iv / lv > P["improvement_to_land_ratio_max"]:
            fails.append(f"imp_to_land_{iv/lv:.2f}")

    yo = _years_owned(lead.get("last_sale_date"))
    if yo is not None and yo < P["years_owned_min"]:
        fails.append(f"tenure_{yo}")

    if lv is not None and lv > P["land_value_max_usd"]:
        fails.append(f"land_value_{int(lv)}")

    luc = (lead.get("land_use_code") or "").upper().strip()
    if luc and luc not in P["land_use_codes"]:
        fails.append(f"land_use_{luc}")

    fz = (lead.get("flood_zone") or "").upper()
    if fz in P["flood_zone_exclude"]:
        fails.append(f"flood_{fz}")

    cond = (lead.get("condition") or "").upper()
    if cond and not any(c in cond for c in P["condition_allowed"]):
        # condition is missing for many parcels — only fail if explicitly good
        if cond in ("EXCELLENT", "GOOD", "VERY GOOD", "E", "G"):
            fails.append(f"condition_{cond}")

    return (len(fails) == 0, fails)


def _flag(lead: dict, key: str) -> bool:
    v = lead.get(key)
    return bool(v) if not isinstance(v, str) else v.strip().lower() in ("y", "yes", "true", "1")


def secondary_score(lead: dict) -> tuple[int, dict]:
    score = 0
    reasons: dict[str, int] = {}

    def add(key: str, on: bool):
        nonlocal score
        if on and key in W:
            score += W[key]
            reasons[key] = W[key]

    # Owner-side
    owner_state = (lead.get("owner_state") or "").upper()
    situs_state = "TX"
    add("absentee_owner",
        bool(lead.get("owner_addr") and lead.get("situs_addr")
             and lead["owner_addr"].strip().upper() != lead["situs_addr"].strip().upper()))
    add("out_of_state_owner", owner_state != "" and owner_state != situs_state)
    add("no_homestead_exemption", not _flag(lead, "homestead"))

    # Demographics (proxy via tenure when available)
    yo = _years_owned(lead.get("last_sale_date")) or 0
    add("long_tenure_20plus", yo >= 20)
    if lead.get("owner_age"):
        age = _i(lead.get("owner_age"), 0) or 0
        add("owner_age_65", age >= 65)
        add("owner_age_70", age >= 70)

    # Equity / mortgage status
    add("equity_70_plus", _flag(lead, "high_equity"))
    add("free_and_clear", _flag(lead, "free_and_clear"))

    # Distress
    add("probate_inherited", _flag(lead, "probate"))
    add("multiple_heirs", _flag(lead, "multiple_heirs"))
    add("divorce_filing", _flag(lead, "divorce"))
    add("bankruptcy", _flag(lead, "bankruptcy"))
    add("tax_delinquent_or_lien", _flag(lead, "tax_delinquent"))

    cv = _i(lead.get("code_violation_count"), 0) or 0
    add("code_violation_any", cv >= 1)
    add("code_violation_3plus", cv >= 3)

    add("vacant_property", _flag(lead, "vacant"))
    add("no_permits_10y", _flag(lead, "no_permits_10y"))

    # Lot characteristics
    add("corner_lot", _flag(lead, "corner_lot"))
    add("alley_access", _flag(lead, "alley_access"))
    add("duplex_triplex_eligible_home", _flag(lead, "home_eligible"))
    add("rezoning_potential", _flag(lead, "rezoning_potential"))

    # Pricing
    lsp = _f(lead.get("last_sale_price"))
    lv = _f(lead.get("land_value"))
    if lsp and lv and lsp / max(lv, 1) < 0.25:
        add("very_low_historic_purchase_price", True)

    add("llc_or_trust_owner", _flag(lead, "is_entity"))

    score = min(score, CFG["scoring"]["cap"])
    return score, reasons


def evaluate(lead: dict) -> dict:
    passes, fails = primary_filter(lead)
    if not passes:
        return {**lead, "passes_primary": False, "primary_fails": fails, "score": 0, "score_reasons": {}}
    score, reasons = secondary_score(lead)
    return {**lead, "passes_primary": True, "primary_fails": [], "score": score, "score_reasons": reasons}
