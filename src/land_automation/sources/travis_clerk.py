"""Travis County Clerk — probate, lis pendens, deed records.

The free public index lives at https://countyclerk.traviscountytx.gov.
There's no public API, so we use Playwright to drive the search form.
This module is best-effort and gracefully returns empty on failure;
a paid source can replace it later (DataTree, Daily Court Review).
"""
from __future__ import annotations
from typing import Iterable
from ..utils import cache

SEARCH_URL = "https://countyclerk.traviscountytx.gov/recordings-search"


def search_by_name(owner_name: str, doc_types: tuple[str, ...] = ("PROBATE", "LIS PENDENS")) -> list[dict]:
    """Returns indexed records matching owner_name. Stub returns [] when
    Playwright isn't installed; live impl below."""
    ck = f"{owner_name}|{','.join(doc_types)}"
    cached = cache.get("travis_clerk", ck, ttl_s=14 * 86400)
    if cached is not None:
        return cached
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        cache.set("travis_clerk", ck, [])
        return []

    rows: list[dict] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=30_000)
            # The site shape changes frequently; we attempt the most common
            # selectors and bail if the form isn't there.
            try:
                page.fill("input[name*='Name'], input#partyName", owner_name)
                page.click("button[type=submit], input[type=submit]")
                page.wait_for_load_state("networkidle", timeout=20_000)
                table_rows = page.query_selector_all("table tbody tr")
                for tr in table_rows[:50]:
                    cells = [c.inner_text().strip() for c in tr.query_selector_all("td")]
                    if not cells:
                        continue
                    text = " ".join(cells).upper()
                    if any(t in text for t in doc_types):
                        rows.append({"row": cells})
            except Exception:
                pass
            browser.close()
    except Exception:
        pass

    cache.set("travis_clerk", ck, rows)
    return rows


def has_probate(owner_name: str) -> bool:
    return any("PROBATE" in " ".join(r.get("row", [])).upper() for r in search_by_name(owner_name, ("PROBATE",)))


def has_lis_pendens(owner_name: str) -> bool:
    return any("LIS PENDENS" in " ".join(r.get("row", [])).upper() for r in search_by_name(owner_name, ("LIS PENDENS",)))
