# ServiceGate ⚡ — EV Service-Readiness Gate Scorecard

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app/)
[![CI](https://github.com/kirankumarh993/servicegate/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kirankumarh993/servicegate/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)
![Tests: 16 passing](https://img.shields.io/badge/tests-16%20passing-brightgreen.svg)

**Live App:** [servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app](https://servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app/)
**Demo Video (1:37, narrated):** [Watch on LinkedIn](https://lnkd.in/p/dDYqUUZb) · [Backup on Google Drive](https://drive.google.com/file/d/1t6MVQiRh5xx-x66OQEwqB_SeZb-i7kCy/view?usp=sharing)
**Release:** [ServiceGate v4.0](https://github.com/kirankumarh993/servicegate/releases/tag/v4.0)

**ServiceGate** is an open-source Python & Streamlit decision-gate scorecard that tells EV operations, service, and growth teams whether a city's repair network can safely absorb more vehicle deliveries—before ramping sales.

Built as the open-source companion implementation to **Challenge 01 (*The Service-Debt Paradox*)** for **Challenge 02 — Build & Contribute**.

---

## Why ServiceGate?

When EV brands scale deliveries faster than workshop capacity, they accumulate compounding **Service Debt**: rising repair turnaround times (TAT), parts backlogs, and eroding customer trust. Most dashboards only report damage after it happens. ServiceGate sits *upstream* as a pre-expansion safety valve—converting city-level fleet size, workshop count, repair TAT, and spare-parts pendency into a transparent **0–100 Service-Debt Score** and an actionable **Red / Amber / Green scaling gate**.

### Market Context & Opportunity Sizing (India E2W, 2026)

India's electric two-wheeler (E2W) category hit a scale inflection in 2026, making service-network capacity a core growth constraint rather than a back-office metric:

- **Market scale & momentum:** India recorded **1,401,663** E2W retail registrations in FY26 (+21.8% YoY vs. 1,150,000 in FY25) per [Vahan / Marqstats](https://marqstats.com/reports/india-electric-scooter-motorcycle-market/), then reached **2,022,219** units across Jan–Nov 2026 (+50.7% above full-year 2025, including 223,556 units in Nov 2026, ~+79% YoY) per [Vahan / Autofy](https://autofystore.com/blogs/featured-blogs/electric-two-wheeler-sales-november-2026-brand-wise-india). The electric scooter & motorcycle market is valued at **USD 3.9 billion in 2025** and projected to reach **USD 14.6 billion by 2030 (30.25% CAGR)** per [Marqstats](https://marqstats.com/reports/india-electric-scooter-motorcycle-market/).
- **Primary-filing proof of Service Debt:**
  - **Ather Energy (FY26):** Grew volumes **69% YoY to 262,942 units** (FY25: 155,394), expanded authorised service centres **277 → 548** (and experience centres **351 → 700**), and reported **₹60.35 crore** in Cash Flow warranty cost (FY25: ₹60.17 crore) alongside a **₹146.17 crore** closing Note 17 warranty provision (`₹30.21 cr` non-current + `₹115.96 cr` current) ([Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf)).
  - **Ola Electric (FY26):** Delivered **173,794 units** in FY26 (20,256 in Q4 FY26), then executed a service reset—cutting average turnaround time **88%** (~9 days in Oct 2025 → nearly 1 day in Mar 2026), backlog **14 → 6 days**, parts pendency **−69%** (Oct–Apr), and lifting same-day closures to nearly **87%** ([Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf), [Autocar Pro](https://www.autocarpro.in/news/ola-electric-calls-fy26-a-reset-year-bets-on-volume-recovery-in-fy27-132712)). Over H1 2026 (Jan–Jun), Ola's registrations fell **44.1% YoY** (118,032 → 65,999; market share 18.6% → 6.8%) while TVS, Bajaj, Ather, and Hero captured **95.6%** of incremental industry registrations ([IndusEV](https://www.indusev.com/news/ola-electric-is-changing-how-it-sells-scooters-why-the-dealer-move-matters-after-its-market-share-slide/)).
- **Why this matters:** OEM disclosures report national totals, hiding overloaded workshops at the city level. ServiceGate acts as a pre-expansion gate *before* Service Debt turns into multi-day backlogs and lost market share.

### Core Scoring Formula (Weights: 35 / 40 / 25)

```text
Service-Debt Score (0–100, lower is healthier)
  = 0.35 × Fleet Load Risk   (active_fleet / service_centres vs. 2× target limit, capped 0–100)
  + 0.40 × Repair TAT Risk   (avg_tat_days / 10 days, capped 0–100)
  + 0.25 × Parts Pendency    (parts_pendency_pct, capped 0–100)
```

| Gate Status | Rule | Meaning |
| --- | --- | --- |
| **🟢 GREEN — Scale** | Score `< 35` **and** TAT `<=` Green limit | Safe to expand marketing and dealer allocation |
| **🟡 AMBER — Hold & Expand Service** | Score `< 60` **and** TAT `<=` Amber limit | Add workshop capacity before ramping sales |
| **🔴 RED — Pause Expansion** | Score `>= 60` **or** TAT `>` Amber limit **or** `service_centres == 0` with `active_fleet > 0` | Fix repair bottlenecks immediately (zero-workshop floor: `60.0`) |

---

## Architecture & Stateful Audit Blackboard

Instead of discarding intermediate reasoning on every Streamlit rerun, ServiceGate includes an append-only, provenance-tracked **`StatefulBlackboard`** (`src/blackboard.py`) modeled on the persistent blackboard pattern in [Irys Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms):

```text
CSV Upload / Live Editor / Sample Data
              │
              ▼
   src/data.py  (clean_and_validate_df)
   Schema, bounds, finiteness, whole-number & case-insensitive duplicate checks
              │
              ▼
   src/scoring.py  (compute_city_scores)
   35/40/25 formula, TAT overrides, zero-workshop RED floor (60.0), action copy
              │
              ▼
   src/blackboard.py  (StatefulBlackboard)
   SHA-256 deduplicated iterations · immutable typed entries
   (strategy → observation → calculation → analysis → gap)
   Targeted signals (open → addressed / expired) · verified evidence_refs
              │
              ▼
   app.py  (5-Tab Streamlit UI)
   Dashboard & Actions │ Edit / Add Cities │ What-If Simulator │ Audit Blackboard │ How It Works
```

- **Strict provenance:** Every entry verifies its upstream `evidence_refs` IDs exist before appending (`ValueError` on broken links) and uses frozen dataclasses to prevent mutation.
- **Deterministic deduplication:** A SHA-256 state fingerprint prevents Streamlit reruns from flooding the log unless data or policy thresholds change.
- **Signal lifecycle:** Policy or data changes increment the iteration and mark prior unresolved questions `expired`; logging an improving scenario from the **What-If Simulator** marks that city's open signal `addressed` with a linked calculation reference.
- **Interactive lineage tracer & export:** Walk any entry backward to its `strategy` root directly inside the **Audit Blackboard** tab and export JSON (`servicegate.stateful_blackboard.v1`) or CSV audit logs.

---

## IRYS Web-Platform Case Study & 3-Tool Benchmark

Irys Web (`Free Preview`) does not expose self-serve API keys on the preview tier, so rather than simulating a fake API call, this repository pairs the local `StatefulBlackboard` architecture with a reproducible **cross-tool extraction benchmark** on real FY26 Indian E2W filings ([Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf) and [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)).

### IRYS Workbench: `Quick` vs. `Thorough`

| Dimension | IRYS `Quick` Mode | IRYS `Thorough` Mode |
| --- | --- | --- |
| **Hallucination check** | Passed (`NOT_DISCLOSED` used honestly) | Passed (`NOT_DISCLOSED` used honestly) |
| **Citation hygiene** | 5 refs listed; skipped `[4]`, generic section label | 7 refs listed (3 repeat one section); exact MD&A label |
| **Strict numeric CSV compliance** | **Failed** — put `"nearly 1 (March 2026)"` in numeric `avg_tat_days` | **Passed** — kept `"NOT_DISCLOSED"` with caveat |
| **ServiceGate validator result** | Caught & rejected by `clean_and_validate_df()` | Safe to flag as unscorable pending city-level CSV |

### 3-Tool Cross-Comparison (Same Prompt & Two FY26 Filings, Dec 22, 2026)

| Dimension | IRYS `Quick` | IRYS `Thorough` | ChatGPT | Gemini (URL/snippet read)* |
| --- | --- | --- | --- | --- |
| **Hallucination check** | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`; flagged unread pages) |
| **Strict numeric CSV compliance** | **Failed** (`"nearly 1 (March 2026)"`) | **Passed** (`NOT_DISCLOSED`) | **Failed** (`~1` in `avg_tat_days`) | **Passed** (`NOT_DISCLOSED` for Ola; `60.35` for Ather) |
| **Ather warranty basis accuracy** | Cash Flow `60.35` only (missed FY25 `60.17` & Note 17) | Cash Flow `60.35` only (missed FY25 `60.17` & Note 17) | Note 17 `+65.09` / `−66.77` / closing `146.17` (missed `+6.39`, `−0.54` & Cash Flow `60.35`) | Cash Flow `60.35` (`FY25: 60.17`), **but** missed `₹115.96 cr` current provision (**79.3%** of `146.17`) |
| **ServiceGate validator verdict** | Rejected by `clean_and_validate_df()` | Safe (unscorable) | Rejected by `clean_and_validate_df()` | Safe (`60.35` accepted pending basis review) |

*\*Gemini ran via linked URLs (no direct PDF upload) and disclosed PDF rendering truncation after Ather PDF p. 5, falling back to document-scoped snippets.*

Key finding: even high-discipline extraction of public corporate filings yields national totals and directional improvements (not city-level fleet load, workshop count, repair TAT, or ending parts pendency %), and **2 of 4 runs broke strict CSV typing** in the same column (`avg_tat_days`). Full prompt, raw CSV outputs, independent verification notes (clarifying Ather's Cash Flow `₹60.35 cr` FY26 vs. `₹60.17 cr` FY25 warranty cost alongside Note 17's `₹146.17 cr` closing provision, plus Ola's separate Q4 FY26 Shareholders' Letter `₹59 cr` figure), and the complete 3-tool scorecard are documented in [`docs/irys_benchmark.md`](docs/irys_benchmark.md).

---

## Sample Portfolio Results (Balanced Preset: `1,000` EVs/centre, Green `2.5d`, Amber `5.0d`)

*Illustrative modeled 6-city dataset shipped with the app for zero-setup exploration.*

| City | Service-Debt Score | Gate Status |
| --- | --- | --- |
| Lucknow | `78.5` | 🔴 RED — Pause Expansion |
| Jaipur | `71.0` | 🔴 RED — Pause Expansion |
| Pune | `52.0` | 🔴 RED — Pause Expansion |
| Hyderabad | `36.9` | 🟡 AMBER — Hold & Expand Service |
| Chennai | `27.1` | 🟢 GREEN — Scale |
| Bengaluru | `23.7` | 🟢 GREEN — Scale |

Quick sidebar policy presets (**Balanced**, **Growth**, **Strict**) shift the thresholds and re-evaluate every gate and blackboard iteration instantaneously.

---

## Expected CSV Schema

Upload any UTF-8 CSV containing these five required columns (extra columns are safely ignored; blank city rows are dropped):

```csv
city,active_fleet,service_centres,avg_tat_days,parts_pendency_pct
Bengaluru,42000,48,1.6,8
Pune,31000,22,5.2,26
```

Validation rules enforced centrally in `src/data.py`:
- Case-insensitive duplicate city names are rejected.
- `active_fleet` (`>= 0`) and `service_centres` (`>= 1`) must be finite whole numbers.
- `avg_tat_days` (`>= 0`) must be finite numeric.
- `parts_pendency_pct` must be finite numeric between `0` and `100`.

*(Direct callers of `src/scoring.py:compute_city_scores()` can still pass `service_centres = 0`; any city with active vehicles and zero workshops is automatically forced **RED** with a score floor of `60.0`.)*

---

## Run Locally & Verify Tests

```bash
git clone [https://github.com/kirankumarh993/servicegate.git](https://github.com/kirankumarh993/servicegate.git)
cd servicegate
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
streamlit run app.py
```

Run the exact checks enforced by GitHub Actions (`.github/workflows/ci.yml` on Python `3.13`):

```bash
python -m compileall -q app.py src tests
python -m pytest -v
```

- **`tests/test_scoring.py` (10 tests):** schema checks, blank-row filtering, invalid/duplicate/infinite/fractional input rejection, Balanced/Growth/Strict presets, exact formula caps, TAT overrides, parts-pendency action wording (`< 15%` vs `>= 15%`), and zero-workshop `RED` floor.
- **`tests/test_blackboard.py` (6 tests):** provenance chain validity, SHA-256 deduplication, simulation signal resolution, iteration bump + signal expiry on policy changes, zero-workshop / all-GREEN portfolios, and immutability / validation / JSON & DataFrame exports.
- **CI Supply-Chain & Quality Gates:** GitHub Actions runs with `contents: read`, concurrency cancellation, and a 5-minute timeout, installing from SHA-256 hash-locked `requirements-ci.lock` (`972` hashes) via `pip install --require-hashes --only-binary :all:`. PR #1 passed the SonarCloud Quality Gate with `0` New issues, `0` Security Hotspots, and `0.0%` Duplication on New Code.

---

## Honest Limitations & Roadmap

- **Illustrative default data:** The bundled 6-city dataset is modeled demo data, not live OEM telemetry.
- **Session-scoped blackboard:** Audit state lives in `st.session_state` during a browser session; download the JSON or CSV log to persist across sessions.
- **No external LLM API calls:** Because Irys preview access has no self-serve API key, there is no live API connector inside `app.py`.
- **Planned v5:** Role-based Maker-Checker workflow (analyst draft vs. manager approval), optional long-context ingestion adapter once public API access opens, and database-backed audit logs.

---

## Project Structure

```text
servicegate/
├── .devcontainer/             # Dev container configuration
├── .github/workflows/ci.yml   # GitHub Actions CI (hash-locked install, syntax check & pytest on Python 3.13)
├── .streamlit/                # Streamlit theme & UI configuration
├── docs/irys_benchmark.md     # Reproducible FY26 Ather vs. Ola 3-tool extraction benchmark
├── src/
│   ├── __init__.py
│   ├── data.py                # Sample dataset & centralized CSV validation
│   ├── scoring.py             # 35/40/25 Service-Debt formula & R/A/G gate engine
│   └── blackboard.py          # Append-only StatefulBlackboard with provenance & signals
├── tests/
│   ├── test_scoring.py        # 10 validation & scoring unit tests
│   └── test_blackboard.py     # 6 blackboard provenance & lifecycle unit tests
├── app.py                     # 5-tab Streamlit application
├── requirements.txt           # Runtime deps (Streamlit Community Cloud)
├── requirements-dev.txt       # Dev/test deps (pytest>=9.0.0)
├── requirements-ci.lock       # SHA-256 hash-locked CI dependency lockfile (972 hashes)
├── .gitignore
├── LICENSE                    # MIT License
└── README.md
```

## License

Released under the [MIT License](LICENSE).
