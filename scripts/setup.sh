#!/usr/bin/env bash
# One-command setup. Re-runnable, idempotent.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\033[1;36m▸ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✓ %s\033[0m\n' "$*"; }

# 1. Python env
if ! command -v uv >/dev/null 2>&1; then
  warn "uv not found — installing via Homebrew (or https://astral.sh/uv)"
  if command -v brew >/dev/null 2>&1; then
    brew install uv
  else
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi
say "creating virtualenv"
uv venv --python 3.11 .venv >/dev/null
# shellcheck disable=SC1091
source .venv/bin/activate
say "installing package + deps"
uv pip install -e . >/dev/null
ok "python deps installed"

# 2. Playwright Chromium
say "installing Playwright Chromium (one-time)"
python -m playwright install chromium >/dev/null
ok "Playwright ready"

# 3. .env scaffold
if [ ! -f .env ]; then
  cp .env.example .env
  ok ".env created — fill in OPENROUTER_API_KEY for outreach copy (optional)"
fi

# 4. Validation gate
say "running validation gate"
if python tests/qa_validation.py | tee data/last_validation.log | tail -3; then
  ok "validation passed"
else
  warn "validation did not pass; see data/last_validation.log"
fi

cat <<'EOF'

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Next:
  • Launch UI            : .venv/bin/streamlit run src/land_automation/ui/app.py
  • Find one address     : land run --limit 100 --top 5
  • Inside Claude Code   : /land-find 1107 Travis Heights Blvd

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EOF
