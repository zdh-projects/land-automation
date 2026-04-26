"""Sanity check: look up public seed comps in TCAD and run the scorer."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from land_automation.config import SEEDS
from land_automation.sources import tcad
from land_automation.filter.scorer import evaluate
from land_automation import pipeline


def lookup_by_address(addr: str, zip_code: str) -> dict | None:
    # ArcGIS where-clause search (not just bbox)
    import urllib.parse, json as _json
    from land_automation.utils import http
    addr_u = addr.upper().replace("'", "''")
    where = f"upper(SITUS) like '%{addr_u}%' OR upper(SITUS_ADDR) like '%{addr_u}%' OR upper(SITE_ADDR) like '%{addr_u}%' OR upper(PROPERTY_ADDRESS) like '%{addr_u}%'"
    params = {
        "where": where,
        "outFields": "*",
        "outSR": "4326",
        "f": "geojson",
        "resultRecordCount": 5,
    }
    for base in tcad.TCAD_FEATURE_SERVICES:
        try:
            r = http.get(f"{base}/query", params=params)
            feats = r.json().get("features", [])
            if feats:
                return tcad.normalize(feats[0])
        except Exception:
            continue
    return None


def main():
    rows = []
    for s in SEEDS:
        if "Dallas" in s.get("area", ""):
            continue
        p = lookup_by_address(s["addr"], s["zip"])
        if not p:
            rows.append((s["addr"], "NOT_FOUND", 0, []))
            continue
        scored = evaluate(pipeline.enrich(p))
        rows.append((s["addr"], "PASS" if scored["passes_primary"] else "FAIL", scored.get("score", 0), scored.get("primary_fails", [])))
    for r in rows:
        print(f"{r[0]:<35} {r[1]:<10} score={r[2]:<3}  fails={','.join(r[3])}")


if __name__ == "__main__":
    main()
