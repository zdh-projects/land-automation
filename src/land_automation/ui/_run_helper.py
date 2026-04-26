"""Pipeline run helper that streams progress to data/run_progress.json so the
Streamlit UI can show a live progress bar.

Invoked by the UI; not a public CLI.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from land_automation.config import DATA_DIR
from land_automation.sources import tcad
from land_automation.filter.scorer import evaluate
from land_automation.enrich import skiptrace
from land_automation.outreach import planner
from land_automation.storage import db
from land_automation import pipeline, profiles

PROG = DATA_DIR / "run_progress.json"


def write(d: dict) -> None:
    PROG.parent.mkdir(parents=True, exist_ok=True)
    PROG.write_text(json.dumps(d, default=str))


def main():
    limit = int(sys.argv[1])
    top_n = int(sys.argv[2])
    do_skip = sys.argv[3] == "1"

    write({"pct": 0.02, "msg": "fetching parcels…", "fetched": 0,
           "qualified": 0, "outreach_built": 0, "done": False})

    parcels = tcad.fetch()[:limit]
    write({"pct": 0.10, "msg": f"fetched {len(parcels)} parcels — scoring…",
           "fetched": len(parcels), "qualified": 0, "outreach_built": 0, "done": False})

    qualified = []
    for i, p in enumerate(parcels):
        try:
            p = pipeline.enrich(p)
            scored = evaluate(p)
            db.upsert(scored)
            if scored["passes_primary"]:
                qualified.append(scored)
        except Exception:
            pass
        if i % 25 == 0:
            write({"pct": 0.10 + 0.50 * (i / max(len(parcels), 1)),
                   "msg": f"scoring {i}/{len(parcels)}",
                   "fetched": len(parcels), "qualified": len(qualified),
                   "outreach_built": 0, "done": False})

    qualified.sort(key=lambda x: x.get("score", 0), reverse=True)
    write({"pct": 0.65, "msg": f"qualified {len(qualified)} — building outreach…",
           "fetched": len(parcels), "qualified": len(qualified),
           "outreach_built": 0, "done": False})

    built = 0
    for j, lead in enumerate(qualified[:top_n]):
        if do_skip and lead.get("owner_name"):
            try:
                lead["skiptrace"] = skiptrace.trace(lead["owner_name"])
            except Exception as e:
                lead["skiptrace"] = {"error": str(e)}
        try:
            plan = planner.plan(lead)
        except Exception as e:
            plan = {"error": str(e)}
        profiles.write(lead, plan)
        built += 1
        write({"pct": 0.65 + 0.34 * (j + 1) / max(top_n, 1),
               "msg": f"outreach {j+1}/{min(top_n, len(qualified))}",
               "fetched": len(parcels), "qualified": len(qualified),
               "outreach_built": built, "done": False})

    write({"pct": 1.0, "msg": "done",
           "fetched": len(parcels), "qualified": len(qualified),
           "outreach_built": built, "done": True})


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        write({"pct": 1.0, "msg": f"ERROR: {e}", "done": True})
        raise
