---
description: Launch the local Streamlit dashboard at http://localhost:8501.
allowed-tools: Bash
---

1. `cd "$CLAUDE_PLUGIN_ROOT" && nohup .venv/bin/streamlit run src/land_automation/ui/app.py --server.headless true --server.port 8501 > data/ui.log 2>&1 &`
2. Wait 2 seconds, then tell the user the URL: http://localhost:8501
3. Mention they can stop the server with `pkill -f 'streamlit run'`.
