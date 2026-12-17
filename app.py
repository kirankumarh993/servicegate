"""ServiceGate: EV Service-Readiness Gate Scorecard (v3 Final)."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data import REQUIRED_COLUMNS, load_sample_data, validate_csv
from src.scoring import compute_city_scores

NUMERIC_COLUMNS = [
    "active_fleet",
    "service_centres",
    "avg_tat_days",
    "parts_pendency_pct",
]


def clean_and_validate_uploaded_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame | None, str | None]:
    """Validate uploaded CSV values so strings, blanks, negatives, or 0 centres fail cleanly."""
    df = raw_df[REQUIRED_COLUMNS].copy()
    df["city"] = df["city"].where(df["city"].notna(), "").astype(str).str.strip()
    df = df[
        (df["city"] != "") & (~df["city"].str.lower().isin(["nan", "none"]))
    ].reset_index(drop=True)
    if df.empty:
        return None, "The uploaded CSV has no valid city rows."

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any():
            return None, f"Column **{col}** contains blank or non-numeric values. Please fix them and re-upload."

    if (df["active_fleet"] < 0).any():
        return None, "Column **active_fleet** cannot contain negative values."
    if (df["service_centres"] < 1).any():
        return None, "Column **service_centres** must be at least **1** for every city."
    if (df["avg_tat_days"] < 0).any():
        return None, "Column **avg_tat_days** cannot contain negative values."
    if ((df["parts_pendency_pct"] < 0) | (df["parts_pendency_pct"] > 100)).any():
        return None, "Column **parts_pendency_pct** must be between **0** and **100**."

    df["active_fleet"] = df["active_fleet"].round().astype(int)
    df["service_centres"] = df["service_centres"].round().astype(int)
    return df, None


st.set_page_config(page_title="ServiceGate", page_icon="⚡", layout="wide")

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

# Initialize session state for smooth editing, deletion, presets, and clean CSV resets
if "max_fleet" not in st.session_state:
    st.session_state.max_fleet = 1000
if "green_tat" not in st.session_state:
    st.session_state.green_tat = 2.5
if "amber_tat" not in st.session_state:
    st.session_state.amber_tat = 5.0
if "cities_df" not in st.session_state:
    st.session_state.cities_df = load_sample_data()
if "last_uploaded_name" not in st.session_state:
    st.session_state.last_uploaded_name = None
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0
if "toast_msg" not in st.session_state:
    st.session_state.toast_msg = None

if st.session_state.toast_msg:
    st.toast(st.session_state.toast_msg, icon="✅")
    st.session_state.toast_msg = None

# Hero Header Banner
st.markdown(
    """
    <div class="sg-hero">
        <span class="sg-badge">Open-Source EV Ops Tool</span>
        <h1>ServiceGate ⚡</h1>
        <p>Check whether a city's repair network can handle more EV deliveries — in 30 seconds. Explore sample cities, edit live, or upload your own CSV.</p>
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

# Handle CSV upload cleanly
if uploaded_file is not None:
    if st.session_state.last_uploaded_name != uploaded_file.name:
        try:
            uploaded_df = pd.read_csv(uploaded_file)
        except Exception:
            st.error("Could not read that file. Please upload a valid UTF-8 CSV file.")
            st.stop()

        is_valid, missing = validate_csv(uploaded_df)
        if not is_valid:
            st.error(
                f"Missing required column(s): **{', '.join(missing)}**. "
                "Download the Sample CSV Template in the sidebar to match the format."
            )
            st.stop()

        cleaned_upload, upload_error = clean_and_validate_uploaded_df(uploaded_df)
        if upload_error:
            st.error(upload_error)
            st.stop()

        st.session_state.cities_df = cleaned_upload
        st.session_state.last_uploaded_name = uploaded_file.name
    data_source_label = f"Uploaded file: {uploaded_file.name}"
else:
    if st.session_state.last_uploaded_name is not None:
        st.session_state.cities_df = load_sample_data()
        st.session_state.last_uploaded_name = None
    data_source_label = "Sample dataset (editable in the 'Edit / Add Cities' tab)"

# Clean, guided tabs
tab_dashboard, tab_edit, tab_whatif, tab_guide = st.tabs(
    ["Dashboard & Actions", "Edit / Add Cities", "What-If Simulator", "How It Works"]
)

# ---------------- TAB 2: EDIT / ADD / DELETE CITIES ----------------
with tab_edit:
    st.subheader("Edit City Data Live")
    st.caption(
        "Double-click any cell to change numbers, or click **+** to add a city. "
        "Any blank rows are automatically ignored in the Dashboard."
    )

    edited_df = st.data_editor(
        st.session_state.cities_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="city_editor",
        column_config={
            "city": st.column_config.TextColumn("City", required=True),
            "active_fleet": st.column_config.NumberColumn("Active Vehicles", min_value=0, step=500),
            "service_centres": st.column_config.NumberColumn("Service Centres", min_value=1, step=1),
            "avg_tat_days": st.column_config.NumberColumn("Avg Repair TAT (Days)", min_value=0.0, step=0.5),
            "parts_pendency_pct": st.column_config.NumberColumn("Parts Pendency (%)", min_value=0, max_value=100, step=1),
        },
    )

    cleaned_df = edited_df.copy()
    cleaned_df["city"] = cleaned_df["city"].where(cleaned_df["city"].notna(), "").astype(str).str.strip()
    valid_df = cleaned_df[
        (cleaned_df["city"] != "")
        & (~cleaned_df["city"].str.lower().isin(["none", "nan"]))
    ].dropna(subset=NUMERIC_COLUMNS).reset_index(drop=True)

    st.session_state.cities_df = valid_df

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
            st.session_state.cities_df = valid_df[valid_df["city"] != city_to_remove].reset_index(drop=True)
            st.session_state.toast_msg = f"Removed **{city_to_remove}** from the city list."
            st.rerun()
    with dcol3:
        st.write("")
        st.write("")
        if st.button("Reset Sample Data", use_container_width=True):
            st.session_state.cities_df = load_sample_data()
            st.session_state.last_uploaded_name = None
            st.session_state.uploader_key += 1
            st.session_state.toast_msg = "Reset to the default 6 sample cities."
            st.rerun()

working_df = st.session_state.cities_df.copy()
if working_df.empty:
    with tab_dashboard:
        st.warning("Add at least one city in the **Edit / Add Cities** tab to view scores.")
    st.stop()

# Score cities
results = compute_city_scores(
    working_df,
    max_fleet_per_centre=max_fleet_per_centre,
    green_tat_limit=green_tat_limit,
    amber_tat_limit=amber_tat_limit,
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
        "Check the full-width **Recommended Actions** table below for exact next steps."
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
        label="Download Scored Report (CSV)",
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

    sc1, sc2, sc3 = st.columns(3)
    extra_centres = sc1.slider("Add new service centres", 0, 20, 4)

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
        "service_centres": max(1, int(row["service_centres"]) + extra_centres),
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

    after_score = float(after_row["service_debt_score"])
    after_tat = float(after_row["avg_tat_days"])
    after_gate = after_row["gate_status"]

    if after_gate.startswith("RED"):
        reasons = []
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
        st.warning(f"**Still RED:** " + " and ".join(reasons) + " to flip to **AMBER**.")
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
        st.info(f"**In AMBER:** " + " and ".join(reasons) + " to flip to **GREEN**.")
    else:
        st.success(
            f"**Flipped to GREEN!** Service-Debt Score ({after_score:.1f} < 35) and "
            f"Avg TAT ({after_tat:.1f}d ≤ {green_tat_limit:.1f}d) both clear your scaling gate."
        )

# ---------------- TAB 4: HOW IT WORKS ----------------
with tab_guide:
    st.subheader("How ServiceGate Scores a City")
    st.markdown(
        """
        ServiceGate combines three operational signals into a **Service-Debt Score (0–100)**, where lower is healthier:

        - **35% Fleet Load:** Active vehicles divided by service centres, compared against your target limit.
        - **40% Repair TAT:** Average turnaround time in days (normalized against a 10-day stress ceiling).
        - **25% Parts Pendency:** Percentage of repair tickets waiting on spare parts.

        **Gate Rules**
        - **🟢 GREEN — Scale:** Score `< 35` *and* TAT ≤ your Green limit. Safe to expand marketing and dealers.
        - **🟡 AMBER — Hold & Expand Service:** Score `< 60` *and* TAT ≤ your Amber limit. Add workshop capacity before ramping sales.
        - **🔴 RED — Pause Expansion:** Score `≥ 60` *or* TAT exceeds your Amber limit. Fix repair bottlenecks first.

        **Future v2 Enterprise Roadmap**
        - Role-based access control (Analyst draft vs. TL/Manager approval queue / Maker-Checker workflow), anomaly validation, and database-backed audit logs.
        """
    )
    st.caption(f"Expected CSV columns: `{', '.join(REQUIRED_COLUMNS)}`")