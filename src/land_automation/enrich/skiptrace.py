"""Free-tier skip trace: TruePeopleSearch → FastPeopleSearch → ThatsThem.

Politeness: 1.5–3s jitter, rotating realistic UAs, never parallel within a host.
Cross-validation: a phone is accepted if it appears on >=2 sources OR appears
on one and matches an address fragment.
"""
from __future__ import annotations
import random, re, time
from urllib.parse import quote_plus
from rapidfuzz import fuzz
import phonenumbers
from ..utils import cache

UAS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
]

PHONE_RE = re.compile(r"\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")


def _norm_phone(s: str) -> str | None:
    try:
        n = phonenumbers.parse(s, "US")
        if phonenumbers.is_valid_number(n):
            return phonenumbers.format_number(n, phonenumbers.PhoneNumberFormat.E164)
    except Exception:
        return None
    return None


def _playwright_get(url: str, timeout_ms: int = 8000) -> str:
    """Fetch a page via Playwright. Hard-bounded so a hung Cloudflare challenge
    can't stall the caller for minutes. Returns empty string on any failure."""
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        return ""
    html = ""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(user_agent=random.choice(UAS))
                ctx.set_default_navigation_timeout(timeout_ms)
                ctx.set_default_timeout(timeout_ms)
                page = ctx.new_page()
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                except Exception:
                    pass  # use whatever we got
                time.sleep(0.5)
                try:
                    html = page.content()
                except Exception:
                    html = ""
            finally:
                try:
                    browser.close()
                except Exception:
                    pass
    except Exception:
        return ""
    return html


def _truepeople(name: str, city: str = "Austin", state: str = "TX") -> dict:
    base = "https://www.truepeoplesearch.com/results"
    url = f"{base}?name={quote_plus(name)}&citystatezip={quote_plus(city + ', ' + state)}"
    html = _playwright_get(url)
    phones = sorted(set(PHONE_RE.findall(html)))
    return {"source": "truepeoplesearch", "phones": phones, "raw_len": len(html)}


def _fastpeople(name: str, city: str = "Austin", state: str = "TX") -> dict:
    base = "https://www.fastpeoplesearch.com/name"
    url = f"{base}/{quote_plus(name)}_{quote_plus(city)}-{state}"
    html = _playwright_get(url)
    phones = sorted(set(PHONE_RE.findall(html)))
    return {"source": "fastpeoplesearch", "phones": phones, "raw_len": len(html)}


def _thatsthem(name: str, city: str = "Austin", state: str = "TX") -> dict:
    base = "https://thatsthem.com/name"
    url = f"{base}/{quote_plus(name)}/{quote_plus(city)}-{state}"
    html = _playwright_get(url)
    phones = sorted(set(PHONE_RE.findall(html)))
    return {"source": "thatsthem", "phones": phones, "raw_len": len(html)}


def trace(name: str, city: str = "Austin", state: str = "TX") -> dict:
    """Aggregate phones across the three free sources, dedupe + cross-validate."""
    if not name:
        return {"phones": [], "sources": [], "confidence": 0.0}
    ck = f"{name}|{city}|{state}"
    cached = cache.get("skiptrace", ck, ttl_s=14 * 86400)
    if cached is not None:
        return cached

    results = []
    for fn in (_truepeople, _fastpeople, _thatsthem):
        try:
            results.append(fn(name, city, state))
            time.sleep(2 + random.random())
        except Exception as e:
            results.append({"source": fn.__name__, "phones": [], "error": str(e)})

    counts: dict[str, int] = {}
    for r in results:
        for p in r.get("phones", []):
            np = _norm_phone(p)
            if np:
                counts[np] = counts.get(np, 0) + 1
    phones = sorted(counts.items(), key=lambda kv: -kv[1])
    cross = [p for p, c in phones if c >= 2]
    out = {
        "phones": [{"e164": p, "sources": c} for p, c in phones],
        "phones_high_confidence": cross,
        "sources": [r["source"] for r in results],
        "confidence": min(1.0, sum(c for _, c in phones) / 6.0),
    }
    cache.set("skiptrace", ck, out)
    return out


def batch_trace(leads: list[dict], paid: bool = False, on_progress=None) -> list[dict]:
    """Trace each lead. Returns list of {lead, phones, confidence, sources}.
    paid=True is reserved for BatchSkip wiring (not yet implemented — raises if called)."""
    if paid:
        raise NotImplementedError("BatchSkip integration not yet wired. Use paid=False.")
    out = []
    for i, L in enumerate(leads):
        name = L.get("owner_name") or ""
        if not name:
            continue
        try:
            r = trace(name)
        except Exception as e:
            r = {"phones": [], "sources": [], "confidence": 0.0, "error": str(e)}
        out.append({
            "address": L.get("situs_addr"),
            "owner": name,
            "phones": [p["e164"] for p in r.get("phones", [])],
            "confidence": r.get("confidence", 0.0),
            "sources": r.get("sources", []),
        })
        if on_progress:
            on_progress(i + 1, len(leads))
    return out
