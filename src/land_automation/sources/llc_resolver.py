"""LLC / Trust owner resolution → human officers.

Order of attempts (free first):
 1. OpenCorporates public search (rate-limited but free without key)
 2. TX SOSDirect free name index (Playwright)
"""
from __future__ import annotations
from urllib.parse import quote_plus
from ..utils import http, cache


def looks_like_entity(name: str) -> bool:
    if not name:
        return False
    n = name.upper()
    return any(t in n for t in (" LLC", " L.L.C", " INC", " CORP", " LP", " LTD",
                                " TRUST", " TRUSTEE", " HOLDINGS", " PARTNERS",
                                " LIMITED", " COMPANY"))


def opencorporates_search(name: str) -> list[dict]:
    if not name:
        return []
    ck = name
    cached = cache.get("opencorp", ck, ttl_s=30 * 86400)
    if cached is not None:
        return cached
    url = "https://api.opencorporates.com/v0.4/companies/search"
    params = {"q": name, "jurisdiction_code": "us_tx"}
    try:
        r = http.get(url, params=params, timeout=20.0)
        results = r.json().get("results", {}).get("companies", [])
        out = [
            {
                "name": c["company"]["name"],
                "number": c["company"]["company_number"],
                "status": c["company"].get("current_status"),
                "jurisdiction": c["company"].get("jurisdiction_code"),
                "officers": [],  # resolved separately if needed
                "url": c["company"].get("opencorporates_url"),
            }
            for c in results[:10]
        ]
    except Exception:
        out = []
    cache.set("opencorp", ck, out)
    return out


def resolve(owner_name: str) -> dict:
    """Return {is_entity, candidates: [...] } for downstream skip trace."""
    if not looks_like_entity(owner_name):
        return {"is_entity": False, "candidates": []}
    candidates = opencorporates_search(owner_name)
    return {"is_entity": True, "candidates": candidates}
