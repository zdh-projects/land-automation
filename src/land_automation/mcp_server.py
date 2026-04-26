"""MCP server that exposes the land-automation pipeline to Claude Code.

Tools:
  land_search(query)                      — fulltext search TCAD
  land_lookup(address)                    — full address → enriched lead
  land_score(address)                     — lookup + primary/secondary score
  land_skiptrace(name)                    — free-tier phone/owner trace
  land_outreach(address)                  — generate 4-channel outreach plan
  land_run(limit, top, do_skiptrace)      — full pipeline run (writes profiles)
  land_top(n)                             — top-N qualified leads from store
  land_validate()                         — run private holdout gate
  land_config_get / land_config_set(...)  — read/update config (geofence,
                                            primary thresholds, secondary weights)
"""
from __future__ import annotations
import json
from pathlib import Path
import yaml
from mcp.server.fastmcp import FastMCP
from .config import CONFIG_DIR, AUSTIN
from .sources import tcad_search
from .filter.scorer import evaluate
from .enrich import skiptrace
from .outreach import planner
from .storage import db
from . import pipeline, profiles

mcp = FastMCP("land-automation")


@mcp.tool()
def land_search(query: str, page_size: int = 25) -> list[dict]:
    """Fulltext search Travis CAD by street name or owner. Returns top results."""
    return tcad_search.search(query, page_size=page_size)


@mcp.tool()
def land_lookup(address: str) -> dict | None:
    """Look up a full address, return the enriched lead (with year_built,
    last_sale_date, condition, lot_sqft, etc.)."""
    num, street = tcad_search.split_address(address)
    return tcad_search.lookup_full(num, street)


@mcp.tool()
def land_score(address: str) -> dict:
    """Lookup + run primary filter + secondary score."""
    lead = land_lookup(address)
    if not lead:
        return {"error": "not_found", "address": address}
    return evaluate(lead)


@mcp.tool()
def land_skiptrace(name: str, city: str = "Austin", state: str = "TX") -> dict:
    """Free-tier phone discovery (cross-validated across 3 sources)."""
    return skiptrace.trace(name, city, state)


@mcp.tool()
def land_outreach(address: str) -> dict:
    """Generate 4-channel outreach plan for the lead at this address."""
    lead = land_lookup(address)
    if not lead:
        return {"error": "not_found"}
    return planner.plan(evaluate(lead))


@mcp.tool()
def land_run(limit: int = 5000, top: int = 25, do_skiptrace: bool = True) -> dict:
    """Run the full pipeline once: discover → score → enrich → outreach. Writes
    profiles to data/profiles/."""
    return pipeline.run(limit_parcels=limit, top_n_outreach=top, do_skiptrace=do_skiptrace)


@mcp.tool()
def land_top(n: int = 25) -> list[dict]:
    """Top-N qualified leads from the local SQLite store."""
    return db.top(n)


@mcp.tool()
def land_validate() -> dict:
    """Run the private validation gate (must hit ≥1)."""
    import subprocess, sys
    proj = Path(__file__).resolve().parents[2]
    p = subprocess.run([sys.executable, str(proj / "tests/qa_validation.py")], capture_output=True, text=True)
    return {"exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr}


@mcp.tool()
def land_config_get() -> dict:
    """Return the current Austin config (geofence, primary, secondary weights)."""
    return AUSTIN


@mcp.tool()
def land_config_set(updates: dict) -> dict:
    """Deep-merge an updates dict into config/austin.yaml. Returns the merged
    config. Use this to tune scoring without editing files."""
    cur = yaml.safe_load((CONFIG_DIR / "austin.yaml").read_text())

    def merge(a: dict, b: dict) -> dict:
        out = dict(a)
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k] = merge(out[k], v)
            else:
                out[k] = v
        return out

    new = merge(cur, updates)
    (CONFIG_DIR / "austin.yaml").write_text(yaml.safe_dump(new, sort_keys=False))
    return new


@mcp.tool()
def land_render_profile(address: str) -> str:
    """Render a single lead profile as markdown (with outreach plan)."""
    lead = land_lookup(address)
    if not lead:
        return f"# Not found: {address}"
    scored = evaluate(lead)
    plan = planner.plan(scored)
    return profiles.render(scored, plan)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
