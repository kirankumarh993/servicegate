# ServiceGate ⚡ — EV Service-Readiness Gate Scorecard

**ServiceGate** is an open-source Python & Streamlit application that turns city-level EV fleet size, workshop capacity, repair turnaround time (TAT), and spare-parts pendency into a **Red / Amber / Green "Go-to-Scale" decision gate**.

Built as the companion implementation to **Challenge 01 (*The Service-Debt Paradox*)** for **Challenge 02 — Build & Contribute (`#ProveItWithIRYS`)**.

- **Live App:** `[Paste your live Streamlit Cloud URL here]`

## Why ServiceGate?
When EV deliveries outpace repair capacity, brands accumulate compounding **Service Debt**: rising TAT, spare-parts backlogs, falling trust, and higher customer-acquisition costs. ServiceGate sits *upstream* of marketing and dealer allocation to flag overloaded cities before expansion makes bottlenecks worse.

## Key Features
- **Executive Dashboard:** KPI cards, summary banner, status filter pills, city search, and a full-width **Recommended Actions** table with CSV export.
- **Visual Analytics:** Ranked horizontal **Service-Debt Score** bar chart, **Portfolio Gate Split** donut chart, and **Fleet Load vs. Repair TAT** risk map.
- **Quick Policy Presets & Guarded Gate Rules:** One-click **Balanced / Growth / Strict** sidebar presets plus sliders with automatic `Green < Amber` TAT validation.
- **Live City Editor:** Edit rows in-browser, add new cities, delete cities with toast confirmations, or reset cleanly to the 6 sample Indian E2W cities.
- **CSV Upload & Validation:** Upload any custom city-level CSV (with a downloadable template) and get readable errors for missing columns, non-numeric entries, blank values, negative numbers, or `0` service centres.
- **What-If Capacity Simulator:** Test adding service centres, cutting TAT, and reducing parts pendency for any city with dynamic explanations showing what it takes to flip **RED → AMBER → GREEN**.

## How Scoring Works
ServiceGate combines three normalized operational signals into a **Service-Debt Score (0–100)**, where lower is healthier:

| Signal | Weight | Normalization |
| :--- | :---: | :--- |
| **Fleet Load** (`active_fleet / service_centres`) | **35%** | Compared against `2 × max_fleet_per_centre` (capped at 100) |
| **Repair TAT** (`avg_tat_days`) | **40%** | Divided by a 10-day stress ceiling (capped at 100) |
| **Parts Pendency** (`parts_pendency_pct`) | **25%** | Percentage of repair tickets waiting on parts (0–100) |

**Gate Rules**
- **🟢 GREEN — Scale:** Score `< 35` *and* TAT ≤ Green limit. Safe to expand marketing and dealer allocation.
- **🟡 AMBER — Hold & Expand Service:** Score `< 60` *and* TAT ≤ Amber limit. Add workshop capacity before ramping sales.
- **🔴 RED — Pause Expansion:** Score `≥ 60` *or* TAT exceeds Amber limit. Resolve repair bottlenecks first.

## Project Structure
```text
servicegate/
├── .streamlit/
│   └── config.toml     # Custom theme palette
├── src/
│   ├── __init__.py
│   ├── data.py         # Sample dataset, required columns & schema validation
│   └── scoring.py      # Service-Debt formula, RAG gates & action advice
├── app.py              # Streamlit UI, CSV validation, charts & What-If simulator
├── requirements.txt    # Python dependencies (Streamlit >= 1.40.0)
├── README.md
└── LICENSE