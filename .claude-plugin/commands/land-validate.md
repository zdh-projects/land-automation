---
description: Run the private validation gate (must hit ≥1 known-good tear-down).
allowed-tools: mcp__land__land_validate
---

Call `land_validate` and report the result: total holdout count, found count, and primary hits. If hits ≥ 1 say PASS; otherwise say FAIL and show which addresses missed and why.
