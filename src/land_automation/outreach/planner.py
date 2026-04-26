"""Outreach plan generator — 4-channel sequence per lead.

Cost-conscious model routing:
  * Default: OpenRouter → google/gemini-2.5-flash (very cheap, strong copy)
  * Fallback: anthropic/claude-haiku-4-5 if OpenRouter unavailable
  * Override via env LAND_OUTREACH_MODEL

The planner injects the lead profile + Zane's brand voice (concise, direct,
no-pressure investor) and produces:
  - Direct mail letter (1 page)
  - SMS opener (≤160 chars, single segment)
  - Cold call script (60–90 sec)
  - Email v1 (subject + body)
  - 7-step cadence with timing
"""
from __future__ import annotations
import json, os
from typing import Any
from ..utils import http
from ..config import env

MODEL = env("LAND_OUTREACH_MODEL", "google/gemini-2.5-flash")
OR_KEY = env("OPENROUTER_API_KEY")
ANTHROPIC_KEY = env("ANTHROPIC_API_KEY")

SYSTEM = """You write outreach for an Austin-based investor (Zane) who buys
older single-family homes for tear-down + 3-townhome rebuilds. Voice: warm,
direct, respectful, no-pressure. Never mention "investor", "wholesale", or
"distress". Always offer optionality (cash, fast close, lease-back option).
Always give the seller an out. Personalize using lead context. Output must be
strict JSON matching the schema."""

SCHEMA_HINT = """Return JSON of shape:
{
  "letter":      "string (markdown OK)",
  "sms":         "string (<=160 chars)",
  "voicemail":   "string (60-90s when read)",
  "call_script": "string (talk track with branches)",
  "email":       {"subject": "string", "body": "string"},
  "cadence": [
    {"day": 0,  "channel": "mail",  "note": "..."},
    {"day": 4,  "channel": "sms",   "note": "..."},
    {"day": 7,  "channel": "call",  "note": "..."},
    {"day": 11, "channel": "email", "note": "..."},
    {"day": 18, "channel": "mail",  "note": "..."},
    {"day": 25, "channel": "sms",   "note": "..."},
    {"day": 35, "channel": "call",  "note": "..."}
  ],
  "personalization_used": ["..."]
}"""


def _openrouter(prompt: str) -> str:
    if not OR_KEY:
        return ""
    body = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt + "\n\n" + SCHEMA_HINT},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.5,
    }
    r = http.post(
        "https://openrouter.ai/api/v1/chat/completions",
        json=body,
        headers={"Authorization": f"Bearer {OR_KEY}"},
        timeout=60.0,
    )
    return r.json()["choices"][0]["message"]["content"]


def _anthropic(prompt: str) -> str:
    if not ANTHROPIC_KEY:
        return ""
    body = {
        "model": "claude-haiku-4-5",
        "max_tokens": 2000,
        "system": SYSTEM,
        "messages": [{"role": "user", "content": prompt + "\n\n" + SCHEMA_HINT}],
    }
    r = http.post(
        "https://api.anthropic.com/v1/messages",
        json=body,
        headers={
            "x-api-key": ANTHROPIC_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        timeout=60.0,
    )
    parts = r.json().get("content", [])
    return "".join(p.get("text", "") for p in parts if p.get("type") == "text")


def _llm(prompt: str) -> dict:
    raw = _openrouter(prompt) or _anthropic(prompt)
    if not raw:
        return {}
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("```", 2)[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except Exception:
        # Try to grab the first {...} block
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(raw[start : end + 1])
            except Exception:
                return {"_raw": raw}
        return {"_raw": raw}


def _fallback_plan(lead: dict) -> dict:
    """No-LLM template plan so the pipeline never fails-closed."""
    name = (lead.get("owner_name") or "Owner").split(",")[0].title()
    addr = lead.get("situs_addr") or "your property"
    return {
        "letter": (
            f"Dear {name},\n\n"
            f"I'm a local builder in Austin and I noticed your property at {addr}. "
            "I'm reaching out directly because I'd like to make you a fair cash offer "
            "on your timeline — no agents, no fees, no pressure. If now isn't the "
            "right time, no problem; please keep my number for whenever it is.\n\n"
            "Zane Harris  •  (XXX) XXX-XXXX"
        ),
        "sms": f"Hi {name}, this is Zane — local Austin builder. Open to a fair cash offer on {addr}? Reply STOP to opt out.",
        "voicemail": (
            f"Hi {name}, this is Zane Harris, a local Austin builder. I'm calling about "
            f"{addr}. If you'd ever consider selling, I'd love to make you a no-obligation "
            "cash offer on your timeline. My number is XXX-XXX-XXXX. Thanks, have a great day."
        ),
        "call_script": "Open: confirm name + property. Ask: 'Have you ever thought about selling?' If yes → schedule walkthrough. If no → ask permission to follow up in 6 months.",
        "email": {
            "subject": f"Quick note about {addr}",
            "body": f"Hi {name}, local builder here — sending a quick note in case you'd ever consider a fair cash offer on {addr}. No pressure either way. — Zane",
        },
        "cadence": [
            {"day": 0,  "channel": "mail",  "note": "letter v1"},
            {"day": 4,  "channel": "sms",   "note": "soft opener"},
            {"day": 7,  "channel": "call",  "note": "live attempt + voicemail"},
            {"day": 11, "channel": "email", "note": "if email known"},
            {"day": 18, "channel": "mail",  "note": "letter v2"},
            {"day": 25, "channel": "sms",   "note": "value-add nudge"},
            {"day": 35, "channel": "call",  "note": "final live attempt"},
        ],
        "personalization_used": ["address", "owner_first_name"],
        "_fallback": True,
    }


def plan(lead: dict) -> dict:
    profile = {
        "owner_name": lead.get("owner_name"),
        "address": lead.get("situs_addr"),
        "city": lead.get("situs_city"),
        "zip": lead.get("situs_zip"),
        "year_built": lead.get("year_built"),
        "lot_acres": lead.get("lot_acres"),
        "land_value": lead.get("land_value"),
        "tenure_years": lead.get("years_owned"),
        "absentee": lead.get("absentee_owner"),
        "out_of_state": lead.get("out_of_state_owner"),
        "probate": lead.get("probate"),
        "tax_delinquent": lead.get("tax_delinquent"),
        "code_violations": lead.get("code_violation_count"),
        "score": lead.get("score"),
        "score_reasons": lead.get("score_reasons"),
    }
    prompt = (
        "Write outreach for this lead. Pick the angle (legacy, tax burden, "
        "absentee, neglect, probate, retirement) based on score_reasons.\n\n"
        f"LEAD:\n{json.dumps(profile, indent=2)}"
    )
    out = _llm(prompt)
    if not out or "_raw" in out and "letter" not in out:
        return _fallback_plan(lead)
    return out
