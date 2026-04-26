# land-automation

Austin (Travis County) tear-down land acquisition pipeline.

Discovery → tear-down scoring → owner enrichment → outreach plan.

## Stack
- Python 3.11, `uv`, Playwright, httpx, SQLite (Phase 1)
- LLM via OpenRouter (`google/gemini-2.5-flash` default) → Anthropic Haiku fallback
- Free public sources only in v1 (TCAD ArcGIS, Austin Open Data Socrata, FEMA NFHL, OpenCorporates, TruePeopleSearch / FastPeopleSearch / ThatsThem)

## Sources
| Stage | Source | Free | Notes |
|---|---|---|---|
| Parcels | TCAD via ArcGIS Feature Service | ✅ | Bulk + bbox filter |
| Code violations | Austin Open Data (Socrata) | ✅ | Discovery API → no hard-coded ids |
| Permits / demolitions | Austin Open Data | ✅ | |
| Zoning, historic landmarks | Austin Open Data | ✅ | |
| Flood zone | FEMA NFHL REST | ✅ | Lat/lon point lookup |
| Probate / lis pendens | Travis County Clerk | ✅ | Playwright, best-effort |
| Tax delinquent | Travis County Tax Office | ✅ | Playwright, best-effort |
| LLC → officers | OpenCorporates + TX SOS | ✅ | Free tier |
| Skip trace | TPS / FPS / TT | ✅ | Cross-validated |
| Outreach copy | OpenRouter / Anthropic | $ | <$0.01 per lead |

## Setup (one command)
```bash
bash scripts/setup.sh
```

Or manually:
```bash
uv venv && source .venv/bin/activate
uv pip install -e .
python -m playwright install chromium
cp .env.example .env
```

## Use it inside Claude Code

This repo ships as a Claude Code plugin. Once installed (or once Claude is launched from this directory) you'll get:

- `/land-setup`   — install + verify
- `/land-find <address>` — single-address tear-down evaluation
- `/land-run [limit] [top]` — full pipeline run
- `/land-tune <plain english>` — adjust scoring rules
- `/land-context <plain english>` — feed comps, notes, exclusions
- `/land-validate` — gate
- `/land-ui` — local Streamlit dashboard

The MCP server (`land-mcp`) exposes the pipeline as tools — Claude can call `land_score`, `land_skiptrace`, `land_outreach`, etc. directly.

A pre-loaded subagent `land-acquirer` is available (sonnet) for batched workflows.

See [QUICKSTART.md](QUICKSTART.md) for the non-technical walkthrough.

## Run
```bash
land run --limit 5000 --top 25
land top 25
```

Per-lead profiles land in `data/profiles/<parcel_id>.md`.

## Cron (weekly, Mondays 5:15am)
```bash
cp scripts/com.zane.land-automation.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.zane.land-automation.plist
```

## QA
```bash
python tests/qa_seeds.py       # public seed comps from config/seeds.yaml
python tests/qa_validation.py  # private holdout — must hit ≥1 to pass
```

## What this does NOT do (v1)
- No auto-send. Outreach is generated only.
- No paid skip-trace. Free sources first; paid wired by env var when ready.
- No Norse/AgentOS/Zoe DB writes. Self-contained.
