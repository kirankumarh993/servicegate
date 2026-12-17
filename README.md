# ServiceGate — EV Service-Readiness Gate Scorecard

**ServiceGate** is an open-source Python & Streamlit application that turns city-level EV fleet, workshop capacity, repair turnaround time (TAT), and spare-parts pendency data into a **Red / Amber / Green "Go-to-Scale" decision gate**.

Built as the companion implementation to **Challenge 01 (*The Service-Debt Paradox*)** for **Challenge 02 — Build & Contribute (`#ProveItWithIRYS`)**.

## Why ServiceGate?
When hardware deliveries outpace repair capacity, brands accumulate compounding **Service Debt**: rising TAT, parts backlogs, falling trust, and higher customer-acquisition costs. ServiceGate sits *upstream* of marketing and dealer allocation to flag stressed cities before expansion makes them worse.

## Features
- **Modular scoring engine (`src/scoring.py`)** computing Fleet-per-Centre load, a composite 0–100 Service-Debt Score, and concrete expansion actions.
- **CSV Upload & Validation (`src/data.py`)** supporting any custom city-level service dataset, plus a one-click sample CSV template.
- **Interactive City Editor** to edit numbers or add new cities directly in the browser without uploading a file.
- **Interactive Threshold Sliders** for target fleet density and TAT cutoffs.
- **Risk Quadrant Chart** (Fleet Load vs. Repair TAT) + downloadable scored CSV.

## Quickstart
```bash
git clone https://github.com/kirankumarh993/servicegate.git
cd servicegate
pip install -r requirements.txt
streamlit run app.py
```

## License
MIT License — see [LICENSE](LICENSE).
