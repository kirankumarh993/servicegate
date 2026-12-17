"""ServiceGate: User-Friendly EV Service-Readiness Gate Scorecard."""

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data import REQUIRED_COLUMNS, load_sample_data, validate_csv
from src.scoring import compute_city_scores

st.set_page_config(page_title="ServiceGate", page_icon="⚡", layout="wide")

# Header & quick intro
st.title("ServiceGate ⚡")
st.markdown(
    "**Check whether a city's repair network can handle more EV deliveries — in 30 seconds.**  \n"
    "No setup required: explore the sample cities, tweak any number right in the table, or upload your own CSV."
)

# Sidebar controls with plain-English tooltips
with st.sidebar:
    st.header("1. Upload Your Data (Optional)")
    uploaded_file = st.file_uploader(
        "Upload a city-level CSV",
        type=["csv"],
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
    st.header("2. Adjust Gate Rules")
    max_fleet_per_centre = st.slider(
        "Max healthy vehicles per centre",
        min_value=500,
        max_value=1500,
        value=1000,
        step=50,
        help="Target upper limit of active vehicles supported by one service centre.",
    )
    green_tat_limit = st.slider(
        "Green TAT limit (days)",
        min_value=1.0,
        max_value=4.0,
        value=2.5,
        step=0.5,
        help="Cities with average repair turnaround at or below this are eligible to scale.",
    )
    amber_tat_limit = st.slider(
        "Amber TAT limit (days)",
        min_value=3.0,
        max_value=8.0,
        value=5.0,
        step=0.5,
        help="Cities above this turnaround time are automatically flagged RED.",
    )

# Load initial data
if uploaded_file is not None:
    try:
        base_df = pd.read_csv(uploaded_file)
    except Exception:
        st.error("Could not read that file. Please upload a valid UTF-8 CSV file.")
        st.stop()

    is_valid, missing = validate_csv(base_df)
    if not is_valid:
        st.error(
            f"Missing required column(s): **{', '.join(missing)}**. "
            "Download the Sample CSV Template in the sidebar to match the format."
        )
        st.stop()
    data_source_label = f"Uploaded file: {uploaded_file.name}"
else:
    base_df = load_sample_data()
    data_source_label = "Sample dataset (editable in the 'Edit / Add Cities' tab)"

# Clean, guided tabs for any user
tab_dashboard, tab_edit, tab_guide = st.tabs(
    ["Dashboard & Actions", "Edit / Add Cities", "How It Works"]
)

# Let users edit or add rows directly in the UI
with tab_edit:
    st.subheader("Edit City Data Live")
    st.caption(
        "Double-click any cell to change numbers, or click **+** at the bottom to add a new city. "
        "The Dashboard updates automatically."
    )
    edited_df = st.data_editor(
        base_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "city": st.column_config.TextColumn("City", required=True),
            "active_fleet": st.column_config.NumberColumn("Active Vehicles", min_value=0, step=500),
            "service_centres": st.column_config.NumberColumn("Service Centres", min_value=1, step=1),
            "avg_tat_days": st.column_config.NumberColumn("Avg Repair TAT (Days)", min_value=0.0, step=0.5),
            "parts_pendency_pct": st.column_config.NumberColumn("Parts Pendency (%)", min_value=0, max_value=100, step=1),
        },
    )

# Clean empty rows if a user adds a blank row in the editor
working_df = edited_df.dropna(subset=["city"]).copy()
if working_df.empty:
    with tab_dashboard:
        st.warning("Add at least one city in the **Edit / Add Cities** tab to view scores.")
    st.stop()

# Compute scores
results = compute_city_scores(
    working_df,
    max_fleet_per_centre=max_fleet_per_centre,
    green_tat_limit=green_tat_limit,
    amber_tat_limit=amber_tat_limit,
)

# Main dashboard tab
with tab_dashboard:
    st.caption(f"Currently showing: **{data_source_label}**")

    # Summary KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Cities Evaluated", len(results))
    c2.metric("GREEN — Scale", int(results["gate_status"].str.startswith("GREEN").sum()))
    c3.metric("AMBER — Hold", int(results["gate_status"].str.startswith("AMBER").sum()))
    c4.metric("RED — Pause", int(results["gate_status"].str.startswith("RED").sum()))

    st.divider()

    # Optional status filter for quick scanning
    filter_choice = st.segmented_control(
        "Filter cities by gate status",
        options=["All", "GREEN", "AMBER", "RED"],
        default="All",
    )
    if filter_choice and filter_choice != "All":
        filtered_results = results[results["gate_status"].str.startswith(filter_choice)]
    else:
        filtered_results = results

    left, right = st.columns([1.15, 1])

    with left:
        st.subheader("Risk Map: Fleet Load vs. Repair TAT")
        color_map = {
            "GREEN — Scale": "#16a34a",
            "AMBER — Hold & Expand Service": "#d97706",
            "RED — Pause Expansion": "#dc2626",
        }
        fig = px.scatter(
            filtered_results,
            x="fleet_per_centre",
            y="avg_tat_days",
            size="service_debt_score",
            color="gate_status",
            hover_name="city",
            color_discrete_map=color_map,
            labels={
                "fleet_per_centre": "Vehicles per Service Centre",
                "avg_tat_days": "Avg Repair TAT (Days)",
                "gate_status": "Gate Status",
            },
        )
        fig.add_vline(x=max_fleet_per_centre, line_dash="dash", line_color="gray")
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Recommended Actions")
        display_cols = [
            "city",
            "service_debt_score",
            "gate_status",
            "fleet_per_centre",
            "avg_tat_days",
            "recommended_action",
        ]
        st.dataframe(
            filtered_results[display_cols].rename(
                columns={
                    "city": "City",
                    "service_debt_score": "Debt Score",
                    "gate_status": "Gate",
                    "fleet_per_centre": "Fleet / Centre",
                    "avg_tat_days": "Avg TAT (d)",
                    "recommended_action": "Next Action",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.download_button(
        label="Download Scored Report (CSV)",
        data=results.to_csv(index=False).encode("utf-8"),
        file_name="servicegate_scored_cities.csv",
        mime="text/csv",
        type="primary",
    )

# Simple explanation tab
with tab_guide:
    st.subheader("How ServiceGate Scores a City")
    st.markdown(
        """
        ServiceGate combines three operational signals into a **Service-Debt Score (0–100)**, where lower is healthier:

        - **35% Fleet Load:** Active vehicles divided by service centres, compared against your target limit.
        - **40% Repair TAT:** Average turnaround time in days (normalized against a 10-day stress ceiling).
        - **25% Parts Pendency:** Percentage of repair tickets waiting on spare parts.

        **Gate Rules**
        - **GREEN — Scale:** Score `< 35` *and* TAT ≤ your Green limit. Safe to expand marketing and dealers.
        - **AMBER — Hold & Expand Service:** Score `< 60` *and* TAT ≤ your Amber limit. Add workshop capacity before ramping sales.
        - **RED — Pause Expansion:** Score `≥ 60` *or* TAT exceeds your Amber limit. Fix repair bottlenecks first.
        """
    )
    st.caption(f"Expected CSV columns: `{', '.join(REQUIRED_COLUMNS)}`")
