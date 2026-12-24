"""ServiceGate: EV Service-Readiness Gate Scorecard."""

import math

import pandas as pd
import plotly.express as px
import streamlit as st

from src.blackboard import ALLOWED_ENTRY_TYPES, StatefulBlackboard
from src.data import (
    ATHER_NOTE_17_RECONCILIATION,
    BENCHMARK_RUN_FIXTURES,
    NUMERIC_COLUMNS,
    REQUIRED_COLUMNS,
    audit_extraction_csv,
    clean_and_validate_df,
    compute_upload_signature,
    load_sample_data,
    read_csv_bytes,
    verify_ather_note17_math,
)
from src.scoring import compute_city_scores, solve_min_interventions
from src.swarms_export import to_irys_swarms_json

st.set_page_config(page_title="ServiceGate", page_icon="⚡", layout="wide")


def _trace_lineage(blackboard: StatefulBlackboard, target_id: str) -> list:
    """Return upstream causal chain ending at target_id, in chronological order."""
    by_id = {entry.id: entry for entry in blackboard.entries}
    if target_id not in by_id:
        return []
    visited: set[str] = set()
    chain = []

    def _visit(entry_id: str) -> None:
        if entry_id in visited or entry_id not in by_id:
            return
        visited.add(entry_id)
        entry = by_id[entry_id]
        for ref_id in entry.evidence_refs:
            _visit(ref_id)
        chain.append(entry)

    _visit(target_id)
    return chain


# Custom SaaS-style CSS for crisp cards, header banner, chart frames, and hierarchy
st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
    }
    .sg-hero {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 55%, #312e81 100%);
        color: #ffffff;
        padding: 1.6rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.25rem;
        box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
    }
    .sg-badge {
        display: inline-block;
        background: rgba(255, 255, 255, 0.14);
        border: 1px solid rgba(255, 255, 255, 0.25);
        color: #e0e7ff;
        font-size: 0.72rem;
        font-weight: 600;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        padding: 0.25rem 0.65rem;
        border-radius: 999px;
        margin-bottom: 0.65rem;
    }
    .sg-hero h1 {
        color: #ffffff;
        font-size: 2rem;
        font-weight: 700;
        margin: 0 0 0.35rem 0;
        line-height: 1.2;
    }
    .sg-hero p {
        color: #cbd5e1;
        font-size: 0.98rem;
        margin: 0;
    }
    .sg-kpi {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        margin-bottom: 0.75rem;
    }
    .sg-kpi-total { border-top: 4px solid #4f46e5; }
    .sg-kpi-green { border-top: 4px solid #16a34a; }
    .sg-kpi-amber { border-top: 4px solid #d97706; }
    .sg-kpi-red   { border-top: 4px solid #dc2626; }
    .sg-kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        color: #64748b;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 0.25rem;
    }
    .sg-kpi-value {
        font-size: 2rem;
        font-weight: 700;
        color: #0f172a;
        line-height: 1.1;
    }
    .sg-kpi-sub {
        font-size: 0.78rem;
        color: #64748b;
        margin-top: 0.25rem;
    }
    [data-testid="stPlotlyChart"] {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 0.5rem 0.5rem 0.25rem 0.5rem;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Initialize session state for smooth editing, presets, CSV resets, and Stateful Blackboard
if "max_fleet" not in st.session_state:
    st.session_state.max_fleet = 1000
if "green_tat" not in st.session_state:
    st.session_state.green_tat = 2.5
if "amber_tat" not in st.session_state:
    st.session_state.amber_tat = 5.0
if "editor_base_df" not in st.session_state:
    st.session_state.editor_base_df = load_sample_data()
if "city_editor_key" not in st.session_state:
    st.session_state.city_editor_key = 0
if "last_uploaded_sig" not in st.session_state:
    st.session_state.last_uploaded_sig = None
if "last_uploaded_name" not in st.session_state:
    st.session_state.last_uploaded_name = None
if "last_valid_df" not in st.session_state:
    st.session_state.last_valid_df = load_sample_data()
if "last_bb_upload_sig" not in st.session_state:
    st.session_state.last_bb_upload_sig = None
if "bb_uploader_key" not in st.session_state:
    st.session_state.bb_uploader_key = 0
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0
if "toast_msg" not in st.session_state:
    st.session_state.toast_msg = None
if "blackboard" not in st.session_state:
    st.session_state.blackboard = StatefulBlackboard()

if st.session_state.toast_msg:
    st.toast(st.session_state.toast_msg, icon="✅")
    st.session_state.toast_msg = None

# Hero Header Banner
st.markdown(
    """
    <div class="sg-hero">
        <span class="sg-badge">ServiceGate v4.1 · Stateful Audit &amp; Guardrails</span>
        <h1>ServiceGate ⚡</h1>
        <p>Check whether a city's repair network can handle more EV deliveries — in 30 seconds. Explore sample cities, edit live, simulate fixes, and inspect the provenance-tracked Audit Blackboard.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sidebar controls with policy presets & tooltips
with st.sidebar:
    st.header("1. Upload Your Data (Optional)")
    uploaded_file = st.file_uploader(
        "Upload a city-level CSV",
        type=["csv"],
        key=f"csv_uploader_{st.session_state.uploader_key}",
        help="Include columns: city, active_fleet, service_centres, avg_tat_days, parts_pendency_pct",
    )

    sample_csv = load_sample_data().to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Sample CSV Template",
        data=sample_csv,
        file_name="servicegate_template.csv",
        mime="text/csv",
        use_container_width=True,
        help="Download an example file to see the exact format before uploading your own.",
    )

    st.divider()
    st.header("2. Quick Policy Presets")
    if st.button("Balanced", use_container_width=True, help="Default operating guardrails"):
        st.session_state.max_fleet = 1000
        st.session_state.green_tat = 2.5
        st.session_state.amber_tat = 5.0
    if st.button("Growth", use_container_width=True, help="Looser limits for faster expansion"):
        st.session_state.max_fleet = 1250
        st.session_state.green_tat = 3.5
        st.session_state.amber_tat = 6.5
    if st.button("Strict", use_container_width=True, help="Service-first protection"):
        st.session_state.max_fleet = 800
        st.session_state.green_tat = 2.0
        st.session_state.amber_tat = 4.0

    st.divider()
    st.header("3. Adjust Gate Rules")
    # Enforce Amber > Green BEFORE sliders render so the slider thumb and math stay in sync
    tat_adjusted_msg = None
    if st.session_state.amber_tat <= st.session_state.green_tat:
        st.session_state.amber_tat = min(8.0, st.session_state.green_tat + 0.5)
        tat_adjusted_msg = (
            f"Adjusted Amber limit to **{st.session_state.amber_tat:.1f}d** (must exceed Green limit)."
        )

    max_fleet_per_centre = st.slider(
        "Max healthy vehicles per centre",
        min_value=500,
        max_value=1500,
        step=50,
        key="max_fleet",
        help="Target upper limit of active vehicles supported by one service centre.",
    )
    green_tat_limit = st.slider(
        "Green TAT limit (days)",
        min_value=1.0,
        max_value=4.0,
        step=0.5,
        key="green_tat",
        help="Cities with average repair turnaround at or below this are eligible to scale.",
    )
    amber_tat_limit = st.slider(
        "Amber TAT limit (days)",
        min_value=3.0,
        max_value=8.0,
        step=0.5,
        key="amber_tat",
        help="Cities above this turnaround time are automatically flagged RED.",
    )
    if tat_adjusted_msg:
        st.caption(tat_adjusted_msg)

# Handle CSV upload cleanly via shared validator in src.data (non-fatal errors)
upload_error_banner = None
if uploaded_file is not None:
    raw_bytes = uploaded_file.getvalue()
    upload_sig = compute_upload_signature(uploaded_file.name, raw_bytes)
    if st.session_state.last_uploaded_sig != upload_sig:
        try:
            uploaded_df = read_csv_bytes(raw_bytes)
        except Exception:
            upload_error_banner = (
                "Could not read that file. Please upload a valid UTF-8 CSV file. "
                "Showing your previously loaded dataset."
            )
        else:
            cleaned_upload, upload_error = clean_and_validate_df(uploaded_df)
            if upload_error or cleaned_upload is None:
                upload_error_banner = (
                    f"{upload_error} Download the Sample CSV Template in the sidebar to match the format. "
                    "Showing your previously loaded dataset."
                )
            else:
                st.session_state.editor_base_df = cleaned_upload
                st.session_state.last_valid_df = cleaned_upload.copy()
                st.session_state.last_uploaded_sig = upload_sig
                st.session_state.last_uploaded_name = uploaded_file.name
                st.session_state.city_editor_key += 1
                st.session_state.toast_msg = f"Loaded **{uploaded_file.name}** ({len(cleaned_upload)} city row(s))."
    base_source_label = (
        f"Uploaded file: {st.session_state.last_uploaded_name}"
        if st.session_state.last_uploaded_name is not None
        else "Sample dataset (editable in the 'Edit / Add Cities' tab)"
    )
else:
    if st.session_state.last_uploaded_sig is not None:
        fresh_sample = load_sample_data()
        st.session_state.editor_base_df = fresh_sample
        st.session_state.last_valid_df = fresh_sample.copy()
        st.session_state.last_uploaded_sig = None
        st.session_state.last_uploaded_name = None
        st.session_state.city_editor_key += 1
    base_source_label = "Sample dataset (editable in the 'Edit / Add Cities' tab)"

data_source_label = base_source_label
if upload_error_banner:
    st.error(upload_error_banner)

# Clean, guided tabs
tab_dashboard, tab_edit, tab_whatif, tab_guardrail, tab_audit, tab_guide = st.tabs(
    [
        "Dashboard & Actions",
        "Edit / Add Cities",
        "What-If Simulator",
        "AI Guardrail Lab",
        "Audit Blackboard",
        "How It Works",
    ]
)

# ---------------- TAB 2: EDIT / ADD / DELETE CITIES ----------------
with tab_edit:
    st.subheader("Edit City Data Live")
    st.caption(
        "Double-click any cell to change numbers, or click **+** to add a city. "
        "Any blank rows are automatically ignored in the Dashboard."
    )

    edited_df = st.data_editor(
        st.session_state.editor_base_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=f"city_editor_{st.session_state.city_editor_key}",
        column_config={
            "city": st.column_config.TextColumn("City", required=True),
            "active_fleet": st.column_config.NumberColumn("Active Vehicles", min_value=0, step=500, format="%d"),
            "service_centres": st.column_config.NumberColumn("Service Centres", min_value=0, step=1, format="%d", help="0 is allowed and forces RED (score floor 60.0) when active fleet > 0."),
            "avg_tat_days": st.column_config.NumberColumn("Avg Repair TAT (Days)", min_value=0.0, step=0.5),
            "parts_pendency_pct": st.column_config.NumberColumn("Parts Pendency (%)", min_value=0, max_value=100, step=1),
        },
    )

    candidate_df = edited_df.copy()
    candidate_df["city"] = candidate_df["city"].where(candidate_df["city"].notna(), "").astype(str).str.strip()
    candidate_df = candidate_df[
        (candidate_df["city"] != "")
        & (~candidate_df["city"].str.lower().isin(["none", "nan"]))
    ].dropna(subset=NUMERIC_COLUMNS).reset_index(drop=True)

    edit_valid_df: pd.DataFrame | None = None
    if candidate_df.empty:
        st.warning("Add at least one valid city row with all numeric fields filled.")
    else:
        validated_edit, edit_error = clean_and_validate_df(candidate_df)
        if edit_error or validated_edit is None:
            st.error(
                f"Edit not applied — {edit_error} "
                "The Dashboard and Audit Blackboard keep your last valid snapshot."
            )
        else:
            edit_valid_df = validated_edit
            st.session_state.last_valid_df = validated_edit.copy()

    valid_df = edit_valid_df if edit_valid_df is not None else st.session_state.last_valid_df.copy()

    # Honest provenance: detect whether live editor differs from the loaded base dataset
    base_cmp = st.session_state.editor_base_df.reset_index(drop=True)
    if not valid_df.reset_index(drop=True).equals(base_cmp):
        if st.session_state.last_uploaded_name is not None:
            data_source_label = f"Edited from Uploaded file: {st.session_state.last_uploaded_name}"
        else:
            data_source_label = "Sample dataset (edited live)"

    zero_ws_edit = valid_df[(valid_df["service_centres"] <= 0) & (valid_df["active_fleet"] > 0)]["city"].tolist()
    if zero_ws_edit:
        st.warning(
            f"Zero-workshop alert for **{', '.join(zero_ws_edit)}**: active EVs with **0** service centres "
            "automatically trigger **RED — Pause Expansion** with a minimum score floor of **60.0**."
        )

    # Keep editor_base_df unchanged on normal edits to avoid the data_editor feedback loop.

    st.divider()
    st.subheader("Remove a City or Clean Blank Rows")
    dcol1, dcol2, dcol3 = st.columns([2, 1, 1])

    with dcol1:
        city_options = valid_df["city"].tolist()
        city_to_remove = st.selectbox(
            "Select a city to delete",
            options=city_options if city_options else ["No cities available"],
            disabled=(len(city_options) == 0),
        )
    with dcol2:
        st.write("")
        st.write("")
        if st.button("Remove City", type="secondary", use_container_width=True, disabled=(len(city_options) == 0)):
            remaining_df = valid_df[valid_df["city"] != city_to_remove].reset_index(drop=True)
            st.session_state.editor_base_df = remaining_df
            st.session_state.last_valid_df = remaining_df.copy()
            st.session_state.city_editor_key += 1
            st.session_state.toast_msg = f"Removed **{city_to_remove}** from the city list."
            st.rerun()
    with dcol3:
        st.write("")
        st.write("")
        if st.button("Reset Sample Data", use_container_width=True):
            fresh_sample = load_sample_data()
            st.session_state.editor_base_df = fresh_sample
            st.session_state.last_valid_df = fresh_sample.copy()
            st.session_state.last_uploaded_sig = None
            st.session_state.last_uploaded_name = None
            st.session_state.uploader_key += 1
            st.session_state.city_editor_key += 1
            st.session_state.toast_msg = "Reset to the default 6 sample cities."
            st.rerun()

working_df = valid_df.copy()
if working_df.empty:
    with tab_dashboard:
        st.warning("Add at least one city in the **Edit / Add Cities** tab to view scores.")
    st.stop()

# Score cities and record into the append-only Stateful Blackboard (deduplicated via SHA-256)
results = compute_city_scores(
    working_df,
    max_fleet_per_centre=max_fleet_per_centre,
    green_tat_limit=green_tat_limit,
    amber_tat_limit=amber_tat_limit,
)
blackboard: StatefulBlackboard = st.session_state.blackboard
blackboard.record_portfolio_evaluation(
    scored_df=results,
    max_fleet_per_centre=max_fleet_per_centre,
    green_tat_limit=green_tat_limit,
    amber_tat_limit=amber_tat_limit,
    source_label=data_source_label,
)

badge_map = {
    "GREEN — Scale": "🟢 GREEN — Scale",
    "AMBER — Hold & Expand Service": "🟡 AMBER — Hold & Expand Service",
    "RED — Pause Expansion": "🔴 RED — Pause Expansion",
}
results["gate_badge"] = results["gate_status"].map(badge_map).fillna(results["gate_status"])

# ---------------- TAB 1: DASHBOARD & ACTIONS ----------------
with tab_dashboard:
    st.caption(f"Currently showing: **{data_source_label}**")

    total_count = len(results)
    green_count = int(results["gate_status"].str.startswith("GREEN").sum())
    amber_count = int(results["gate_status"].str.startswith("AMBER").sum())
    red_count = int(results["gate_status"].str.startswith("RED").sum())

    # Styled KPI Cards
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(
        f"""
        <div class="sg-kpi sg-kpi-total">
            <div class="sg-kpi-label">Cities Evaluated</div>
            <div class="sg-kpi-value">{total_count}</div>
            <div class="sg-kpi-sub">Active portfolio</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c2.markdown(
        f"""
        <div class="sg-kpi sg-kpi-green">
            <div class="sg-kpi-label">🟢 GREEN — Scale</div>
            <div class="sg-kpi-value">{green_count}</div>
            <div class="sg-kpi-sub">Safe to expand</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c3.markdown(
        f"""
        <div class="sg-kpi sg-kpi-amber">
            <div class="sg-kpi-label">🟡 AMBER — Hold</div>
            <div class="sg-kpi-value">{amber_count}</div>
            <div class="sg-kpi-sub">Add workshop capacity</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c4.markdown(
        f"""
        <div class="sg-kpi sg-kpi-red">
            <div class="sg-kpi-label">🔴 RED — Pause</div>
            <div class="sg-kpi-value">{red_count}</div>
            <div class="sg-kpi-sub">Fix bottlenecks first</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.info(
        f"**Executive Summary:** **{red_count} of {total_count}** cities are in **RED (high Service Debt)**, "
        f"**{amber_count}** in **AMBER**, and **{green_count}** in **GREEN (safe to scale)**. "
        "Check **Recommended Actions** below, replay real FY26 extraction failures in **AI Guardrail Lab**, or inspect **Audit Blackboard** for provenance."
    )

    zero_ws_cities = results[
        (results["service_centres"] <= 0) & (results["active_fleet"] > 0)
    ]["city"].tolist()
    if zero_ws_cities:
        st.warning(
            f"**Zero-workshop alert:** **{', '.join(zero_ws_cities)}** has active vehicles with **0** service centres — "
            "forced to **RED — Pause Expansion** (score floor **60.0**)."
        )

    # Filter & search controls
    fcol1, fcol2 = st.columns([1.2, 1])
    with fcol1:
        filter_choice = st.segmented_control(
            "Filter cities by gate status",
            options=["All", "GREEN", "AMBER", "RED"],
            default="All",
        )
    with fcol2:
        search_query = st.text_input("Search city", placeholder="Type a city name (e.g., Pune)")

    filtered_results = results.copy()
    if filter_choice and filter_choice != "All":
        filtered_results = filtered_results[filtered_results["gate_status"].str.startswith(filter_choice)]
    if search_query.strip():
        filtered_results = filtered_results[
            filtered_results["city"].str.contains(search_query.strip(), case=False, na=False)
        ]

    color_map = {
        "🟢 GREEN — Scale": "#16a34a",
        "🟡 AMBER — Hold & Expand Service": "#d97706",
        "🔴 RED — Pause Expansion": "#dc2626",
    }

    if not filtered_results.empty:
        # Secondary side-by-side charts for immediate visual density
        ch1, ch2 = st.columns([1.5, 1])
        with ch1:
            st.subheader("Service-Debt Score by City (Worst → Best)")
            bar_df = filtered_results.sort_values("service_debt_score", ascending=True)
            bar_fig = px.bar(
                bar_df,
                x="service_debt_score",
                y="city",
                orientation="h",
                color="gate_badge",
                text="service_debt_score",
                color_discrete_map=color_map,
                labels={
                    "service_debt_score": "Service-Debt Score (0–100)",
                    "city": "",
                    "gate_badge": "Gate Status",
                },
            )
            bar_fig.update_traces(textposition="outside")
            bar_fig.update_layout(
                showlegend=False,
                margin=dict(l=10, r=25, t=10, b=10),
                height=310,
                plot_bgcolor="#ffffff",
                paper_bgcolor="#ffffff",
                xaxis=dict(range=[0, 108]),
            )
            st.plotly_chart(bar_fig, use_container_width=True)

        with ch2:
            st.subheader("Portfolio Gate Split")
            pie_df = (
                filtered_results.groupby("gate_badge", as_index=False)
                .size()
                .rename(columns={"size": "count"})
            )
            donut_fig = px.pie(
                pie_df,
                names="gate_badge",
                values="count",
                hole=0.58,
                color="gate_badge",
                color_discrete_map=color_map,
            )
            donut_fig.update_layout(
                margin=dict(l=10, r=10, t=10, b=10),
                height=310,
                paper_bgcolor="#ffffff",
                legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5),
            )
            st.plotly_chart(donut_fig, use_container_width=True)

        # Full-width Risk Map
        st.subheader("Risk Map: Fleet Load vs. Repair TAT")
        fig = px.scatter(
            filtered_results,
            x="fleet_per_centre",
            y="avg_tat_days",
            size="service_debt_score",
            color="gate_badge",
            text="city",
            hover_name="city",
            color_discrete_map=color_map,
            labels={
                "fleet_per_centre": "Vehicles per Service Centre",
                "avg_tat_days": "Avg Repair TAT (Days)",
                "gate_badge": "Gate Status",
            },
        )
        fig.update_traces(textposition="top center", textfont=dict(size=12))
        fig.add_vline(
            x=max_fleet_per_centre,
            line_dash="dash",
            line_color="#64748b",
            annotation_text=f"Target: {max_fleet_per_centre}/centre",
            annotation_position="top left",
        )
        fig.update_layout(
            margin=dict(l=10, r=10, t=30, b=10),
            height=380,
            plot_bgcolor="#ffffff",
            paper_bgcolor="#ffffff",
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No cities match your current filter/search.")

    # Full-width Recommended Actions table
    st.subheader("Recommended Actions")
    display_cols = [
        "city",
        "service_debt_score",
        "gate_badge",
        "fleet_per_centre",
        "avg_tat_days",
        "parts_pendency_pct",
        "recommended_action",
    ]
    st.dataframe(
        filtered_results[display_cols].rename(
            columns={
                "city": "City",
                "service_debt_score": "Debt Score",
                "gate_badge": "Gate Status",
                "fleet_per_centre": "Fleet / Centre",
                "avg_tat_days": "Avg TAT (d)",
                "parts_pendency_pct": "Parts Pendency (%)",
                "recommended_action": "Next Action",
            }
        ),
        use_container_width=True,
        hide_index=True,
        column_config={
            "Next Action": st.column_config.TextColumn("Next Action", width="large"),
            "Gate Status": st.column_config.TextColumn("Gate Status", width="medium"),
        },
    )

    st.download_button(
        label="Download Scored Report — All Cities (CSV)",
        data=results.drop(columns=["gate_badge"]).to_csv(index=False).encode("utf-8"),
        file_name="servicegate_scored_cities.csv",
        mime="text/csv",
        type="primary",
    )

# ---------------- TAB 3: WHAT-IF SIMULATOR ----------------
with tab_whatif:
    st.subheader("What-If Capacity Simulator")
    st.caption("Pick any city and test how adding service centres or improving TAT changes its Gate Status.")

    sim_city = st.selectbox("Choose a city to simulate", options=results["city"].tolist())
    row = working_df[working_df["city"] == sim_city].iloc[0]

    max_tat_cut = round(float(row["avg_tat_days"]), 1)
    max_parts_cut = int(round(float(row["parts_pendency_pct"])))

    amber_plan = solve_min_interventions(
        row,
        max_fleet_per_centre=max_fleet_per_centre,
        green_tat_limit=green_tat_limit,
        amber_tat_limit=amber_tat_limit,
        target_gate="AMBER",
    )
    green_plan = solve_min_interventions(
        row,
        max_fleet_per_centre=max_fleet_per_centre,
        green_tat_limit=green_tat_limit,
        amber_tat_limit=amber_tat_limit,
        target_gate="GREEN",
    )
    if not green_plan["already_meets_target"]:
        with st.expander("Minimum-Intervention Solver (verified against Gate Rules)", expanded=True):
            pcol1, pcol2 = st.columns(2)
            with pcol1:
                if amber_plan["already_meets_target"]:
                    st.caption(f"**To reach AMBER:** Already at **{amber_plan['current_gate']}**.")
                elif amber_plan["feasible"]:
                    st.markdown(
                        f"**Minimum to reach AMBER:** `+{amber_plan['extra_centres']}` centre(s), "
                        f"`-{amber_plan['tat_improvement']:.1f}d` TAT, "
                        f"`-{amber_plan['parts_improvement']}%` parts "
                        f"(projected score `{amber_plan['projected_score']:.1f}`)"
                    )
                else:
                    st.caption(f"**To reach AMBER:** {amber_plan['note']}")
            with pcol2:
                if green_plan["feasible"]:
                    st.markdown(
                        f"**Minimum to reach GREEN:** `+{green_plan['extra_centres']}` centre(s), "
                        f"`-{green_plan['tat_improvement']:.1f}d` TAT, "
                        f"`-{green_plan['parts_improvement']}%` parts "
                        f"(projected score `{green_plan['projected_score']:.1f}`)"
                    )
                else:
                    st.caption(f"**To reach GREEN:** {green_plan['note']}")

    max_centres_slider = max(20, int(green_plan["extra_centres"]) + 5 if green_plan["feasible"] else 20)
    sc1, sc2, sc3 = st.columns(3)
    extra_centres = sc1.slider("Add new service centres", 0, max_centres_slider, min(4, max_centres_slider))

    if max_tat_cut > 0.0:
        tat_step = 0.5 if max_tat_cut >= 0.5 else 0.1
        default_tat_cut = round(min(2.0, int(max_tat_cut / tat_step) * tat_step), 1)
        tat_improvement = sc2.slider(
            "Reduce Avg TAT by (days)",
            min_value=0.0,
            max_value=max_tat_cut,
            value=float(default_tat_cut),
            step=tat_step,
        )
    else:
        tat_improvement = 0.0
        sc2.info("Avg TAT is already **0.0 days**.")

    if max_parts_cut > 0:
        parts_improvement = sc3.slider(
            "Cut parts pendency by (%)",
            min_value=0,
            max_value=max_parts_cut,
            value=min(10, max_parts_cut),
            step=1,
        )
    else:
        parts_improvement = 0
        sc3.info("Parts pendency is already **0%**.")

    sim_df = pd.DataFrame([{
        "city": sim_city,
        "active_fleet": row["active_fleet"],
        "service_centres": max(0, int(row["service_centres"]) + extra_centres),
        "avg_tat_days": round(max(0.0, float(row["avg_tat_days"]) - tat_improvement), 2),
        "parts_pendency_pct": max(0.0, float(row["parts_pendency_pct"]) - parts_improvement),
    }])

    before_row = results[results["city"] == sim_city].iloc[0]
    after_row = compute_city_scores(
        sim_df,
        max_fleet_per_centre=max_fleet_per_centre,
        green_tat_limit=green_tat_limit,
        amber_tat_limit=amber_tat_limit,
    ).iloc[0]

    b_col, a_col = st.columns(2)
    with b_col:
        st.markdown("### Before")
        st.metric("Service-Debt Score", f"{before_row['service_debt_score']}")
        st.write(f"**Gate:** {badge_map.get(before_row['gate_status'], before_row['gate_status'])}")
        st.write(f"**Fleet / Centre:** {int(before_row['fleet_per_centre'])}")
        st.write(f"**Avg TAT:** {before_row['avg_tat_days']} days")
    with a_col:
        st.markdown("### After Simulated Fix")
        delta = round(float(after_row["service_debt_score"]) - float(before_row["service_debt_score"]), 1)
        st.metric("Service-Debt Score", f"{after_row['service_debt_score']}", delta=f"{delta}", delta_color="inverse")
        st.write(f"**Gate:** {badge_map.get(after_row['gate_status'], after_row['gate_status'])}")
        st.write(f"**Fleet / Centre:** {int(after_row['fleet_per_centre'])}")
        st.write(f"**Avg TAT:** {after_row['avg_tat_days']} days")

    before_gate = str(before_row["gate_status"])
    after_score = float(after_row["service_debt_score"])
    after_tat = float(after_row["avg_tat_days"])
    after_gate = str(after_row["gate_status"])

    if after_gate.startswith("RED"):
        reasons = []
        if int(after_row["service_centres"]) <= 0 and int(after_row["active_fleet"]) > 0:
            reasons.append("there are **0** service centres for an active fleet (zero-workshop RED floor)")
        if after_score >= 60:
            reasons.append(f"Service-Debt Score ({after_score:.1f}) is still **≥ 60**")
        if after_tat > amber_tat_limit:
            tat_gap = after_tat - amber_tat_limit
            tat_text = f"{after_tat:.1f}" if tat_gap >= 0.1 else f"{after_tat:.2f}"
            gap_text = f"{tat_gap:.1f}" if tat_gap >= 0.1 else f"{tat_gap:.2f}"
            reasons.append(
                f"Avg TAT ({tat_text}d) exceeds your **{amber_tat_limit:.1f}d** Amber limit — "
                f"cut TAT by at least **{gap_text} more day(s)**"
            )
        label = "**Still RED:**" if before_gate.startswith("RED") else "**In RED:**"
        st.warning(f"{label} " + " and ".join(reasons) + " to flip to **AMBER**.")
    elif after_gate.startswith("AMBER"):
        reasons = []
        if after_score >= 35:
            reasons.append(f"Service-Debt Score ({after_score:.1f}) is still **≥ 35**")
        if after_tat > green_tat_limit:
            tat_gap = after_tat - green_tat_limit
            tat_text = f"{after_tat:.1f}" if tat_gap >= 0.1 else f"{after_tat:.2f}"
            gap_text = f"{tat_gap:.1f}" if tat_gap >= 0.1 else f"{tat_gap:.2f}"
            reasons.append(
                f"Avg TAT ({tat_text}d) exceeds your **{green_tat_limit:.1f}d** Green limit — "
                f"cut TAT by at least **{gap_text} more day(s)**"
            )
        label = "**Flipped to AMBER!**" if before_gate.startswith("RED") else "**In AMBER:**"
        st.info(f"{label} " + " and ".join(reasons) + " to flip to **GREEN**.")
    else:
        lead = "**Still GREEN:**" if before_gate.startswith("GREEN") else "**Flipped to GREEN!**"
        st.success(
            f"{lead} Service-Debt Score ({after_score:.1f} < 35) and "
            f"Avg TAT ({after_tat:.1f}d ≤ {green_tat_limit:.1f}d) both clear your scaling gate."
        )

    st.divider()
    is_noop = (
        extra_centres == 0
        and math.isclose(round(float(tat_improvement), 2), 0.0, abs_tol=1e-9)
        and int(parts_improvement) == 0
    )
    if st.button(
        "Record Scenario to Audit Blackboard",
        type="primary",
        disabled=is_noop,
        help="Appends this What-If calculation chained to the current iteration's gate evaluation and marks the city's open signal addressed if its gate tier improves.",
    ):
        recorded = blackboard.record_simulation(
            city=sim_city,
            before_row=before_row,
            after_row=after_row,
            extra_centres=extra_centres,
            tat_improvement=tat_improvement,
            parts_improvement=parts_improvement,
        )
        if recorded:
            st.toast(f"Logged **{sim_city}** scenario to the Audit Blackboard.", icon="✅")
        else:
            st.toast("This exact scenario is already recorded in the current iteration.", icon="ℹ️")
    if is_noop:
        st.caption("Adjust at least one slider to record a non-empty scenario.")

# ---------------- TAB 4: AI GUARDRAIL LAB ----------------
with tab_guardrail:
    st.subheader("AI Guardrail Lab — Replay Real FY26 Extraction Runs")
    st.caption(
        "Watch ServiceGate's two-layer validation catch real CSV typing failures from the "
        "n = 1 prompt, 2-filing FY26 case study (`docs/irys_benchmark.md`) — 5 runs across "
        "IRYS Workbench, ChatGPT, and Gemini."
    )

    fixture_keys = list(BENCHMARK_RUN_FIXTURES.keys())
    selected_fixture_key = st.selectbox(
        "Load a real benchmark extraction CSV (or edit the text below to test your own)",
        options=fixture_keys,
        format_func=lambda k: BENCHMARK_RUN_FIXTURES[k]["label"],
        key="gl_fixture_select",
    )
    selected_fixture = BENCHMARK_RUN_FIXTURES[selected_fixture_key]

    st.info(
        f"**Tool:** {selected_fixture['tool']}  \n"
        f"**Input mode:** {selected_fixture['input_mode']}  \n"
        f"**Independent audit note:** {selected_fixture['caveat']}"
    )

    csv_input = st.text_area(
        "Raw extraction CSV payload (editable)",
        value=selected_fixture["csv"],
        height=120,
        key=f"gl_csv_{selected_fixture_key}",
        help="Edit cells (for example, replace '~1' with 'NOT_DISCLOSED') to re-run validation live.",
    )

    audit_res = audit_extraction_csv(csv_input)

    gk1, gk2, gk3, gk4 = st.columns(4)
    gk1.metric("Layer 1: Strict CSV", "PASS" if audit_res["strict_numeric_ok"] else "REJECTED")
    gk2.metric("Numeric Cells", str(audit_res["numeric_disclosed_count"]))
    gk3.metric("NOT_DISCLOSED Cells", str(audit_res["not_disclosed_count"]))
    gk4.metric("Layer 2: City Gate", "PASS" if audit_res["servicegate_city_ok"] else "BLOCKED")

    if not audit_res["preview_df"].empty:
        st.markdown("**Parsed Raw Table (strings preserved verbatim before typing)**")
        st.dataframe(audit_res["preview_df"], use_container_width=True, hide_index=True)

    if audit_res["strict_numeric_ok"]:
        st.success(
            "**Layer 1 PASSED:** Every numeric column contains either a finite non-negative number "
            "or the exact `NOT_DISCLOSED` sentinel."
        )
    else:
        st.error(
            f"**Layer 1 REJECTED:** Found **{len(audit_res['violations'])}** schema/typing violation(s) "
            "that would break strict float parsing downstream."
        )
        st.dataframe(pd.DataFrame(audit_res["violations"]), use_container_width=True, hide_index=True)

    if audit_res["servicegate_city_ok"]:
        st.success("**Layer 2 PASSED:** Input satisfies ServiceGate's city-level schema and bounds.")
    else:
        st.warning(
            f"**Layer 2 BLOCKED (`clean_and_validate_df()`):** {audit_res['servicegate_city_error']}  \n"
            "Even strictly typed national OEM filings cannot be auto-scored as city-level readiness rows "
            "without workshop-level `city`, `active_fleet`, `service_centres`, `avg_tat_days`, and `parts_pendency_pct` exports."
        )

    if st.button(
        "Log Guardrail Audit to Audit Blackboard",
        type="primary",
        help="Appends observation -> calculation -> gap (if any) -> analysis entries to the Audit Blackboard.",
    ):
        is_edited = csv_input.strip() != selected_fixture["csv"].strip()
        run_key = f"{selected_fixture_key}_edited" if is_edited else selected_fixture_key
        run_label = (
            f"{selected_fixture['tool']} (edited)"
            if is_edited
            else selected_fixture["tool"]
        )
        logged = blackboard.record_extraction_audit(
            run_key=run_key,
            run_label=run_label,
            csv_text=csv_input,
            audit_result=audit_res,
            caveat="" if is_edited else selected_fixture["caveat"],
        )
        if logged:
            st.toast(f"Logged guardrail audit for **{run_label}** to the Audit Blackboard.", icon="✅")
        else:
            st.toast("This exact extraction audit is already recorded in the current iteration.", icon="ℹ️")

    if audit_res.get("basis_warnings"):
        st.warning(
            f"**Semantic Basis Review:** Found **{len(audit_res['basis_warnings'])}** value(s) "
            "that parse as valid numbers but require accounting-basis verification before OEM comparison."
        )
        st.dataframe(pd.DataFrame(audit_res["basis_warnings"]), use_container_width=True, hide_index=True)

    with st.expander("Independent Verification: Ather Energy FY26 Note 17 (Warranty Provisions)"):
        note17_check = verify_ather_note17_math()
        note17_df = pd.DataFrame(ATHER_NOTE_17_RECONCILIATION).rename(
            columns={"line_item": "Line Item", "fy26_cr": "FY26 (₹ cr)", "fy25_cr": "FY25 (₹ cr)"}
        )
        st.dataframe(note17_df, use_container_width=True, hide_index=True)
        st.caption(
            f"Verified roll-forward: FY26 `{note17_check['fy26_rollforward']:.2f}` == "
            f"`{note17_check['fy26_closing_expected']:.2f}` (non-current + current = "
            f"`{note17_check['fy26_split_sum']:.2f}`; current share = **`{note17_check['fy26_current_share_pct']}%`**). "
            f"FY25 `{note17_check['fy25_rollforward']:.2f}` == `{note17_check['fy25_closing_expected']:.2f}`."
        )

    st.caption(
        "Scope note: This reproduces an **n = 1 prompt, 2-filing case study** (Ather Energy FY25–26 AR & "
        "Ola Electric Q4 & FY26 PR), not a generalizable statistical AI benchmark. Full tables and "
        "Ather Note 17 reconciliation live in `docs/irys_benchmark.md`."
    )

# ---------------- TAB 5: AUDIT BLACKBOARD ----------------
with tab_audit:
    st.subheader("Stateful Audit Blackboard")
    st.caption(
        "Append-only, SHA-256 deduplicated decision memory inspired by "
        "[Irys Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms). "
        "Every score, gap, and logged What-If scenario preserves explicit upstream evidence links."
    )

    bb_summary = blackboard.summary()
    by_status = bb_summary["signals_by_status"]
    by_type = bb_summary["entries_by_type"]

    ak1, ak2, ak3, ak4 = st.columns(4)
    ak1.markdown(
        f"""
        <div class="sg-kpi sg-kpi-total">
            <div class="sg-kpi-label">Iterations</div>
            <div class="sg-kpi-value">{bb_summary['iterations']}</div>
            <div class="sg-kpi-sub">Policy / data snapshots</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    ak2.markdown(
        f"""
        <div class="sg-kpi sg-kpi-green">
            <div class="sg-kpi-label">Typed Entries</div>
            <div class="sg-kpi-value">{bb_summary['total_entries']}</div>
            <div class="sg-kpi-sub">{by_type['observation']} obs · {by_type['calculation']} calc · {by_type['gap']} gaps</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    ak3.markdown(
        f"""
        <div class="sg-kpi sg-kpi-amber">
            <div class="sg-kpi-label">Provenance Links</div>
            <div class="sg-kpi-value">{bb_summary['provenance_links']}</div>
            <div class="sg-kpi-sub">Verified upstream refs</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    ak4.markdown(
        f"""
        <div class="sg-kpi sg-kpi-red">
            <div class="sg-kpi-label">Open Signals</div>
            <div class="sg-kpi-value">{by_status['open']}</div>
            <div class="sg-kpi-sub">{by_status['addressed']} addressed · {by_status['expired']} expired</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Targeted Signals table
    st.subheader("Targeted Signals (Question Lifecycle)")
    signals_df = blackboard.signals_dataframe()
    sig_filter = st.segmented_control(
        "Filter signals by status",
        options=["All", "open", "addressed", "expired"],
        default="All",
        key="bb_sig_filter",
    )
    filtered_signals = signals_df.copy()
    if not filtered_signals.empty and sig_filter and sig_filter != "All":
        filtered_signals = filtered_signals[filtered_signals["Status"] == sig_filter]

    if not filtered_signals.empty:
        st.dataframe(
            filtered_signals,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Question": st.column_config.TextColumn("Question", width="large"),
            },
        )
    else:
        st.info("No signals match the selected status filter.")

    # Append-Only Entries table
    st.subheader("Append-Only Entries & Evidence Chain")
    entries_df = blackboard.entries_dataframe()
    ef1, ef2, ef3 = st.columns(3)
    with ef1:
        type_filter = st.selectbox(
            "Filter by entry type",
            options=["All", *ALLOWED_ENTRY_TYPES],
            key="bb_type_filter",
        )
    with ef2:
        city_opts = sorted(entries_df["City"].unique().tolist()) if not entries_df.empty else []
        city_filter = st.selectbox(
            "Filter by city",
            options=["All", *city_opts],
            key="bb_city_filter",
        )
    with ef3:
        iter_opts = sorted(entries_df["Iter"].unique().tolist()) if not entries_df.empty else []
        iter_filter = st.selectbox(
            "Filter by iteration",
            options=["All", *[str(i) for i in iter_opts]],
            key="bb_iter_filter",
        )

    filtered_entries = entries_df.copy()
    if not filtered_entries.empty:
        if type_filter != "All":
            filtered_entries = filtered_entries[filtered_entries["Type"] == type_filter]
        if city_filter != "All":
            filtered_entries = filtered_entries[filtered_entries["City"] == city_filter]
        if iter_filter != "All":
            filtered_entries = filtered_entries[filtered_entries["Iter"] == int(iter_filter)]

    if not filtered_entries.empty:
        st.dataframe(
            filtered_entries,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Content": st.column_config.TextColumn("Content", width="large"),
            },
        )
    else:
        st.info("No entries match the current filters.")

    # Interactive Provenance Tracer
    st.subheader("Trace Entry Lineage")
    if not entries_df.empty:
        id_labels = {
            e.id: f"{e.id} · [{e.entry_type}] {e.city} (iter {e.iteration})"
            for e in blackboard.entries
        }
        default_idx = len(blackboard.entries) - 1
        selected_id = st.selectbox(
            "Pick an entry to trace back to its source evidence",
            options=list(id_labels.keys()),
            index=default_idx,
            format_func=lambda eid: id_labels[eid],
            key="bb_trace_id",
        )
        lineage = _trace_lineage(blackboard, selected_id)
        for step_idx, item in enumerate(lineage, start=1):
            refs_text = f"← refs: {', '.join(item.evidence_refs)}" if item.evidence_refs else "← root"
            st.markdown(
                f"{step_idx}. **`{item.id}`** (`{item.entry_type}`, `{item.worker}`, conf `{item.confidence}`) "
                f"{refs_text} — {item.content}"
            )

    st.divider()
    st.markdown("**Resume a Saved Audit Snapshot (JSON)**")
    st.caption(
        "Streamlit Community Cloud resets session memory on page refresh or 12-hour sleep. "
        "Upload a previously downloaded `servicegate_blackboard_audit.json` file to continue the audit chain."
    )
    bb_upload = st.file_uploader(
        "Upload saved blackboard JSON snapshot",
        type=["json"],
        key=f"bb_uploader_{st.session_state.bb_uploader_key}",
        help="Validates schema `servicegate.stateful_blackboard.v1`, IDs, and every evidence/resolution reference.",
    )
    if bb_upload is not None:
        bb_bytes = bb_upload.getvalue()
        bb_sig = compute_upload_signature(bb_upload.name, bb_bytes)
        if st.session_state.last_bb_upload_sig != bb_sig:
            try:
                loaded_bb = StatefulBlackboard.from_json(bb_bytes.decode("utf-8-sig"))
            except Exception as exc:
                st.error(f"Could not load blackboard snapshot: {exc}")
            else:
                st.session_state.blackboard = loaded_bb
                st.session_state.last_bb_upload_sig = bb_sig
                for widget_key in (
                    "bb_sig_filter",
                    "bb_type_filter",
                    "bb_city_filter",
                    "bb_iter_filter",
                    "bb_trace_id",
                ):
                    st.session_state.pop(widget_key, None)
                loaded_sum = loaded_bb.summary()
                st.session_state.toast_msg = (
                    f"Resumed snapshot: {loaded_sum['total_entries']} entries & "
                    f"{loaded_sum['total_signals']} signals."
                )
                st.rerun()
    elif st.session_state.last_bb_upload_sig is not None:
        st.session_state.last_bb_upload_sig = None

    ex1, ex2, ex3, ex4 = st.columns([1.1, 1.1, 1.1, 1.1])
    with ex1:
        st.download_button(
            label="Download Audit Log (JSON)",
            data=blackboard.to_json().encode("utf-8"),
            file_name="servicegate_blackboard_audit.json",
            mime="application/json",
            type="primary",
            use_container_width=True,
        )
    with ex2:
        st.download_button(
            label="Download Irys Bridge (JSON)",
            data=to_irys_swarms_json(blackboard).encode("utf-8"),
            file_name="servicegate_irys_swarms_bridge.json",
            mime="application/json",
            use_container_width=True,
        )
    with ex3:
        st.download_button(
            label="Download Entries (CSV)",
            data=entries_df.to_csv(index=False).encode("utf-8"),
            file_name="servicegate_blackboard_entries.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with ex4:
        confirm_reset = st.checkbox("Confirm reset", key="bb_confirm_reset")
        if st.button("Reset Audit Log", use_container_width=True, disabled=not confirm_reset):
            st.session_state.blackboard = StatefulBlackboard()
            for widget_key in (
                "bb_sig_filter",
                "bb_type_filter",
                "bb_city_filter",
                "bb_iter_filter",
                "bb_trace_id",
                "bb_confirm_reset",
            ):
                st.session_state.pop(widget_key, None)
            st.session_state.last_bb_upload_sig = None
            st.session_state.bb_uploader_key += 1
            st.session_state.toast_msg = "Audit Blackboard reset — current state re-recorded as iteration 0."
            st.rerun()

# ---------------- TAB 6: HOW IT WORKS ----------------
with tab_guide:
    st.subheader("How ServiceGate Scores a City")
    st.markdown(
        """
        ServiceGate combines three operational signals into a **Service-Debt Score (0–100)**, where lower is healthier:

        - **35% Fleet Load:** Active vehicles divided by service centres, compared against your target limit.
        - **40% Repair TAT:** Average turnaround time in days (normalized against a 10-day stress ceiling).
        - **25% Parts Pendency:** Percentage of repair tickets waiting on spare parts.

        **Gate Rules & Minimum-Intervention Solver**
        - **🟢 GREEN — Scale:** Score `< 35` *and* TAT ≤ your Green limit. Safe to expand marketing and dealers.
        - **🟡 AMBER — Hold & Expand Service:** Score `< 60` *and* TAT ≤ your Amber limit. Add workshop capacity before ramping sales.
        - **🔴 RED — Pause Expansion:** Score `≥ 60`, TAT exceeds your Amber limit, *or* `service_centres == 0` with `active_fleet > 0` (score floor `60.0`).
        - *Note:* `35 / 40 / 25`, the `10`-day TAT cap, and the `60.0` zero-workshop floor are transparent configurable heuristic defaults, not empirically fitted weights. The What-If tab also includes a verified **Minimum-Intervention Solver** (`solve_min_interventions()`).

        **AI Guardrail Lab (`src/data.py`)**
        - Replays the 5 real FY26 extraction runs (`docs/irys_benchmark.md`) through Layer 1 strict numeric typing (catching `"nearly 1 (March 2026)"` and `"~1"`), semantic accounting-basis checks (Ather Cash Flow `₹60.35 cr` vs. Note 17 `₹146.17 cr`), and Layer 2 city-schema gating (`clean_and_validate_df()`).

        **Stateful Audit Blackboard & Headless CLI**
        - Stores immutable typed entries (`strategy`, `observation`, `calculation`, `analysis`, `gap`) **and immutable signals** (`open` / `addressed` / `expired`) with full SHA-256 deduplication, strict `gate_evaluator` DAG chaining, JSON export + reload (`servicegate.stateful_blackboard.v1`), and Irys bridge export (`src/swarms_export.py`).
        - Run headless via `src/cli.py`:
          ```bash
          python -m src.cli score - --solve --save-board audit.json
          python -m src.cli audit-fixtures
          python -m src.cli inspect-board audit.json --swarms-bridge
          ```

        **Planned v5 Enterprise Roadmap**
        - Role-based access control (Analyst draft vs. TL/Manager approval queue / Maker-Checker workflow), optional long-context ingestion adapter once public API access opens, and database-backed audit logs.
        """
    )
    st.caption(f"Expected CSV columns: `{', '.join(REQUIRED_COLUMNS)}`")