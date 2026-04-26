"""PRIVATE validation gate. Reads tests/validation/_holdout.yaml and asserts
the system identifies at least one tear-down candidate from the holdout list.

A "hit" = the parcel is fetchable AND passes primary filter.
"""
from __future__ import annotations
import sys, yaml
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from land_automation.sources import tcad_search
from land_automation.filter.scorer import evaluate


def lookup(addr: str, zip_code: str) -> dict | None:
    num, street = tcad_search.split_address(addr)
    return tcad_search.lookup_full(num, street)


def main() -> int:
    holdout = yaml.safe_load((ROOT / "tests/validation/_holdout.yaml").read_text())["holdout"]
    hits = 0
    found = 0
    detail = []
    for h in holdout:
        p = lookup(h["addr"], h["zip"])
        if not p:
            detail.append((h["addr"], "NOT_FOUND", 0, []))
            continue
        found += 1
        scored = evaluate(p)  # primary filters use TCAD API data only — fast path for QA
        ok = scored.get("passes_primary", False)
        if ok:
            hits += 1
        detail.append((h["addr"], "HIT" if ok else "MISS", scored.get("score", 0), scored.get("primary_fails", [])))

    print(f"holdout={len(holdout)}  found={found}  primary_hits={hits}")
    for d in detail:
        print(f"  {d[0]:<32} {d[1]:<10} score={d[2]:<3}  fails={','.join(d[3])}")

    return 0 if hits >= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
