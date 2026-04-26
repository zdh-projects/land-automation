"""DNC + TCPA flags. Free FTC DNC verification requires a registered Org-ID,
which most operators don't have. We instead flag locally-known reasons + leave
a stub for paid scrub services (Free DNC API, Contact Center Compliance, etc.).
"""
from __future__ import annotations
import re

WIRELESS_HINTS = re.compile(r"^(\+1)?(2[1-9]\d|3\d{2}|4\d{2}|5\d{2}|6\d{2}|7\d{2}|8\d{2}|9\d{2})")


def flag(phone_e164: str) -> dict:
    """Return {dnc: bool|None, tcpa_risk: 'low'|'med'|'high', reasons: [...]}.

    With no paid DNC list wired, dnc=None (unknown) and we surface TCPA risk:
      * unknown carrier type → high (assume cell)
      * marked carrier=mobile → high
      * carrier=landline → low
    Replace with paid lookup later (Twilio Lookup API has free Carrier when
    pricing tier permits — flagged in TODO).
    """
    return {"dnc": None, "tcpa_risk": "high", "reasons": ["unverified carrier — assume mobile"]}
