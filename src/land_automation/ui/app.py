"""Streamlit dashboard.

Tabs (in order):
  Welcome       — what this is + setup status + tutorial
  Workbench     — batch ZIP run, filter, select, skip-trace, outreach, export
  Find          — single-address lookup, primary check, score, skip-trace, outreach
  Tune          — weight sliders + thresholds + geofence radius
  Training Data — drop notes, comps, exclusions
  Run           — kick off a full pipeline pass with live progress
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml
from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx

from land_automation import pipeline, profiles
from land_automation.config import AUSTIN, CONFIG_DIR, DATA_DIR, SEEDS, env
from land_automation.enrich import skiptrace
from land_automation.filter.scorer import evaluate
from land_automation.outreach import planner
from land_automation.sources import tcad_search
from land_automation.storage import db
from land_automation.utils import health

st.set_page_config(page_title="Land Automation", layout="wide")
st.markdown(
    """
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
    <style>
      :root {
        --bg: #FFFFFF;
        --bg-subtle: #F4F5F8;
        --bg-muted: #FAFBFC;
        --border: #E5E5E5;
        --text: #1A1B1E;
        --text-muted: #6B7280;
        --text-subtle: #9CA3AF;
        --accent: #5E6AD2;
        --accent-hover: #4F5AC2;
        --accent-soft: #EEF0FB;
        --success: #1F8B4C;
        --warning: #C77700;
        --danger: #D1242F;
      }
      html, body, [class*="css"], [data-testid="stAppViewContainer"] {
        font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
      }
      div.block-container {
        padding-top: 1rem;
      }
      td, th, [data-testid="stMetricValue"], [data-testid="stMetricLabel"], .metric-inline {
        font-feature-settings: "tnum" 1;
        font-variant-numeric: tabular-nums;
      }
      [data-testid="stDataFrame"] * {
        box-shadow: none !important;
      }
      [data-testid="stDataFrame"] [role="row"] {
        border-bottom: 1px solid var(--border);
        background: transparent !important;
      }
      [data-testid="stDataFrame"] [role="columnheader"] {
        border-bottom: 1px solid var(--border);
      }
      [data-testid="stDataFrame"] [role="gridcell"],
      [data-testid="stDataFrame"] [role="columnheader"] {
        border-right: 1px solid var(--border);
      }
      [data-testid="stDataFrame"] [role="gridcell"]:last-child,
      [data-testid="stDataFrame"] [role="columnheader"]:last-child {
        border-right: none;
      }
      [data-testid="stDataFrame"] [data-hovered="true"] {
        background: var(--bg-subtle) !important;
      }
      [data-testid="stDataFrame"] [aria-selected="true"] {
        background: var(--accent-soft) !important;
        box-shadow: inset 2px 0 0 var(--accent) !important;
      }
      .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
        border-bottom: 1px solid var(--border);
      }
      .stTabs [data-baseweb="tab"] {
        background: transparent !important;
        border: none !important;
        border-radius: 0 !important;
        padding: 0 0 10px 0 !important;
        color: var(--text-muted) !important;
      }
      .stTabs [aria-selected="true"] {
        color: var(--text) !important;
        box-shadow: inset 0 -2px 0 var(--accent) !important;
      }
      .stButton > button, .stDownloadButton > button {
        border-radius: 6px !important;
        box-shadow: none !important;
        transition: background-color 100ms ease-out, border-color 100ms ease-out, color 100ms ease-out;
      }
      .stButton > button[kind="primary"] {
        background: var(--accent) !important;
        color: #FFFFFF !important;
        border: 1px solid var(--accent) !important;
      }
      .stButton > button[kind="primary"]:hover {
        background: var(--accent-hover) !important;
        border-color: var(--accent-hover) !important;
      }
      .stButton > button[kind="secondary"],
      .stDownloadButton > button {
        background: transparent !important;
        color: var(--accent) !important;
        border: 1px solid var(--accent) !important;
      }
      .stButton > button[kind="secondary"]:hover,
      .stDownloadButton > button:hover {
        background: var(--bg-subtle) !important;
      }
      .button-link > button {
        background: transparent !important;
        border: none !important;
        color: var(--accent) !important;
        padding-left: 0 !important;
        padding-right: 0 !important;
        text-decoration: none !important;
      }
      .button-link > button:hover {
        text-decoration: underline !important;
      }
      .pill {
        display: inline-flex;
        align-items: center;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 500;
        line-height: 1.3;
      }
      .pill.ok {
        background: #DCFCE7;
        color: var(--success);
      }
      .pill.bad {
        background: #FEE2E2;
        color: var(--danger);
      }
      .pill.warn {
        background: #FEF3C7;
        color: var(--warning);
      }
      .pill.neutral {
        background: var(--bg-subtle);
        color: var(--text-muted);
      }
      .wb-header {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        gap: 16px;
        margin-bottom: 8px;
      }
      .wb-title {
        font-size: 28px;
        font-weight: 600;
        line-height: 1.2;
        color: var(--text);
      }
      .wb-metrics {
        display: flex;
        gap: 16px;
        color: var(--text-muted);
        font-size: 13px;
        line-height: 1.4;
      }
      .detail-grid {
        display: grid;
        grid-template-columns: 220px 1fr;
        gap: 8px 16px;
      }
      .detail-label {
        color: var(--text-muted);
        font-size: 13px;
      }
      .detail-value {
        color: var(--text);
      }
    </style>
    """,
    unsafe_allow_html=True,
)
st.title("Land Automation")

PROGRESS_FILE = DATA_DIR / "run_progress.json"

AUSTIN_ZIPS = [
    "78701", "78702", "78703", "78704", "78705",
    "78721", "78722", "78723", "78724", "78741",
    "78745", "78746", "78751", "78752", "78753",
    "78754", "78756", "78757", "78758", "78759",
]

COL_LABELS = {
    "score": "Score",
    "situs_addr": "Address",
    "situs_zip": "ZIP",
    "owner_name": "Owner",
    "owner_addr": "Owner mailing address",
    "land_value": "Land value",
    "improvement_value": "Building value",
    "total_value": "Total appraised value",
    "year_built": "Year built",
    "lot_acres": "Lot size (acres)",
    "lot_sqft": "Lot size (sq ft)",
    "condition": "Condition",
    "zoning": "Zoning",
    "last_sale_date": "Last sale date",
    "passes_primary": "Passes filter",
    "primary_fails": "Why it failed",
    "score_reasons": "Why it scored",
}

LEAD_DISPLAY_KEYS = [
    "score", "situs_addr", "situs_zip", "owner_name", "owner_addr",
    "land_value", "improvement_value", "total_value",
    "year_built", "lot_acres", "lot_sqft", "condition", "zoning",
    "last_sale_date", "passes_primary", "primary_fails", "score_reasons",
]

WEIGHT_LABELS = {
    "absentee_owner": "Owner doesn't live there",
    "out_of_state_owner": "Owner lives out of state",
    "no_homestead_exemption": "No homestead exemption",
    "owner_age_65": "Owner is 65+",
    "owner_age_70": "Owner is 70+",
    "equity_70_plus": "Owner has 70%+ equity",
    "free_and_clear": "Owns it free and clear (no mortgage)",
    "probate_inherited": "Inherited or in probate",
    "multiple_heirs": "Multiple heirs on title",
    "divorce_filing": "Divorce filing on record",
    "bankruptcy": "Recent bankruptcy",
    "tax_delinquent_or_lien": "Behind on taxes or has a lien",
    "code_violation_any": "Any code violation",
    "code_violation_3plus": "Three or more code violations",
    "vacant_property": "Property looks vacant",
    "no_permits_10y": "No permits pulled in 10+ years",
    "corner_lot": "Corner lot",
    "alley_access": "Has alley access",
    "duplex_triplex_eligible_home": "Lot allows duplex or triplex",
    "rezoning_potential": "Rezoning potential",
    "very_low_historic_purchase_price": "Bought long ago at a low price",
    "long_tenure_20plus": "Owned 20+ years",
    "llc_or_trust_owner": "Owned by an LLC or trust",
}

DETAIL_FIELD_LABELS = {
    "situs_addr": "Address",
    "owner_name": "Owner",
    "owner_addr": "Owner mailing address",
    "zoning": "Zoning",
    "lot_acres": "Lot size (acres)",
    "condition": "Condition",
    "last_sale_date": "Last sale date",
}


def _init_state() -> None:
    st.session_state.setdefault("wb_leads", [])
    st.session_state.setdefault("wb_skiptrace_by_pid", {})
    st.session_state.setdefault("wb_outreach_by_pid", {})
    st.session_state.setdefault("wb_last_run_ts", 0.0)
    st.session_state.setdefault("wb_last_run_count", 0)
    st.session_state.setdefault("wb_selected_zip_source", list(AUSTIN_ZIPS))
    st.session_state.setdefault("wb_table_nonce", 0)


def _fmt_currency(value: object) -> str:
    if value in (None, "", "—"):
        return "—"
    try:
        return f"${int(float(value)):,}"
    except Exception:
        return str(value)


def _fmt_number(value: object, decimals: int = 0) -> str:
    if value in (None, "", "—"):
        return "—"
    try:
        if decimals == 0:
            return f"{int(float(value)):,}"
        return f"{float(value):,.{decimals}f}"
    except Exception:
        return str(value)


def _owner_mailing(lead: dict) -> str:
    parts = [
        str(lead.get("owner_addr") or "").strip(),
        " ".join(
            part for part in [
                str(lead.get("owner_city") or "").strip(),
                str(lead.get("owner_state") or "").strip(),
                str(lead.get("owner_zip") or "").strip(),
            ] if part
        ).strip(),
    ]
    return ", ".join(part for part in parts if part) or "—"


def _phones_text(skiptrace_result: dict | None) -> str:
    if not skiptrace_result:
        return "—"
    phones = skiptrace_result.get("phones") or []
    return ", ".join(phones) if phones else "—"


def _score_reason_text(lead: dict) -> str:
    reasons = lead.get("score_reasons") or {}
    if isinstance(reasons, dict):
        return ", ".join(reasons.keys()) or "—"
    if isinstance(reasons, list):
        return ", ".join(str(r) for r in reasons) or "—"
    return str(reasons or "—")


def _primary_fail_text(lead: dict) -> str:
    fails = lead.get("primary_fails") or []
    if isinstance(fails, list):
        return ", ".join(str(f) for f in fails) or "—"
    return str(fails or "—")


def _lead_to_display_row(lead: dict, lead_index: int) -> dict:
    pid = lead.get("situs_addr") or ""
    skiptrace_result = st.session_state["wb_skiptrace_by_pid"].get(pid)
    outreach_plan = st.session_state["wb_outreach_by_pid"].get(pid)
    confidence = skiptrace_result.get("confidence") if skiptrace_result else None
    return {
        "__wb_idx": lead_index,
        "Score": int(lead.get("score") or 0),
        "Address": lead.get("situs_addr") or "—",
        "ZIP": str(lead.get("situs_zip") or "—"),
        "Owner": lead.get("owner_name") or "—",
        "Owner mailing": _owner_mailing(lead),
        "Land value": lead.get("land_value"),
        "Building value": lead.get("improvement_value"),
        "Year built": lead.get("year_built"),
        "Lot (acres)": lead.get("lot_acres"),
        "Zoning": lead.get("zoning") or "—",
        "Condition": lead.get("condition") or "—",
        "Last sale": lead.get("last_sale_date") or "—",
        "Passes filter": "Passing" if lead.get("passes_primary") else "Failing",
        "Why scored": _score_reason_text(lead),
        "Why failed": _primary_fail_text(lead),
        "Phones": _phones_text(skiptrace_result),
        "Phone confidence": f"{float(confidence):.0%}" if confidence is not None else "—",
        "Has outreach": "Yes" if outreach_plan else "No",
    }


def _workbench_df(leads: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([_lead_to_display_row(lead, idx) for idx, lead in enumerate(leads)])


def _filtered_selected_leads(filtered_df: pd.DataFrame, selected_indices: list[int]) -> list[dict]:
    subset = []
    seen: set[int] = set()
    for row_idx in selected_indices:
        if row_idx < 0 or row_idx >= len(filtered_df):
            continue
        lead_idx = int(filtered_df.iloc[row_idx]["__wb_idx"])
        if lead_idx in seen:
            continue
        seen.add(lead_idx)
        if 0 <= lead_idx < len(st.session_state["wb_leads"]):
            subset.append(st.session_state["wb_leads"][lead_idx])
    return subset


def _table_key() -> str:
    return f"wb_table_{st.session_state['wb_table_nonce']}"


def _selected_rows_from_state() -> list[int]:
    state = st.session_state.get(_table_key())
    if state is None:
        return []
    selection = getattr(state, "selection", None)
    rows = getattr(selection, "rows", None)
    return list(rows or [])


def _lead_count_text(seconds_since: float, count: int) -> str:
    return f"Last run: {int(max(seconds_since, 0))}s ago · {count} leads"


def _apply_workbench_filters(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df

    score_values = df["Score"].dropna().astype(int)
    score_min = int(score_values.min()) if not score_values.empty else 0
    score_max = int(score_values.max()) if not score_values.empty else 100
    year_values = df["Year built"].dropna().astype(int)
    year_min = int(year_values.min()) if not year_values.empty else 1900
    year_max = int(year_values.max()) if not year_values.empty else 2026
    land_values = df["Land value"].dropna().astype(float)
    land_min = int(land_values.min()) if not land_values.empty else 0
    land_max = int(land_values.max()) if not land_values.empty else 0
    zip_options = sorted(str(z) for z in df["ZIP"].dropna().unique() if str(z) != "—")

    row1 = st.columns(3)
    score_range = row1[0].slider(
        "Score",
        min_value=0,
        max_value=100,
        value=(score_min, score_max),
        key="wb_filter_score",
    )
    zip_filter = row1[1].multiselect(
        "ZIP",
        options=zip_options,
        default=zip_options,
        key="wb_filter_zip",
    )
    owner_type = row1[2].selectbox(
        "Owner type",
        ["Any", "Individuals only", "LLC or trust", "Out-of-state"],
        key="wb_filter_owner_type",
    )

    row2 = st.columns(4)
    year_range = row2[0].slider(
        "Year built",
        min_value=year_min,
        max_value=year_max,
        value=(year_min, year_max),
        key="wb_filter_year_built",
    )
    land_range = row2[1].slider(
        "Land value",
        min_value=land_min,
        max_value=max(land_max, land_min),
        value=(land_min, max(land_max, land_min)),
        format="$%d",
        key="wb_filter_land_value",
    )
    passes_filter = row2[2].selectbox(
        "Passes filter",
        ["All", "Only passing", "Only failing"],
        key="wb_filter_passes",
    )
    has_phones = row2[3].selectbox(
        "Has phones",
        ["All", "With phones", "Without phones"],
        key="wb_filter_phones",
    )

    filtered = df[
        df["Score"].between(score_range[0], score_range[1], inclusive="both")
        & df["Year built"].fillna(year_range[0]).between(year_range[0], year_range[1], inclusive="both")
        & df["Land value"].fillna(land_range[0]).between(land_range[0], land_range[1], inclusive="both")
    ].copy()

    if zip_filter:
        filtered = filtered[filtered["ZIP"].isin(zip_filter)]
    if owner_type == "Individuals only":
        filtered = filtered[
            filtered["__wb_idx"].map(lambda idx: not bool(st.session_state["wb_leads"][int(idx)].get("is_entity")))
        ]
    elif owner_type == "LLC or trust":
        filtered = filtered[
            filtered["__wb_idx"].map(lambda idx: bool(st.session_state["wb_leads"][int(idx)].get("is_entity")))
        ]
    elif owner_type == "Out-of-state":
        filtered = filtered[
            filtered["__wb_idx"].map(lambda idx: bool(st.session_state["wb_leads"][int(idx)].get("out_of_state_owner")))
        ]

    if passes_filter == "Only passing":
        filtered = filtered[filtered["Passes filter"] == "Passing"]
    elif passes_filter == "Only failing":
        filtered = filtered[filtered["Passes filter"] == "Failing"]

    if has_phones == "With phones":
        filtered = filtered[filtered["Phones"] != "—"]
    elif has_phones == "Without phones":
        filtered = filtered[filtered["Phones"] == "—"]

    return filtered.reset_index(drop=True)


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
    try:
        tok = tcad_search._token()
        out["tcad_reachable"] = bool(tok)
    except Exception:
        out["tcad_reachable"] = False
    return out


def _pill(ok: bool, label: str, variant: str | None = None) -> str:
    klass = variant or ("ok" if ok else "bad")
    status = "OK" if ok else "Fail"
    return f'<span class="pill {klass}">{status} · {label}</span>'


def _render_workbench() -> None:
    wb_leads = st.session_state["wb_leads"]
    loaded_count = len(wb_leads)
    passing_count = sum(1 for lead in wb_leads if lead.get("passes_primary"))

    if loaded_count:
        base_df = _workbench_df(wb_leads)
    else:
        base_df = pd.DataFrame(columns=[
            "__wb_idx", "Score", "Address", "ZIP", "Owner", "Owner mailing", "Land value",
            "Building value", "Year built", "Lot (acres)", "Zoning", "Condition", "Last sale",
            "Passes filter", "Why scored", "Why failed", "Phones", "Phone confidence", "Has outreach",
        ])

    selected_indices = _selected_rows_from_state()
    filtered_df = _apply_workbench_filters(base_df) if loaded_count else base_df.copy()
    selected_leads = _filtered_selected_leads(filtered_df, selected_indices)

    st.markdown(
        (
            '<div class="wb-header">'
            '<div class="wb-title">Workbench</div>'
            '<div class="wb-metrics">'
            f'<span class="metric-inline">Loaded: {loaded_count}</span>'
            f'<span class="metric-inline">Passing filter: {passing_count}</span>'
            f'<span class="metric-inline">Selected: {len(selected_leads)}</span>'
            "</div></div>"
        ),
        unsafe_allow_html=True,
    )

    source_left, source_right = st.columns([2, 1], gap="large")
    with source_left:
        selected_zips = st.multiselect(
            "ZIP",
            options=AUSTIN_ZIPS,
            default=st.session_state["wb_selected_zip_source"],
            key="wb_zip_source_multiselect",
        )
        extra_zip = st.text_input("Add ZIP", key="wb_zip_source_add")
        if extra_zip:
            z = extra_zip.strip()
            if z and z not in selected_zips:
                selected_zips = selected_zips + [z]
        parcel_limit = st.slider("Parcel limit", 100, 5000, 500, 100, key="wb_zip_source_limit")
        st.session_state["wb_selected_zip_source"] = selected_zips
    with source_right:
        run_clicked = st.button("Run by ZIP", type="primary", use_container_width=True, key="wb_run_zip")
        if st.session_state["wb_last_run_ts"]:
            st.caption(
                _lead_count_text(time.time() - float(st.session_state["wb_last_run_ts"]), int(st.session_state["wb_last_run_count"]))
            )
        if run_clicked:
            if not selected_zips:
                st.warning("Select at least one ZIP code.")
            else:
                with st.spinner(f"Fetching and scoring parcels for {len(selected_zips)} ZIP(s)…"):
                    zip_results = pipeline.run_for_zip(zips=selected_zips, limit=parcel_limit)
                st.session_state["wb_leads"] = zip_results
                st.session_state["wb_last_run_ts"] = time.time()
                st.session_state["wb_last_run_count"] = len(zip_results)
                st.session_state["wb_table_nonce"] += 1
                st.rerun()

    toolbar = st.columns([1.35, 1.45, 1.15, 0.8], gap="small")
    filtered_count = len(filtered_df)
    selection_count = len(selected_leads)
    can_act_on_selection = selection_count > 0
    can_export = filtered_count > 0

    with toolbar[0]:
        run_skiptrace = st.button(
            f"Skip-trace selected ({selection_count})",
            type="primary",
            disabled=not can_act_on_selection,
            use_container_width=True,
            key="wb_skiptrace_selected",
        )
    with toolbar[1]:
        run_outreach = st.button(
            f"Generate outreach for selected ({selection_count})",
            disabled=not can_act_on_selection,
            use_container_width=True,
            key="wb_generate_outreach",
        )
    with toolbar[2]:
        export_df = filtered_df.drop(columns="__wb_idx", errors="ignore")
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Export filtered as CSV",
            data=csv_bytes,
            file_name="workbench_filtered_leads.csv",
            mime="text/csv",
            disabled=not can_export,
            use_container_width=True,
            key="wb_export_filtered",
        )
    with toolbar[3]:
        st.markdown('<div class="button-link">', unsafe_allow_html=True)
        clear_selection = st.button(
            f"Clear selection ({selection_count})",
            disabled=not can_act_on_selection,
            use_container_width=True,
            key="wb_clear_selection",
        )
        st.markdown("</div>", unsafe_allow_html=True)

    if run_skiptrace:
        with st.spinner(f"Skip-tracing {selection_count} lead(s)…"):
            results = skiptrace.batch_trace(selected_leads)
        for result in results:
            pid = result.get("address")
            if pid:
                st.session_state["wb_skiptrace_by_pid"][pid] = result
        st.rerun()

    if run_outreach:
        with st.spinner(f"Generating outreach for {selection_count} lead(s)…"):
            for lead in selected_leads:
                pid = lead.get("situs_addr")
                if pid:
                    st.session_state["wb_outreach_by_pid"][pid] = planner.plan(lead)
        st.rerun()

    if clear_selection:
        st.session_state["wb_table_nonce"] += 1
        st.rerun()

    if filtered_count == 0:
        st.info("No leads match the current filters.")
        return

    display_df = filtered_df.drop(columns="__wb_idx")
    table_state = st.dataframe(
        display_df,
        key=_table_key(),
        on_select="rerun",
        selection_mode="multi-row",
        use_container_width=True,
        hide_index=True,
        height=600,
        column_config={
            "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, width="medium"),
            "Address": st.column_config.TextColumn("Address", width="medium"),
            "ZIP": st.column_config.TextColumn("ZIP", width="small"),
            "Owner": st.column_config.TextColumn("Owner", width="medium"),
            "Owner mailing": st.column_config.TextColumn("Owner mailing", width="medium"),
            "Land value": st.column_config.NumberColumn("Land value", format="$%d", width="small"),
            "Building value": st.column_config.NumberColumn("Building value", format="$%d", width="small"),
            "Year built": st.column_config.NumberColumn("Year built", format="%d", width="small"),
            "Lot (acres)": st.column_config.NumberColumn("Lot (acres)", format="%.2f", width="small"),
            "Zoning": st.column_config.TextColumn("Zoning", width="small"),
            "Condition": st.column_config.TextColumn("Condition", width="small"),
            "Last sale": st.column_config.TextColumn("Last sale", width="small"),
            "Passes filter": st.column_config.TextColumn("Passes filter", width="small"),
            "Why scored": st.column_config.TextColumn("Why scored", width="medium"),
            "Why failed": st.column_config.TextColumn("Why failed", width="medium"),
            "Phones": st.column_config.TextColumn("Phones", width="medium"),
            "Phone confidence": st.column_config.TextColumn("Phone confidence", width="small"),
            "Has outreach": st.column_config.TextColumn("Has outreach", width="small"),
        },
        column_order=[
            "Score", "Address", "ZIP", "Owner", "Owner mailing", "Land value", "Building value",
            "Year built", "Lot (acres)", "Zoning", "Condition", "Last sale", "Passes filter",
            "Why scored", "Why failed", "Phones", "Phone confidence", "Has outreach",
        ],
    )
    selected_rows = table_state.selection.rows if table_state.selection else []
    detail_leads = _filtered_selected_leads(filtered_df, list(selected_rows or []))
    if len(detail_leads) != 1:
        return

    lead = detail_leads[0]
    pid = lead.get("situs_addr") or ""
    plan = st.session_state["wb_outreach_by_pid"].get(pid)
    st.subheader("Row detail")
    if plan:
        st.markdown(profiles.render(lead, plan))
        return

    detail_items = []
    for key, value in lead.items():
        if value in (None, "", [], {}):
            value = "—"
        elif isinstance(value, dict):
            value = json.dumps(value, indent=2, default=str)
        elif isinstance(value, list):
            value = ", ".join(str(item) for item in value) or "—"
        elif key in {"land_value", "improvement_value", "total_value"}:
            value = _fmt_currency(value)
        elif key == "lot_acres":
            value = _fmt_number(value, decimals=2)
        detail_items.append((COL_LABELS.get(key, key.replace("_", " ").title()), str(value)))
    st.markdown(
        "<div class='detail-grid'>"
        + "".join(
            f"<div class='detail-label'>{label}</div><div class='detail-value'>{value}</div>"
            for label, value in detail_items
        )
        + "</div>",
        unsafe_allow_html=True,
    )


# Tune
TUNE_PRESETS = {
    "Strict": {
        "blurb": "Tightest filters. Fewer candidates, highest conviction.",
        "geofence": {"radius_miles": 7.0},
        "primary": {
            "year_built_max": 1970, "lot_size_sqft_min": 5000,
            "improvement_to_land_ratio_max": 0.30, "years_owned_min": 15,
            "land_value_max_usd": 1_000_000,
        },
        "secondary_weights": {
            "absentee_owner": 6, "out_of_state_owner": 8, "no_homestead_exemption": 6,
            "owner_age_65": 5, "owner_age_70": 3, "equity_70_plus": 12,
            "free_and_clear": 10, "probate_inherited": 20, "multiple_heirs": 8,
            "divorce_filing": 6, "bankruptcy": 6, "tax_delinquent_or_lien": 15,
            "code_violation_any": 5, "code_violation_3plus": 10, "vacant_property": 12,
            "no_permits_10y": 5, "corner_lot": 3, "alley_access": 3,
            "duplex_triplex_eligible_home": 5, "rezoning_potential": 4,
            "very_low_historic_purchase_price": 6, "long_tenure_20plus": 5,
            "llc_or_trust_owner": 3,
        },
    },
    "Balanced": {
        "blurb": "Default. Reasonable bar across the board.",
        "geofence": {"radius_miles": 10.0},
        "primary": {
            "year_built_max": 1989, "lot_size_sqft_min": 3000,
            "improvement_to_land_ratio_max": 0.50, "years_owned_min": 9,
            "land_value_max_usd": 1_500_000,
        },
        "secondary_weights": {
            "absentee_owner": 5, "out_of_state_owner": 6, "no_homestead_exemption": 5,
            "owner_age_65": 4, "owner_age_70": 1, "equity_70_plus": 6,
            "free_and_clear": 5, "probate_inherited": 12, "multiple_heirs": 6,
            "divorce_filing": 6, "bankruptcy": 5, "tax_delinquent_or_lien": 8,
            "code_violation_any": 4, "code_violation_3plus": 4, "vacant_property": 6,
            "no_permits_10y": 4, "corner_lot": 3, "alley_access": 3,
            "duplex_triplex_eligible_home": 5, "rezoning_potential": 4,
            "very_low_historic_purchase_price": 5, "long_tenure_20plus": 3,
            "llc_or_trust_owner": 3,
        },
    },
    "Aggressive": {
        "blurb": "Looser bar. More leads, more noise.",
        "geofence": {"radius_miles": 12.0},
        "primary": {
            "year_built_max": 2000, "lot_size_sqft_min": 2500,
            "improvement_to_land_ratio_max": 0.75, "years_owned_min": 5,
            "land_value_max_usd": 2_500_000,
        },
        "secondary_weights": {
            "absentee_owner": 5, "out_of_state_owner": 5, "no_homestead_exemption": 5,
            "owner_age_65": 4, "owner_age_70": 2, "equity_70_plus": 5,
            "free_and_clear": 4, "probate_inherited": 8, "multiple_heirs": 4,
            "divorce_filing": 5, "bankruptcy": 4, "tax_delinquent_or_lien": 6,
            "code_violation_any": 5, "code_violation_3plus": 4, "vacant_property": 5,
            "no_permits_10y": 5, "corner_lot": 4, "alley_access": 4,
            "duplex_triplex_eligible_home": 6, "rezoning_potential": 6,
            "very_low_historic_purchase_price": 5, "long_tenure_20plus": 3,
            "llc_or_trust_owner": 4,
        },
    },
    "Wide net": {
        "blurb": "Almost no primary filter. Use to explore the market.",
        "geofence": {"radius_miles": 12.0},
        "primary": {
            "year_built_max": 2010, "lot_size_sqft_min": 2000,
            "improvement_to_land_ratio_max": 1.20, "years_owned_min": 0,
            "land_value_max_usd": 5_000_000,
        },
        "secondary_weights": {k: 4 for k in [
            "absentee_owner", "out_of_state_owner", "no_homestead_exemption",
            "owner_age_65", "owner_age_70", "equity_70_plus", "free_and_clear",
            "probate_inherited", "multiple_heirs", "divorce_filing", "bankruptcy",
            "tax_delinquent_or_lien", "code_violation_any", "code_violation_3plus",
            "vacant_property", "no_permits_10y", "corner_lot", "alley_access",
            "duplex_triplex_eligible_home", "rezoning_potential",
            "very_low_historic_purchase_price", "long_tenure_20plus", "llc_or_trust_owner",
        ]},
    },
}


def _apply_preset(name: str) -> None:
    preset = TUNE_PRESETS[name]
    cfg = yaml.safe_load((CONFIG_DIR / "austin.yaml").read_text())
    cfg["geofence"].update(preset["geofence"])
    cfg["primary"].update(preset["primary"])
    cfg["secondary_weights"] = dict(preset["secondary_weights"])
    (CONFIG_DIR / "austin.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))


# Run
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



def main() -> None:
    _init_state()
    tabs = st.tabs(
        ["Welcome", "Workbench", "Find", "Tune", "Training Data", "Run"],
        default="Workbench",
        key="main_tabs",
    )

    with tabs[0]:
        left, right = st.columns([3, 2])
        with left:
            st.subheader("What this is")
            st.markdown(
                "Find Austin tear-down candidates → score them against your checklist → "
                "look up the owner → write outreach you can send. "
                "Live data: Travis CAD (Prodigy), Austin Open Data, FEMA flood, OpenCorporates."
            )

            col_a, col_b, col_c = st.columns(3)
            col_a.button("Look up an address", use_container_width=True, key="welcome_find_button")
            col_b.button("Open workbench", use_container_width=True, key="welcome_workbench_button")
            col_c.button("Run pipeline", use_container_width=True, key="welcome_run_button")

            @st.cache_data(ttl=600, show_spinner=False)
            def _cached_health():
                return health.run_checks()

            hr_col1, hr_col2 = st.columns([5, 1])
            with hr_col1:
                st.markdown("##### System health")
            with hr_col2:
                if st.button("Recheck", key="recheck_health", help="Force a fresh probe"):
                    _cached_health.clear()
                    st.rerun()
            results = _cached_health()
            if health.all_ok(results):
                st.success(f"All {len(results)} systems operational.")
            else:
                broken = [r["name"] for r in results if not r["ok"]]
                st.error(f"{len(broken)} system(s) failing: {', '.join(broken)}. Expand for details.")
            with st.expander("System health details", expanded=not health.all_ok(results)):
                for r in results:
                    status = "OK" if r["ok"] else "Fail"
                    st.markdown(f"**{status}** · **{r['name']}** · {r['ms']}ms — {r['detail']}")

            with st.expander("Setup details"):
                s = _check_status()
                st.markdown(
                    _pill(True, f"Python {s['python']}")
                    + _pill(s["playwright"], "Playwright")
                    + _pill(s["tcad_reachable"], "Travis CAD reachable")
                    + _pill(s["openrouter_key"] or s["anthropic_key"], "LLM key (outreach)", variant="neutral"),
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

            with st.expander("Paid data sources (off by default)"):
                batchskip_on = bool(env("BATCHSKIP_API_KEY"))
                twilio_on = bool(env("TWILIO_ACCOUNT_SID")) and bool(env("TWILIO_AUTH_TOKEN"))
                st.markdown(
                    f"**BatchSkip** — phone/email skip-trace at ~$0.10/record. "
                    f"Set `BATCHSKIP_API_KEY` to enable. Currently: **{'on' if batchskip_on else 'off'}**.\n\n"
                    f"**Twilio Lookup** — carrier + line-type check at ~$0.005/record. "
                    f"Set `TWILIO_ACCOUNT_SID` + `TWILIO_AUTH_TOKEN`. Currently: **{'on' if twilio_on else 'off'}**.\n\n"
                    "**DataTree / Daily Court Review** — probate/title feeds. Manual setup; contact provider."
                )

            st.subheader("Tutorial")
            st.markdown(
                """
                **3-step starter:**

                1. **Find one** — go to **Find** tab, paste an Austin address, hit *Look up*. You'll see PASS/FAIL, the score, and (if you tick the boxes) skip-trace + outreach.
                2. **Run a batch** — go to **Workbench** tab, pick your ZIPs, and hit *Run by ZIP*. Or use the full **Run** tab for the complete pipeline.
                3. **Work the list** — stay in **Workbench** to filter, select, skip-trace, generate outreach, and export.

                **Make it smarter:**

                - **Tune** tab → sliders for every primary threshold and secondary weight. Save to apply immediately.
                - **Training Data** tab → drop comps, neighborhood notes, or addresses to never contact.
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

    with tabs[1]:
        try:
            _render_workbench()
        except Exception as e:
            st.error(f"Workbench failed to render: {type(e).__name__}: {e}")
            import traceback
            with st.expander("Traceback"):
                st.code(traceback.format_exc())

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
                    f"Passes filter · score {scored['score']}/100"
                    if ok
                    else f"Doesn't pass filter — reasons: {', '.join(scored['primary_fails']) or 'unknown'}"
                )
                c1, c2, c3 = st.columns(3)
                c1.metric("Land value", f"${(lead.get('land_value') or 0):,.0f}")
                c2.metric("Building value", f"${(lead.get('improvement_value') or 0):,.0f}")
                c3.metric("Year built", lead.get("year_built") or "—")
                detail_rows = [
                    {"Field": label, "Value": lead.get(k) if lead.get(k) not in (None, "") else "—"}
                    for k, label in DETAIL_FIELD_LABELS.items()
                ]
                st.dataframe(pd.DataFrame(detail_rows), width="stretch", hide_index=True)
                if do_st and lead.get("owner_name"):
                    with st.spinner("Skip-tracing (free sources)…"):
                        sk = skiptrace.trace(lead["owner_name"])
                    st.write("**Skip-trace:**", sk)
                if do_plan:
                    with st.spinner("Generating outreach plan…"):
                        plan = planner.plan(scored)
                    st.markdown(profiles.render(scored, plan))

    with tabs[3]:
        st.subheader("Tune the scorer")
        st.caption("**Quick presets** — click one to set every threshold and weight. You can still fine-tune below.")
        pcols = st.columns(len(TUNE_PRESETS) + 1)
        for i, (pname, p) in enumerate(TUNE_PRESETS.items()):
            with pcols[i]:
                if st.button(pname, key=f"preset_{pname}", help=p["blurb"], width="stretch"):
                    _apply_preset(pname)
                    st.toast(f"Applied preset: {pname}")
                    st.rerun()
                st.caption(p["blurb"])
        save_slot = pcols[-1].empty()
        save_msg_slot = st.empty()
        st.divider()

        cur = yaml.safe_load((CONFIG_DIR / "austin.yaml").read_text())
        g = cur["geofence"]
        g["radius_miles"] = st.slider("Search radius from downtown Austin (miles)", 1.0, 12.0, float(g["radius_miles"]))
        P = cur["primary"]
        P["year_built_max"] = st.slider("Built no later than (year)", 1900, 2010, int(P["year_built_max"]))
        P["land_value_max_usd"] = st.number_input("Max land value ($)", value=int(P["land_value_max_usd"]), step=50000)
        P["improvement_to_land_ratio_max"] = st.slider("Max ratio of building value to land value", 0.05, 1.50, float(P["improvement_to_land_ratio_max"]))
        P["years_owned_min"] = st.slider("Owned for at least (years)", 0, 30, int(P["years_owned_min"]))
        P["lot_size_sqft_min"] = st.number_input("Smallest lot size (square feet)", value=int(P["lot_size_sqft_min"]), step=250)
        with st.expander("Advanced — fine-tune what makes a lead score higher"):
            st.caption("Each slider is how many points (0–25) a lead gets when this signal is true. Higher = matters more.")
            W = cur["secondary_weights"]
            new_W = {}
            cols = st.columns(2)
            for i, k in enumerate(W.keys()):
                with cols[i % 2]:
                    label = WEIGHT_LABELS.get(k, k.replace("_", " ").capitalize())
                    new_W[k] = st.slider(label, 0, 25, int(W[k]), key=f"w_{k}")
            cur["secondary_weights"] = new_W
        if save_slot.button("Save", type="primary", key="tune_save", width="stretch"):
            (CONFIG_DIR / "austin.yaml").write_text(yaml.safe_dump(cur, sort_keys=False))
            save_msg_slot.success("Saved. New runs will use these weights immediately.")

    with tabs[4]:
        st.subheader("Feed the system new context")
        sub = st.tabs(["Comparable purchases", "Notes for the AI", "Do-not-contact list"])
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


    with tabs[5]:
        st.subheader("Run the pipeline")
        limit = st.slider("Parcel limit", 100, 5000, 500, 100)
        top_n = st.slider("Outreach plans for top N", 5, 50, 10)
        with st.expander("Skip-trace options"):
            do_skip = st.checkbox("Skip-trace top leads", value=True)
        if st.button("Run", type="primary"):
            _write_progress({"pct": 0.01, "msg": "starting…", "done": False})
            proj = Path(__file__).resolve().parents[3]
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



if get_script_run_ctx() is not None:
    main()
