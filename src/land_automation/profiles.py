"""Render the Austin Land Acquisition Checklist + outreach plan as markdown."""
from __future__ import annotations
import json
from pathlib import Path
from datetime import date
from .config import DATA_DIR

PROFILES_DIR = DATA_DIR / "profiles"
PROFILES_DIR.mkdir(parents=True, exist_ok=True)


def _y(v) -> str:
    if v is True:  return "Yes"
    if v is False: return "No"
    if v in (None, ""): return "—"
    return str(v)


def render(lead: dict, plan: dict | None = None) -> str:
    sr = lead.get("score_reasons") or {}
    md = []
    md.append("# Austin Land Acquisition Checklist")
    md.append("Teardown & New Build Site Research — Travis County, Texas\n")
    md.append(f"**Date:** {date.today().isoformat()}  ")
    md.append(f"**Prepared By:** land-automation v0.1  ")
    md.append(f"**Lead Score:** {lead.get('score', 0)} / 100\n")

    md.append("## PRIMARY CRITERIA (Must Meet)")
    md.append("| Factor | Value | Recommended |")
    md.append("|---|---|---|")
    md.append(f"| Zoning | {_y(lead.get('zoning'))} | SF-2, SF-3, or SF-6 |")
    md.append(f"| Historic Overlay | {_y(lead.get('historic_overlay'))} | Must NOT be present |")
    md.append(f"| Year Built | {_y(lead.get('year_built'))} | Before 1990 |")
    md.append(f"| Lot Size (sqft) | {_y(lead.get('lot_sqft'))} | 5,750+ sq ft |")
    iv = lead.get('improvement_value'); lv = lead.get('land_value')
    ratio = f"{(float(iv)/float(lv)):.0%}" if iv and lv else "—"
    md.append(f"| Imp / Land Ratio | {ratio} | < 50% |")
    md.append(f"| Years Owned | {_y(lead.get('years_owned'))} | 10+ years |")
    md.append(f"| Free & Clear | {_y(lead.get('free_and_clear'))} | Preferred |")
    md.append(f"| Flood Zone | {_y(lead.get('flood_zone'))} | Outside 100-yr |")
    md.append(f"| Land Use Code | {_y(lead.get('land_use_code'))} | A1 (SFR) |")
    md.append(f"| Condition | {_y(lead.get('condition'))} | Fair or Poor |\n")

    md.append("## SECONDARY CRITERIA (Motivation & Upside)")
    md.append("| Signal | Hit | Weight |")
    md.append("|---|---|---|")
    for k, w in sr.items():
        md.append(f"| {k.replace('_',' ').title()} | ✅ | +{w} |")
    md.append("")

    md.append("## Property")
    md.append(f"- **Address:** {lead.get('situs_addr')}")
    md.append(f"- **Zip:** {lead.get('situs_zip')}")
    md.append(f"- **Parcel ID:** {lead.get('parcel_id')}")
    md.append(f"- **Land Value:** ${(_y(lead.get('land_value')) or '—')}")
    md.append(f"- **Improvement Value:** ${(_y(lead.get('improvement_value')) or '—')}")
    md.append("")

    md.append("## Owner")
    md.append(f"- **Name:** {lead.get('owner_name')}")
    md.append(f"- **Mailing:** {lead.get('owner_addr')}, {lead.get('owner_city')}, {lead.get('owner_state')} {lead.get('owner_zip')}")
    md.append(f"- **Absentee:** {_y(lead.get('absentee_owner'))}")
    md.append(f"- **Out-of-state:** {_y(lead.get('out_of_state_owner'))}")
    md.append(f"- **Entity:** {_y(lead.get('is_entity'))}")
    sk = lead.get("skiptrace") or {}
    if sk.get("phones_high_confidence"):
        md.append(f"- **Phones (high confidence):** {', '.join(sk['phones_high_confidence'])}")
    elif sk.get("phones"):
        md.append(f"- **Phones (low confidence):** {', '.join(p['e164'] for p in sk['phones'])}")
    md.append("")

    if plan:
        md.append("## Outreach Plan")
        md.append("### Direct Mail")
        md.append(plan.get("letter", "—"))
        md.append("\n### SMS")
        md.append(plan.get("sms", "—"))
        md.append("\n### Voicemail")
        md.append(plan.get("voicemail", "—"))
        md.append("\n### Call Script")
        md.append(plan.get("call_script", "—"))
        em = plan.get("email") or {}
        md.append("\n### Email")
        md.append(f"**Subject:** {em.get('subject','—')}\n\n{em.get('body','—')}")
        md.append("\n### Cadence")
        for step in plan.get("cadence", []):
            md.append(f"- D+{step.get('day')} **{step.get('channel')}** — {step.get('note','')}")
    return "\n".join(md)


def write(lead: dict, plan: dict | None = None) -> Path:
    pid = str(lead.get("parcel_id") or lead.get("situs_addr") or "lead").replace("/", "_")
    p = PROFILES_DIR / f"{pid}.md"
    p.write_text(render(lead, plan))
    return p
