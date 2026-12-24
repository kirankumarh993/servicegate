# ServiceGate ⚡ — EV Service-Readiness Gate Scorecard

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app/)
[![CI](https://github.com/kirankumarh993/servicegate/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kirankumarh993/servicegate/actions/workflows/ci.yml)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)
![Tests: 30 passing](https://img.shields.io/badge/tests-30%20passing-brightgreen.svg)

**Live App:** [servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app](https://servicegate-7duyz5rrb6qw8zeo45w3e2.streamlit.app/)  
**Demo Video (1:37, narrated):** [Watch on LinkedIn](https://lnkd.in/p/dDYqUUZb) · [Backup on Google Drive](https://drive.google.com/file/d/1t6MVQiRh5xx-x66OQEwqB_SeZb-i7kCy/view?usp=sharing)  
**Release:** [ServiceGate v4.2](https://github.com/kirankumarh993/servicegate/releases/tag/v4.2)

**ServiceGate** is an open-source Python & Streamlit decision-gate scorecard that tells EV operations, service, and growth teams whether a city's repair network can safely absorb more vehicle deliveries—before ramping sales.

Built as the open-source companion implementation to **Challenge 01 (*The Service-Debt Paradox*)** for **Challenge 02 — Build & Contribute**.

---

## Why ServiceGate?

When EV brands scale deliveries faster than workshop capacity, they accumulate compounding **Service Debt**: rising repair turnaround times (TAT), parts backlogs, and eroding customer trust. Most dashboards only report damage after it happens. ServiceGate sits *upstream* as a pre-expansion safety valve—converting city-level fleet size, workshop count, repair TAT, and spare-parts pendency into a transparent **0–100 Service-Debt Score** and an actionable **Red / Amber / Green scaling gate**.

### Market Context, Target Buyers & Opportunity Sizing (India E2W, Dec 2026)

India's electric two-wheeler (E2W) category accelerated sharply through late 2026, turning after-sales workshop capacity into a strategic growth constraint:

- **Market scale & H2 2026 surge:** India recorded **1,401,663** E2W retail registrations in FY26 (~+21.9% YoY vs. ~1,150,000 in FY25) per [Vahan / Marqstats](https://marqstats.com/reports/india-electric-scooter-motorcycle-market/), then surged past **2,022,219** units across Jan–Nov 2026 (+50.7% above full-year 2025) as monthly demand jumped in H2 (Oct: **225,557**; Nov: **223,556**, ~+79.2% YoY) per [Vahan / Autofy (Dec 1 pull)](https://autofystore.com/blogs/featured-blogs/electric-two-wheeler-sales-november-2026-brand-wise-india) *(~0.1% variance vs. Dec 2 pull of 223,779 on [GaadiWaadi](https://gaadiwaadi.com/top-10-electric-two-wheeler-brands-nov-2026-tvs-bajaj-ather-vida-ola/) and [AutoPunditz](https://www.autopunditz.com/post/electric-two-wheeler-sales-november-2026) as late RTO entries sync)*. As underlying industry context (*not* ServiceGate's software TAM), the Indian electric scooter & motorcycle market is valued at **USD 3.9B (2025)** → **USD 14.6B (2030, ~30.25% CAGR)** per [Marqstats](https://marqstats.com/reports/india-electric-scooter-motorcycle-market/).
- **Primary-filing & Vahan proof of Service Debt (through Nov 2026):**
  - **Ather Energy (FY26):** Grew volumes **~69.2% YoY to 262,942 units** (FY25: 155,394; Rizta: 199,134; 450 series: 63,808), doubled authorised service centres **277 → 548** (and experience centres **351 → 700**), and reported **₹60.35 crore** in Cash Flow warranty cost (FY25: ₹60.17 crore) alongside a **₹146.17 crore** closing Note 17 warranty provision (`₹30.21 cr` non-current + `₹115.96 cr` current) ([Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf)).
  - **Ola Electric (FY26 → Nov 2026):** Delivered **173,794 units** in FY26 (`20,256` Q4 FY26), then cut average TAT **88%** (~9d Oct 2025 → nearly 1d Mar 2026), backlog **14 → 6d**, parts pendency **−69%** (Oct–Apr), and lifted same-day closures to nearly **87%** ([Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)). By **Nov 2026**, Ola dropped to **#6 at 8,771 units (3.9% share, −28.1% MoM)**—behind TVS (`58,656`), Bajaj (`52,342`), Ather (`32,758`), Hero Vida (`28,019`), and Greaves (`12,674`)—and its Jan–Nov tally fell **~34% YoY to 128,913** (vs. `195,142` in Jan–Nov 2025; **6.4% share vs. 15.8% a year earlier**) ([Autofy](https://autofystore.com/blogs/featured-blogs/electric-two-wheeler-sales-november-2026-brand-wise-india), [StartupFeed](https://startupfeed.in/ola-electric-out-of-e2w-top-5-november-2026/), [All India EV](https://allindiaev.com/india-ev-registrations-2026-reach-record-highs/), [YourStory / DailyHunt](https://m.dailyhunt.in/news/india/english/yourstory-epaper-yourstory/ev+market+sees+record+sales+in+2026+driven+by+legacy+brands+but+speed+bumps+persist-newsid-n2000738455)). *Important channel caveat:* per its [Q2 FY27 earnings call transcript (GuruFocus)](https://www.gurufocus.com/stock/BOM:544225/transcripts/9195634) and [StartupFeed](https://startupfeed.in/ola-electric-out-of-e2w-top-5-november-2026/), Ola stopped taking orders at company-owned stores on Nov 1, moved toward closing most company stores, and shifted to a dealer-led model (**255 partners / 319 stores** as of Nov 8; targeting `~450` Dec / `700` Mar 2027), which overlapped with and compounded the November volume dip.
- **Target buyers & why this fits:** ServiceGate targets **internal OEM after-sales/expansion teams, multi-brand EV dealership groups, and commercial EV fleet operators**—the groups that actually hold city-level bay, TAT, and SKU-pendency exports that public filings omit.

### Core Scoring Formula (Configurable Baseline Weights: 35 / 40 / 25)

```text
Service-Debt Score (0–100, lower is healthier)
  = 0.35 × Fleet Load Risk   (active_fleet / service_centres vs. 2× target limit, capped 0–100)
  + 0.40 × Repair TAT Risk   (avg_tat_days / 10 days, capped 0–100)
  + 0.25 × Parts Pendency    (parts_pendency_pct, capped 0–100)
```
*Note: `35 / 40 / 25`, the `10`-day TAT cap, and the `60.0` zero-workshop floor are transparent heuristic defaults (weighting Repair TAT highest as the most customer-visible bottleneck), not empirically fitted weights.*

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
   src/scoring.py  (compute_city_scores + solve_min_interventions)
   35/40/25 formula, TAT overrides, zero-workshop RED floor (60.0), verified min-fix solver
              │
              ▼
   src/blackboard.py  (StatefulBlackboard)
   Full SHA-256 deduplicated iterations · immutable entries & frozen signals
   (strategy → observation → calculation → analysis → gap)
   Targeted signals (open → addressed / expired) · verified evidence_refs · JSON I/O
              │
              ▼
   app.py  (6-Tab Streamlit UI) + src/cli.py
   Dashboard & Actions │ Edit / Add Cities │ What-If Simulator │ AI Guardrail Lab │ Audit Blackboard │ How It Works
```

- **Strict provenance:** Every entry verifies its upstream `evidence_refs` IDs exist before appending (`ValueError` on broken links) and both entries and signals use frozen dataclasses to prevent mutation.
- **Deterministic deduplication:** A full 64-char SHA-256 state fingerprint prevents Streamlit reruns from flooding the log unless data or policy thresholds change.
- **Signal lifecycle:** Policy or data changes increment the iteration and mark prior unresolved questions `expired`; logging an improving scenario from the **What-If Simulator** marks that city's current-iteration open signal `addressed` with a linked calculation reference.
- **Interactive lineage tracer, reload & bridge export:** Walk any entry backward to its `strategy` root directly inside the **Audit Blackboard** tab, export/resume JSON (`servicegate.stateful_blackboard.v1`), or export the Irys bridge envelope (`servicegate.irys_swarms_bridge.v1`).

---

## IRYS Web-Platform Case Study & 3-Tool Benchmark

Irys Web (`Free Preview`) does not expose self-serve API keys on the preview tier, so rather than simulating a fake API call, this repository pairs the local `StatefulBlackboard` architecture with a reproducible **cross-tool extraction case study** on real FY26 Indian E2W filings ([Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf) and [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)).

### IRYS Workbench: `Quick` vs. `Thorough`

| Dimension | IRYS `Quick` Mode | IRYS `Thorough` Mode |
| --- | --- | --- |
| **Hallucination check** | Passed (`NOT_DISCLOSED` used honestly) | Passed (`NOT_DISCLOSED` used honestly) |
| **Citation hygiene** | 5 refs listed; skipped `[4]`, generic section label | 7 refs listed (3 repeat one section); exact MD&A label |
| **Strict numeric CSV compliance** | **Failed** — put `"nearly 1 (March 2026)"` in numeric `avg_tat_days` | **Passed** — kept `"NOT_DISCLOSED"` with caveat |
| **ServiceGate validator result** | Caught & rejected by `clean_and_validate_df()` | Safe to flag as unscorable pending city-level CSV |

### 3-Tool Cross-Comparison (5 Runs, Same Prompt & Two FY26 Filings, Dec 22, 2026)

| Dimension | IRYS `Quick` | IRYS `Thorough` | ChatGPT (PDF upload) | Gemini (URL/snippet) | Gemini (direct PDF)* |
| --- | --- | --- | --- | --- | --- |
| **Hallucination check** | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (flagged p. 127 cutoff) |
| **Strict numeric CSV** | **Failed** (`"nearly 1 (March 2026)"`) | **Passed** (`NOT_DISCLOSED`) | **Failed** (`~1` in `avg_tat_days`) | **Passed** (`NOT_DISCLOSED` / `60.35`) | **Passed** (`NOT_DISCLOSED` / `60.35`) |
| **Ather warranty precision** | `60.35` only (missed FY25 & Note 17) | `60.35` only (missed FY25 & Note 17) | Note 17 `+65.09`/`−66.77`/`146.17` (missed `+6.39`, `−0.54`, `60.35`) | `60.35` (`FY25: 60.17`), missed `115.96` Current (**79.3%**) | `60.35` (`FY25: 60.17`); flagged Note 1.3.8 cutoff (no Note 17 claim) |
| **Validator verdict** | Rejected (`clean_and_validate_df()`) | Safe (unscorable) | Rejected (`clean_and_validate_df()`) | Safe (basis review) | Safe (basis review) |

*\*In the direct-PDF upload run, `Annual-Report-FY-25-26.pdf` ended at 98 PDF pages / printed p. 127 (mid-Note 1.3.8), omitting Notes 2–52 including Note 17; Gemini flagged that truncation rather than guessing.*

Key finding (`n = 1` prompt case study): **2 of 5 runs broke strict CSV typing** in the exact same column (`avg_tat_days`), while Gemini's URL/snippet run dropped `79.3%` (`₹115.96 cr`) of Ather's closing warranty provision and its direct-PDF run caught a real p. 127 document cutoff. Full prompt, raw CSVs, Ather FY26/FY25 + Note 17 verification, and Ola's separate `₹59 cr` Shareholders' Letter check are in [`docs/irys_benchmark.md`](docs/irys_benchmark.md).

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

Validation rules enforced centrally in `src/data.py` (for both CSV uploads and live edits in **Edit / Add Cities**):
- Case-insensitive duplicate city names are rejected.
- `active_fleet` (`>= 0`) and `service_centres` (`>= 0`) must be finite whole numbers (booleans rejected; valid Excel thousands-separator commas normalized; UTF-8 BOM `utf-8-sig` supported). Any city with `service_centres = 0` and `active_fleet > 0` is automatically forced **RED** with a score floor of `60.0`.
- `avg_tat_days` (`>= 0`) must be finite numeric.
- `parts_pendency_pct` must be finite numeric between `0` and `100`.
- Same-filename re-uploads are detected via full SHA-256 content signatures, and invalid uploads show an inline error without blanking out the rest of the app.

---

## Run Locally & Verify Tests

```bash
git clone https://github.com/kirankumarh993/servicegate.git
cd servicegate
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
streamlit run app.py
```

Headless CLI (`src/cli.py`) for scoring, minimum-intervention solving, fixture auditing, and resuming saved blackboard JSON snapshots:

```bash
python -m src.cli score - --solve --save-board audit.json
python -m src.cli audit-fixtures
python -m src.cli audit-extraction extracted.csv --save-board audit.json
python -m src.cli inspect-board audit.json --swarms-bridge
```

Run the exact checks enforced by GitHub Actions (`.github/workflows/ci.yml` on Python `3.13`):

```bash
python -m compileall -q app.py src tests
python -m pytest -v
```

- **`tests/test_scoring.py` (17 tests):** schema checks, blank-row filtering, boolean/malformed/duplicate/infinite/fractional rejection, Excel thousands-comma parsing, `service_centres = 0` acceptance & `RED` floor, upload SHA-256 signature, UTF-8 BOM reading, 5-fixture extraction audit replay + basis warnings, policy validation, and verified minimum-intervention solver checks.
- **`tests/test_blackboard.py` (10 tests):** provenance chain validity, full 64-char SHA-256 deduplication, simulation DAG chaining strictly to `gate_evaluator`, no-op rejection, iteration bump + signal expiry, zero-workshop / all-GREEN portfolios, immutable entry/signal validation, JSON round-trip & corruption rejection, extraction audit logging, and Irys swarms bridge export.
- **`tests/test_cli_and_note17.py` (3 tests):** Ather Note 17 roll-forward arithmetic (`146.17` cr; `79.3%` current), frozen `BlackboardSignal` / full SHA-256 / mid-TAT RED gap blocker checks, and headless CLI end-to-end save/resume/bridge export.
- **CI Supply-Chain & Quality Gates:** GitHub Actions runs with `contents: read`, concurrency cancellation, and a 5-minute timeout, installing from SHA-256 hash-locked `requirements-ci.lock` (`972` hashes) via `pip install --require-hashes --only-binary :all:`.

---

## Honest Limitations & Roadmap

- **Illustrative default data:** The bundled 6-city dataset is modeled demo data, not live OEM telemetry.
- **File-based persistence:** Audit state lives in `st.session_state` during a browser session; download/re-upload the JSON audit log (or use `src/cli.py --save-board`) to persist across sessions.
- **No external LLM API calls:** Because Irys preview access has no self-serve API key, there is no live API connector inside `app.py`; instead, **AI Guardrail Lab** deterministically validates pasted LLM CSV outputs.
- **Planned v5:** Role-based Maker-Checker workflow (analyst draft vs. manager approval), optional long-context ingestion adapter once public API access opens, and database-backed audit logs.

---

## Irys Stateful Swarms Bridge (`v4.2`)

- **Adapter:** `src/swarms_export.py` (`to_irys_swarms_snapshot`, `to_irys_swarms_json`) exports `servicegate.stateful_blackboard.v1` entries, immutable signals, `supports` provenance links, and `BENCHMARK` guardrail audits into the `servicegate.irys_swarms_bridge.v1` envelope—now downloadable directly from the **Audit Blackboard** tab and `src/cli.py inspect-board --swarms-bridge`.
- **Sample artifact:** `docs/artifacts/irys_swarms_sample.json` (regenerated cleanly from the 6-city sample portfolio + IRYS Quick Mode audit).

## Project Structure

```text
servicegate/
├── .devcontainer/             # Dev container configuration
├── .github/workflows/ci.yml   # GitHub Actions CI (hash-locked install, syntax check & pytest on Python 3.13)
├── .streamlit/                # Streamlit theme & UI configuration
├── docs/
│   ├── artifacts/
│   │   └── irys_swarms_sample.json  # Sample FY26 bridge snapshot export
│   └── irys_benchmark.md      # Reproducible FY26 Ather vs. Ola 5-run (3-tool) case study
├── src/
│   ├── __init__.py
│   ├── data.py                # Sample dataset, hardened CSV validation, 5 fixtures & Note 17 verifier
│   ├── scoring.py             # 35/40/25 Service-Debt formula, R/A/G gates & minimum-fix solver
│   ├── blackboard.py          # Immutable entry/signal StatefulBlackboard with full SHA-256 & JSON I/O
│   ├── swarms_export.py       # Irys Stateful Swarms JSON bridge adapter
│   └── cli.py                 # Headless CLI (score, solve, audit-fixtures, audit-extraction, inspect-board)
├── tests/
│   ├── test_scoring.py        # 17 validation, scoring, solver & audit-fixture unit tests
│   ├── test_blackboard.py     # 10 blackboard DAG, immutability, persistence & bridge unit tests
│   └── test_cli_and_note17.py # 3 Note 17, frozen-signal, mid-TAT gap & CLI unit tests
├── app.py                     # 6-tab Streamlit application
├── requirements.txt           # Runtime deps (Streamlit Community Cloud)
├── requirements-dev.txt       # Dev/test deps (pytest>=9.0.0)
├── requirements-ci.lock       # SHA-256 hash-locked CI dependency lockfile (972 hashes)
├── .gitignore
├── LICENSE                    # MIT License
└── README.md
```

## License

Released under the [MIT License](LICENSE).
