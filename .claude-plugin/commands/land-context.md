---
description: Improve the system with new context — drop addresses, notes, or rules in plain English.
argument-hint: <what you know>
allowed-tools: Read, Edit, Write, mcp__land__land_config_set
---

The user is feeding the system new context: $ARGUMENTS.

Decide what type of context this is and persist it appropriately:

1. **A new known-good comp** (e.g. "we bought 4429 Banister") → append to `config/seeds.yaml` under `seeds:`. Re-run `/land-validate` to confirm it shows as a hit.
2. **A scoring rule** (e.g. "always reject anything with a pool", "weight corner lots higher") → use `land_config_set` to update weights or primary filters; if no field exists, ask the user before adding one.
3. **A neighborhood note** (e.g. "Rosedale lots above $2M never trade") → append to `config/notes.md` (create if missing). The outreach planner reads this file.
4. **An exclusion** (specific address never to contact) → append to `config/exclusions.yaml` under `addresses:`.

Always echo back exactly what you persisted, in one sentence.
