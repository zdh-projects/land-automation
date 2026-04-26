---
description: One-command setup — install dependencies, Playwright, and verify the validation gate.
allowed-tools: Bash
---

Run the setup script in the plugin root and report status.

Steps:

1. `cd "$CLAUDE_PLUGIN_ROOT" && bash scripts/setup.sh`
2. After it finishes, summarize: deps installed, Playwright installed, and the QA gate result.
3. If anything failed, surface the exact line.

Tell the user how to launch the UI next: `/land-ui`.
