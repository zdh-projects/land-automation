"""End-to-end pipeline orchestration.

Stages:
  1. fetch_parcels()        — TCAD ArcGIS bulk over geofence
  2. enrich_each(parcel)    — flood zone, code violations, permits, zoning override, LLC
  3. evaluate(lead)         — primary filter + secondary score
  4. skip_trace(lead)       — only for those passing primary
  5. plan_outreach(lead)    — only for top-N
  6. persist + render
"""
from __future__ import annotations
from typing import Iterable
from rich import print
from .sources import tcad, austin_socrata, fema_flood, llc_resolver, travis_tax
from .filter.scorer import evaluate, _years_owned
from .enrich import skiptrace
from .outreach import planner
from .storage import db
from . import profiles


def fetch_parcels() -> list[dict]:
    return tcad.fetch()


def enrich(lead: dict) -> dict:
    addr = lead.get("situs_addr") or ""
    if lead.get("lat") and lead.get("lon"):
        lead["flood_zone"] = fema_flood.flood_zone(lead["lat"], lead["lon"])
    if addr:
        try:
            cv = austin_socrata.code_violations_by_address(addr)
            lead["code_violation_count"] = len(cv)
        except Exception:
            lead["code_violation_count"] = 0
        try:
            permits = austin_socrata.permits_by_address(addr)
            lead["permit_count_10y"] = len(permits)
            lead["no_permits_10y"] = len(permits) == 0
        except Exception:
            pass
        try:
            lead["historic_overlay"] = austin_socrata.is_historic_landmark(addr)
        except Exception:
            pass
        try:
            zoning_override = austin_socrata.zoning_for(addr)
            if zoning_override:
                lead["zoning"] = zoning_override
        except Exception:
            pass

    on = lead.get("owner_name") or ""
    ent = llc_resolver.resolve(on)
    lead["is_entity"] = ent["is_entity"]
    if ent["is_entity"]:
        lead["entity_candidates"] = ent["candidates"]

    try:
        td = travis_tax.is_tax_delinquent(lead.get("parcel_id"))
        if td is not None:
            lead["tax_delinquent"] = td
    except Exception:
        pass

    # Owner geo flags
    owner_addr = lead.get("owner_addr") or ""
    situs = lead.get("situs_addr") or ""
    lead["absentee_owner"] = bool(owner_addr and situs and owner_addr.strip().upper() != situs.strip().upper())
    lead["out_of_state_owner"] = (lead.get("owner_state") or "").upper() not in ("", "TX")
    lead["years_owned"] = _years_owned(lead.get("last_sale_date"))
    return lead


def run(limit_parcels: int = 5000, top_n_outreach: int = 25, do_skiptrace: bool = True) -> dict:
    parcels = fetch_parcels()[:limit_parcels]
    print(f"[bold]fetched[/] {len(parcels)} parcels")
    qualified: list[dict] = []
    for i, p in enumerate(parcels):
        try:
            p = enrich(p)
            scored = evaluate(p)
            db.upsert(scored)
            if scored["passes_primary"]:
                qualified.append(scored)
        except Exception as e:
            print(f"[yellow]skip[/] {p.get('situs_addr')}: {e}")
    qualified.sort(key=lambda x: x.get("score", 0), reverse=True)
    print(f"[bold]qualified[/] {len(qualified)} | top-{top_n_outreach} → outreach")

    for lead in qualified[:top_n_outreach]:
        if do_skiptrace and lead.get("owner_name"):
            try:
                lead["skiptrace"] = skiptrace.trace(lead["owner_name"])
            except Exception as e:
                lead["skiptrace"] = {"error": str(e)}
        try:
            plan = planner.plan(lead)
        except Exception as e:
            plan = {"error": str(e)}
        profiles.write(lead, plan)

    return {
        "fetched": len(parcels),
        "qualified": len(qualified),
        "outreach_built": min(top_n_outreach, len(qualified)),
    }
