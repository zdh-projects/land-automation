"""Travis County Tax Office — delinquent / lien check by parcel id.

Public lookup: https://tax-office.traviscountytx.gov/property-search
"""
from __future__ import annotations
from ..utils import cache

SEARCH_URL = "https://tax-office.traviscountytx.gov/property-search"


def is_tax_delinquent(parcel_id: str) -> bool | None:
    if not parcel_id:
        return None
    ck = str(parcel_id)
    cached = cache.get("travis_tax", ck, ttl_s=7 * 86400)
    if cached is not None:
        return cached

    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        cache.set("travis_tax", ck, None)
        return None

    delinquent = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=30_000)
            try:
                page.fill("input[name*='propertyId'], input#propertyId", str(parcel_id))
                page.click("button[type=submit], input[type=submit]")
                page.wait_for_load_state("networkidle", timeout=20_000)
                body = page.content().upper()
                delinquent = ("DELINQUENT" in body) or ("PAST DUE" in body)
            except Exception:
                delinquent = None
            browser.close()
    except Exception:
        delinquent = None
    cache.set("travis_tax", ck, delinquent)
    return delinquent
