---
description: Run the full pipeline — discover, score, enrich, and generate outreach for top leads.
argument-hint: [limit] [top]
allowed-tools: mcp__land__land_run, mcp__land__land_top
---

Run `land_run` with sensible defaults (`limit=2000`, `top=10`) unless the user passed numbers in $ARGUMENTS.

Then call `land_top` with `n=10` and present the leads as a clean table:

| Score | Address | Owner | Land Value | Year Built |

Mention that per-lead profiles were written to `data/profiles/` and the user can open the UI with `/land-ui` to browse them.
