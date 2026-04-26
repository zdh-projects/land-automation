---
description: Tune the scoring config (geofence, primary thresholds, secondary weights) in plain English.
argument-hint: <what to change in plain english>
allowed-tools: mcp__land__land_config_get, mcp__land__land_config_set
---

The user wants to tune the scorer. Their request: $ARGUMENTS.

1. Call `land_config_get` to see the current config.
2. Translate the user's plain-English request into a partial dict and call `land_config_set(updates=...)`. Examples:
   - "expand the area to 8 miles" → `{"geofence":{"radius_miles":8}}`
   - "weight probate higher, drop alley access" → `{"secondary_weights":{"probate_inherited":18,"alley_access":0}}`
   - "max land value 2M" → `{"primary":{"land_value_max_usd":2000000}}`
3. Echo what you changed in one sentence.
4. Recommend running `/land-validate` to confirm the gate still passes after big changes.
