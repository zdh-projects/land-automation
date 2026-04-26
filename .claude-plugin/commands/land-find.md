---
description: Look up a single Austin address — full TCAD record, primary filter result, and tear-down score.
argument-hint: <full street address>
allowed-tools: mcp__land__land_score, mcp__land__land_render_profile
---

Use the `land_score` MCP tool with the user's address: $ARGUMENTS.

Then summarize for the user in plain English:

- Whether it passes the primary filter (and which gates it failed if not)
- Tear-down score 0–100 with the matching signals
- Owner name + mailing
- Land/improvement values, year built, lot size

If it passes primary, also offer to render the full Austin Land Acquisition Checklist via `land_render_profile`.

Be concise — bullet points, not paragraphs.
