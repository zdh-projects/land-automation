# Quickstart for non-technical coworkers

## What is this
A tool that finds Austin tear-down candidates, looks up the owners, and writes outreach copy for you. Built into Claude Code so you can run it by chatting.

## 1. Install (5 min, one time)

In a terminal:

```bash
git clone https://github.com/zdh-projects/land-automation ~/land-automation
cd ~/land-automation
bash scripts/setup.sh
```

That installs everything and runs a validation check.

## 2. Open Claude Code in this folder

```bash
cd ~/land-automation
claude code
```

You'll see new commands available. Start with:

```
/land-setup        # confirm you're set up
/land-find 1107 Travis Heights Blvd
/land-ui           # opens the dashboard at localhost:8501
```

## 3. Day-to-day flow

| You want to… | Type this |
|---|---|
| Look up a single address | `/land-find <address>` |
| Find a batch of new leads | `/land-run` |
| Browse leads in a UI | `/land-ui` |
| Adjust scoring rules | `/land-tune <plain English>` |
| Add a comp / note / exclusion | `/land-context <plain English>` |
| Verify scoring still works | `/land-validate` |

## 4. Make it smarter

The tool gets better as you feed it context. Easiest path:

- **In the UI** (`/land-ui`) → **Context** tab → drop notes, comps, exclusions.
- **In chat** → `/land-context we just bought 1234 Main St, add it as a known-good comp` — Claude will append it to the seeds list and re-validate.

## 5. Outreach

The tool **never sends** anything on its own. It writes the letter, SMS, voicemail, call script, and email + a 7-step cadence. You decide what to send and when.

## Where things live

- `config/austin.yaml` — your scoring rules (the UI **Tune** tab edits this)
- `config/seeds.yaml` — known-good comps (used to backtest scoring)
- `config/notes.md` — free-text notes the outreach planner reads
- `config/exclusions.yaml` — addresses to never contact
- `data/leads.db` — SQLite store of every lead you've evaluated
- `data/profiles/` — per-lead markdown profiles ready to print

## Trouble?

In Claude Code:
```
/land-validate
```
If it fails, ask Claude what's wrong. The error message has the answer.
