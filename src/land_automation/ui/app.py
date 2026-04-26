"""Streamlit dashboard.

Tabs (in order):
  Welcome  — what this is + setup status + tutorial
  Leads    — auto-refreshing leaderboard
  Find     — single-address lookup, primary check, score, skip-trace, outreach
  Tune     — weight sliders + thresholds + geofence radius
  Context  — drop notes, comps, exclusions
  Run      — kick off a pipeline pass with live progress
"""
from __future__ import annotations
import json, os, shutil, subprocess, sys, time
from pathlib import Path
import yaml
import pandas as pd
import streamlit as st

from land_automation.config import AUSTIN, CONFIG_DIR, DATA_DIR, SEEDS, env
from land_automation.sources import tcad_search
from land_automation.filter.scorer import evaluate
from land_automation.enrich import skiptrace
from land_automation.outreach import planner
from land_automation.storage import db
from land_automation import profiles, pipeline

st.set_page_config(page_title="Land Automation", page_icon="🏘️", layout="wide")
st.markdown(
    """
    <style>
      div.block-container{padding-top:1rem}
      .stTabs [data-baseweb="tab-list"]{gap:8px}
      .pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;margin-right:6px}
      .ok{background:#dcfce7;color:#166534}
      .bad{background:#fee2e2;color:#991b1b}
      .warn{background:#fef3c7;color:#92400e}
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("🏘️ Land Automation — Austin")

PROGRESS_FILE = DATA_DIR / "run_progress.json"


def _check_status() -> dict:
    """Lightweight status checks, all under ~1s."""
    out = {}
    out["python"] = sys.version.split()[0]
    out["streamlit"] = st.__version__
    out["openrouter_key"] = bool(env("OPENROUTER_API_KEY"))
    out["anthropic_key"] = bool(env("ANTHROPIC_API_KEY"))
    out["playwright"] = shutil.which("chromium") is not None or (Path.home() / "Library/Caches/ms-playwright").exists()
    out["seeds_count"] = len(SEEDS)
    try:
        out["leads_in_db"] = len(db.top(10000))
    except Exception:
        out["leads_in_db"] = 0
    out["profiles_written"] = len(list((DATA_DIR / "profiles").glob("*.md")))
    # Quick TCAD reachability check (cached lookup, near-zero cost on second run)
    try:
        r = tcad_search.lookup_by_address("1107", "Travis Heights Blvd")
        out["tcad_reachable"] = bool(r)
    except Exception:
        out["tcad_reachable"] = False
    return out


def _pill(ok: bool, label: str) -> str:
    return f'<span class="pill {"ok" if ok else "bad"}">{"✓" if ok else "✗"} {label}</span>'


tabs = st.tabs(["👋 Welcome", "Leads", "Find", "Tune", "Context", "Run"])

# ───────────────────────── Welcome / setup / tutorial ──────────────────────
with tabs[0]:
    left, right = st.columns([3, 2])
    with left:
        st.subheader("What this is")
        st.markdown(
            "Find Austin tear-down candidates → score them against your checklist → "
            "look up the owner → write outreach you can send. "
            "Live data: Travis CAD (Prodigy), Austin Open Data, FEMA flood, OpenCorporates."
        )

        st.subheader("Setup status")
        s = _check_status()
        st.markdown(
            _pill(True, f"Python {s['python']}")
            + _pill(s["playwright"], "Playwright")
            + _pill(s["tcad_reachable"], "Travis CAD reachable")
            + _pill(s["openrouter_key"] or s["anthropic_key"], "LLM key (outreach)"),
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("Seed comps", s["seeds_count"])
        c2.metric("Leads in DB", s["leads_in_db"])
        c3.metric("Profiles written", s["profiles_written"])

        if not (s["openrouter_key"] or s["anthropic_key"]):
            st.warning(
                "No LLM key found. Outreach will use a template fallback. "
                "Add `OPENROUTER_API_KEY` to `.env` or `~/zoe/.env` to get personalized copy."
            )

        st.subheader("Tutorial")
        st.markdown(
            """
            **3-step starter:**

            1. **Find one** — go to **Find** tab, paste an Austin address, hit *Look up*. You'll see PASS/FAIL, the score, and (if you tick the boxes) skip-trace + outreach.
            2. **Run a batch** — go to **Run** tab. Start with `parcels=200`, `top=5`. The bar fills live as the pipeline runs.
            3. **Browse** — go to **Leads** tab. The list auto-refreshes every 3 seconds during a run.

            **Make it smarter:**

            - **Tune** tab → sliders for every primary threshold and secondary weight. Save to apply immediately.
            - **Context** tab → drop comps, neighborhood notes, or addresses to never contact.
            - In Claude Code: `/land-tune <plain English>` and `/land-context <plain English>` do the same thing in chat.

            **Important guardrails:**

            - The tool **never sends** outreach. It only generates copy + cadence. You decide what to send.
            - Skip-trace uses free public sources by default. No paid charges unless you wire a paid key.
            - DNC/TCPA flags are added to leads but the tool will not silently drop anyone — you choose.
            """
        )
    with right:
        st.subheader("Glossary")
        st.markdown(
            """
            - **TCAD** — Travis Central Appraisal District. Source of parcel + value data.
            - **Prodigy** — *True Prodigy CAD*, the SaaS that powers Travis CAD's public property
              search at `travis.prodigycad.com`. We call its public JSON API directly:
              `auth/token` → `searchfulltext` for discovery → per-property `improvement`,
              `land`, `general`, `deeds` endpoints for the rich data (year built, condition,
              lot sqft, sale history). That's what "Prodigy detail" means in this app.
            - **Primary filter** — the must-meet checklist (zoning, year built, lot, etc.).
            - **Secondary score** — weighted motivation/upside signals (probate, absentee, code
              violations, etc.) — 0–100.
            - **Skip-trace** — free-tier phone discovery via TruePeopleSearch / FastPeopleSearch /
              ThatsThem with cross-validation.
            - **Cadence** — the 7-step mail/SMS/call/email sequence the planner outputs.
            """
        )
        st.subheader("Troubleshooting")
        st.markdown(
            """
            - *Nothing returns from a lookup* — confirm the address spelling and try just the street name in the **Find** tab.
            - *Validation gate fails* — open a terminal in the project dir and run `python tests/qa_validation.py` for the verbose output.
            - *Pipeline run hangs* — skip-trace can be slow on cold cache; uncheck **Skip-trace** in **Run** for the first pass.
            """
        )

# ───────────────────────── Leads (auto-refresh) ────────────────────────────
@st.fragment(run_every="3s")
def leads_panel():
    leads = db.top(500)
    if not leads:
        st.info("No leads yet. Use **Run** or **Find** to start.")
        return
    rows = [{
        "Score": L.get("score", 0),
        "Address": L.get("situs_addr"),
        "Zip": L.get("situs_zip"),
        "Owner": L.get("owner_name"),
        "Land $": L.get("land_value"),
        "Imp $": L.get("improvement_value"),
        "Year": L.get("year_built"),
        "Acres": L.get("lot_acres"),
        "Reasons": ", ".join((L.get("score_reasons") or {}).keys()),
    } for L in leads]
    df = pd.DataFrame(rows)
    c1, c2 = st.columns([2, 1])
    with c1:
        zfilter = st.multiselect("Zip", sorted([z for z in df["Zip"].dropna().unique()]), key="zip_f")
    with c2:
        min_score = st.slider("Min score", 0, 100, 0, key="min_score_f")
    if zfilter:
        df = df[df["Zip"].isin(zfilter)]
    df = df[df["Score"] >= min_score].sort_values("Score", ascending=False)
    st.caption(f"{len(df)} leads · auto-refreshing every 3s")
    st.dataframe(df, width="stretch", hide_index=True)


with tabs[1]:
    st.subheader("Top qualified leads")
    leads_panel()
    st.divider()
    sel = st.text_input("Open profile for address (paste from table)")
    if sel:
        num, street = tcad_search.split_address(sel)
        lead = tcad_search.lookup_full(num, street)
        if lead:
            scored = evaluate(lead)
            plan = planner.plan(scored)
            st.markdown(profiles.render(scored, plan))

# ───────────────────────── Find ────────────────────────────────────────────
with tabs[2]:
    st.subheader("Single-address lookup")
    addr = st.text_input("Address (e.g. 1107 Travis Heights Blvd)")
    cols = st.columns(3)
    with cols[0]:
        do_st = st.checkbox("Skip-trace owner", value=False)
    with cols[1]:
        do_plan = st.checkbox("Generate outreach plan", value=False)
    if st.button("Look up", type="primary") and addr:
        with st.spinner("Querying Travis CAD…"):
            num, street = tcad_search.split_address(addr)
            lead = tcad_search.lookup_full(num, street)
        if not lead:
            st.error("No match in Travis CAD.")
        else:
            scored = evaluate(lead)
            ok = scored["passes_primary"]
            (st.success if ok else st.warning)(
                f"PASS · score {scored['score']}/100" if ok else f"Fails primary: {', '.join(scored['primary_fails']) or 'unknown'}"
            )
            c1, c2, c3 = st.columns(3)
            c1.metric("Land", f"${(lead.get('land_value') or 0):,.0f}")
            c2.metric("Improvement", f"${(lead.get('improvement_value') or 0):,.0f}")
            c3.metric("Year built", lead.get("year_built") or "—")
            st.json({k: lead.get(k) for k in ["situs_addr","owner_name","owner_addr","zoning","lot_acres","condition","last_sale_date"]})
            if do_st and lead.get("owner_name"):
                with st.spinner("Skip-tracing (free sources)…"):
                    sk = skiptrace.trace(lead["owner_name"])
                st.write("**Skip-trace:**", sk)
            if do_plan:
                with st.spinner("Generating outreach plan…"):
                    plan = planner.plan(scored)
                st.markdown(profiles.render(scored, plan))

# ───────────────────────── Tune ────────────────────────────────────────────
with tabs[3]:
    st.subheader("Tune the scorer")
    cur = yaml.safe_load((CONFIG_DIR / "austin.yaml").read_text())
    g = cur["geofence"]
    g["radius_miles"] = st.slider("Geofence radius (mi)", 1.0, 12.0, float(g["radius_miles"]))
    P = cur["primary"]
    P["year_built_max"] = st.slider("Year built MAX (older OK)", 1900, 2010, int(P["year_built_max"]))
    P["land_value_max_usd"] = st.number_input("Max land value ($)", value=int(P["land_value_max_usd"]), step=50000)
    P["improvement_to_land_ratio_max"] = st.slider("Imp / Land ratio MAX", 0.05, 1.50, float(P["improvement_to_land_ratio_max"]))
    P["years_owned_min"] = st.slider("Years owned MIN", 0, 30, int(P["years_owned_min"]))
    P["lot_size_sqft_min"] = st.number_input("Lot size MIN (sqft)", value=int(P["lot_size_sqft_min"]), step=250)
    st.markdown("### Secondary weights")
    W = cur["secondary_weights"]
    new_W = {}
    cols = st.columns(2)
    for i, k in enumerate(W.keys()):
        with cols[i % 2]:
            new_W[k] = st.slider(k, 0, 25, int(W[k]))
    cur["secondary_weights"] = new_W
    if st.button("Save config", type="primary"):
        (CONFIG_DIR / "austin.yaml").write_text(yaml.safe_dump(cur, sort_keys=False))
        st.success("Saved. New runs will use these weights immediately.")

# ───────────────────────── Context ────────────────────────────────────────
with tabs[4]:
    st.subheader("Feed the system new context")
    sub = st.tabs(["Known-good comps", "Notes", "Exclusions"])
    with sub[0]:
        st.write("Append addresses you've actually bought (used for backtesting).")
        a = st.text_input("Address")
        z = st.text_input("Zip", "78704")
        if st.button("Add comp") and a:
            seeds = yaml.safe_load((CONFIG_DIR / "seeds.yaml").read_text())
            seeds["seeds"].append({"addr": a, "zip": z, "area": ""})
            (CONFIG_DIR / "seeds.yaml").write_text(yaml.safe_dump(seeds, sort_keys=False))
            st.success(f"Added {a} to seeds.")
        st.code("\n".join(s["addr"] for s in SEEDS))
    with sub[1]:
        st.write("Free-form notes the outreach planner will read (neighborhood quirks, owner preferences, do/don'ts).")
        notes_path = CONFIG_DIR / "notes.md"
        cur_notes = notes_path.read_text() if notes_path.exists() else ""
        new_notes = st.text_area("notes.md", cur_notes, height=240)
        if st.button("Save notes"):
            notes_path.write_text(new_notes)
            st.success("Saved.")
    with sub[2]:
        st.write("Addresses to never contact.")
        ex_path = CONFIG_DIR / "exclusions.yaml"
        ex = yaml.safe_load(ex_path.read_text()) if ex_path.exists() else {"addresses": []}
        addr_x = st.text_input("Exclude address")
        if st.button("Add exclusion") and addr_x:
            ex.setdefault("addresses", []).append(addr_x)
            ex_path.write_text(yaml.safe_dump(ex, sort_keys=False))
            st.success("Added.")
        st.code("\n".join(ex.get("addresses", [])))

# ───────────────────────── Run (live progress) ────────────────────────────
def _write_progress(d: dict) -> None:
    PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
    PROGRESS_FILE.write_text(json.dumps(d, default=str))


def _read_progress() -> dict:
    if not PROGRESS_FILE.exists():
        return {}
    try:
        return json.loads(PROGRESS_FILE.read_text())
    except Exception:
        return {}


@st.fragment(run_every="2s")
def run_progress_panel():
    p = _read_progress()
    if not p:
        st.info("No active run.")
        return
    pct = float(p.get("pct", 0))
    st.progress(pct, text=p.get("msg", ""))
    c1, c2, c3 = st.columns(3)
    c1.metric("Fetched", p.get("fetched", 0))
    c2.metric("Qualified", p.get("qualified", 0))
    c3.metric("Outreach built", p.get("outreach_built", 0))
    if p.get("done"):
        st.success(f"Done. {p.get('qualified', 0)} qualified leads, {p.get('outreach_built', 0)} outreach plans.")


with tabs[5]:
    st.subheader("Run the pipeline")
    limit = st.slider("Parcel limit", 100, 5000, 500, 100)
    top_n = st.slider("Outreach plans for top N", 5, 50, 10)
    do_skip = st.checkbox("Skip-trace top leads", value=True)
    if st.button("Run", type="primary"):
        _write_progress({"pct": 0.01, "msg": "starting…", "done": False})
        proj = Path(__file__).resolve().parents[3]
        # Run in a detached subprocess so the UI stays responsive and the
        # progress fragment can poll the JSON file.
        py = proj / ".venv" / "bin" / "python"
        helper = proj / "src" / "land_automation" / "ui" / "_run_helper.py"
        subprocess.Popen(
            [str(py), str(helper), str(limit), str(top_n), "1" if do_skip else "0"],
            cwd=str(proj),
            stdout=open(proj / "data" / "run.log", "a"),
            stderr=subprocess.STDOUT,
        )
        st.toast("Pipeline started — watch the progress below.")
    run_progress_panel()
