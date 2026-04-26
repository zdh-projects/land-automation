---
name: land-automation
description: Use when the user asks about Austin land acquisition, tear-down candidates, parcel research, or wants to find / score / contact property owners. Triggers on phrases like "find tear-downs", "look up parcel", "is this a good lot", "skip trace", "who owns", "outreach to owner", "land deal", "TCAD", "Travis County".
---

# Land Automation skill

## What this is
A pipeline that goes Austin parcel data → tear-down score → owner enrichment → outreach plan. Wired to:
- Travis CAD's Prodigy public JSON API (auth + fulltext + property detail)
- Austin Open Data (code violations, permits, zoning, historic)
- FEMA flood zones
- OpenCorporates (LLC owners)
- Free skip-trace (TruePeopleSearch / FastPeopleSearch / ThatsThem)
- OpenRouter (cheap LLM) for outreach copy

## When to use which tool

| User intent | Tool |
|---|---|
| "Look up 1234 Main St" | `land_lookup` (fast, single record) |
| "Is 1234 Main a tear-down?" | `land_score` (lookup + checklist evaluation) |
| "Find owners on Banister" | `land_search` (fulltext street name) |
| "Who can I call about this?" | `land_skiptrace` (free phones) |
| "Write me an outreach plan" | `land_outreach` |
| "Find 25 deals this week" | `land_run` (full pipeline) |
| "Show me the leaderboard" | `land_top` |
| "Did I break it?" | `land_validate` |
| "Tune scoring" | `land_config_set` |

## Behavior rules

- **Never spend without permission.** Skip-trace and outreach LLM calls are free-tier by default. If a paid path would help, ask first.
- **Never auto-send outreach.** This tool only generates copy + cadence. Sending requires the user's explicit approval and an unrelated send tool.
- **Trust the validation gate.** If the user changes scoring, recommend running `/land-validate` after.
- **Be terse.** Prefer tables and bullet points to paragraphs. Don't restate user input.

## Improving the system

The user can feed new context via `/land-context`:
- New known-good comps → `config/seeds.yaml`
- Tuning weights/thresholds → `config/austin.yaml`
- Free-text rules / neighborhood notes → `config/notes.md` (read by outreach planner)
- Address exclusions → `config/exclusions.yaml`

## Local UI
The Streamlit app at `localhost:8501` is the day-to-day surface — leads table, profile view, weight sliders, run controls. Launch with `/land-ui`.
