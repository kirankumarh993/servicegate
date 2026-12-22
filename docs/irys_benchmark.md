# IRYS Web-Platform Extraction Benchmark (FY26 Indian E2W Filings)

**Date run:** December 21, 2026 (Cross-tool runs: December 22, 2026)  
**Tool:** Irys Web Platform (`Free Preview` Workbench — no self-serve API keys available on this tier)  
**Documents attached in Workbench:**
- `Annual-Report-FY-25-26.pdf` — [Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf)
- `Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf` — [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)

> **Why this benchmark exists:** Real EV operations teams rarely start with clean city-level CSVs. This experiment tested whether an LLM document workbench (`Quick` vs. `Thorough`)—and two general-purpose AI tools (**ChatGPT** and **Gemini**)—can extract structured inputs for **ServiceGate** strictly from primary corporate filings **without hallucinating missing metrics** or breaking downstream CSV schemas.

---

## Prompt Used (Identical Across Runs)

```text
Using ONLY the uploaded Ather Energy and Ola Electric FY26 documents already in this chat, extract a structured operational benchmark table for a service-readiness scorecard (ServiceGate). Do NOT estimate, extrapolate, or fill gaps from memory. Write "NOT_DISCLOSED" for any metric not explicitly stated in the documents.

1. Output a Markdown table with columns: Metric | Ather Energy (FY26) | Ola Electric (FY26) | Exact Source / Page or Section Citation
   Include: Total FY26 deliveries / units sold, Active cumulative fleet, Total authorised service centres (end of FY26), Average repair TAT (days), Spare-parts pendency (%), Warranty / service repair cost (Rs crore), and explicit operational quotes/admissions on backlogs, capacity, or parts shortages.
2. Output a strict 2-row CSV block using ONLY explicitly disclosed values (write NOT_DISCLOSED if missing):
   company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
3. List every metric marked NOT_DISCLOSED and explain why ServiceGate cannot safely auto-score those rows without city-level workshop data.
```

---

## `Quick` vs. `Thorough` Head-to-Head Results

| Evaluation Dimension | IRYS `Quick` Mode | IRYS `Thorough` Mode |
| --- | --- | --- |
| **Recorded timing** | `0:37` reasoning total (`20.8s` document review across 3 steps); output timestamp `8:14 PM IST` | Reasoning timer not captured; output timestamp `8:16 PM IST` |
| **Citation count & hygiene** | 5 citations listed, **skipped `[4]`** (`[1], [2], [3], [5], [6]`); used generic label *"operational discussion"* | 7 citations (`[1]`–`[7]`), though `[4]`, `[5]`, and `[7]` repeat the same section; named exact section *"Management Discussion & Analysis"* |
| **Zero-hallucination check** | Passed — did not invent missing fleet, TAT, parts %, or Ola warranty figures | Passed — did not invent missing metrics or pull figures from unattached filings |
| **Strict numeric CSV compliance** | **Failed** — placed `"nearly 1 (March 2026)"` inside numeric `avg_tat_days` column | **Passed** — kept `"NOT_DISCLOSED"` and added explicit caveat that March data ≠ full-year numeric average |
| **Downstream ServiceGate compatibility** | Rejected by `src/data.py:clean_and_validate_df()` (non-numeric cell caught before scoring) | Safely flagged as unscorable (`NOT_DISCLOSED`) until city-level workshop CSV is supplied |

### Exact CSV Output Comparison

**`Quick` mode output (schema violation in row 2, column `avg_tat_days`):**
```csv
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35
Ola Electric,173794,NOT_DISCLOSED,nearly 1 (March 2026),NOT_DISCLOSED,NOT_DISCLOSED
```

**`Thorough` mode output (strictly respects full-year numeric schema):**
```csv
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35
Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
```

---

## Independent Verification Notes

- **Document boundary check (positive):** Ola Electric's separate [Q4 FY26 Shareholders' Letter](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/Ola_Electric_Q4_FY26_Shareholders_Letter.pdf) (not uploaded in that Workbench chat) reports **₹59 crore** in FY26 warranty cost (down from **₹555 crore** in FY25). Both IRYS modes properly returned `NOT_DISCLOSED` because the figure was absent from the attached press release.
- **Ambiguity still requiring human audit:** In Ather Energy's FY25–26 Statement of Cash Flows, **`₹60.35 crore` is the FY26 warranty cost** and **`₹60.17 crore` is the FY25 comparative**. The actual cross-schedule accounting risk sits between that Cash Flow line (`₹60.35 cr`) and Note 17's *Provisions — Warranties* movement (`+₹65.09 cr` additions, `−₹66.77 cr` utilised, `₹146.17 cr` closing balance = `₹30.21 cr` non-current + `₹115.96 cr` current). Neither IRYS mode surfaced Note 17's provision movement or flagged the FY25 comparative basis.
- **Core ServiceGate takeaway:** Public OEM filings report **national totals** and **directional % improvements** (e.g., *"69% reduction in parts pendency"* or *"service backlog fell from 14 days to 6 days"*), not city-level fleet load, workshop count, repair TAT, or ending parts pendency %. ServiceGate's illustrative 6-city dataset remains clearly labeled as modeled demo data until city-level CSV exports are uploaded.

---

## Cross-Tool Comparison (`Explore & Compare`: IRYS vs. ChatGPT vs. Gemini)

Same two FY26 primary disclosures ([Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf) and [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)) tested on December 22, 2026 across four runs spanning three platforms.

> **Input-method note:** ChatGPT ran with the two documents provided in-session; Gemini ran in a fresh chat via linked URLs (no direct PDF upload) and explicitly disclosed PDF rendering truncation after Ather PDF p. 5, falling back to document-scoped snippets beyond p. 5.

### 1. Side-by-Side Extraction Scorecard

| Dimension | IRYS `Quick` | IRYS `Thorough` | ChatGPT | Gemini (fresh chat, URL/snippet read) |
| --- | --- | --- | --- | --- |
| **Hallucination / unattached-filing check** | Passed (`NOT_DISCLOSED` used honestly) | Passed (`NOT_DISCLOSED` used honestly) | Passed (`NOT_DISCLOSED` used honestly) | Passed (`NOT_DISCLOSED` used honestly; flagged unread pages) |
| **Ather FY26 units & centres** | Disclosed (`262,942` / `548`) | Disclosed (`262,942` / `548`) | `262,942` / `548` (`24` Gold, `700` ECs, Factory 3.0) | `262,942` (Q1–Q4 split: `46,078 + 65,595 + 67,851 + 83,418`) / `548` (`24` Gold) |
| **Ola FY26 deliveries & TAT context** | Disclosed | Disclosed | `173,794`; `~9d → nearly 1d` (`−88%`), backlog `14 → 6d`, parts `−69%`, same-day `~87%` *(omitted Q4 `20,256`)* | `173,794` (`Q4: 20,256`); flagged April extends past Mar 31 FY26 close |
| **Ather warranty accounting precision** | Extracted Cash Flow **`60.35`** only; missed FY25 `60.17` comparative & Note 17 `146.17` movement | Extracted Cash Flow **`60.35`** only; missed FY25 `60.17` comparative & Note 17 `146.17` movement | Pulled Note 17 movement (`+65.09` / `−66.77` / closing **`146.17`**); omitted `+6.39` unwinding, `−0.54` reversal & Cash Flow **`60.35`** line | Pulled Cash Flow **`60.35`** (`FY25: 60.17`), **but** listed only Non-Current **`30.21`** as closing provision—missing **`115.96`** Current (**`79.3%`** of total `146.17`) |
| **Strict numeric CSV compliance** | **Failed** — `"nearly 1 (March 2026)"` in `avg_tat_days` | **Passed** — `NOT_DISCLOSED` | **Failed** — `~1` in `avg_tat_days` (tilde breaks float parsing + mixes Mar snapshot with FY avg) | **Passed** — `NOT_DISCLOSED` for Ola `avg_tat_days` & `parts_pendency_pct`; numeric `60.35` for Ather `warranty_cost_cr` |
| **Citation hygiene** | 5 refs; skipped `[4]`, generic section label | 7 refs (3 repeat one section); exact MD&A label | Page + section labels (`p. 7, 47, 48, 68, 163 Note 17`)* | PDF/report page refs through p. 5; explicit "unverified in snippet" caveat beyond p. 5 |
| **ServiceGate validator verdict** | Rejected by `clean_and_validate_df()` | Safe (unscorable pending city CSV) | Rejected by `clean_and_validate_df()` (`~1`) | Safe (`60.35` accepted, pending semantic policy review on provision vs. cash cost) |

*\*Note: Exact PDF page numbers returned by ChatGPT (`p. 7, 47, 48, 68, 163`) were not independently rendered visually in this cross-check; Note 17 and all underlying figures (`142.00`, `107.61`, `65.09`, `80.74`, `6.39`, `8.24`, `66.77`, `37.76`, `0.54`, `16.83`, `146.17`, `30.21`, `32.28`, `115.96`, `109.72`, `60.35`, `60.17`) were verified against `Annual-Report-FY-25-26.pdf`.*

### 2. Independent Verification of Ather FY26 Note 17 (*Provisions — Warranties*)

Reconciled directly from `Annual-Report-FY-25-26.pdf` (₹ crore):

| Line Item | FY26 | FY25 |
| --- | ---: | ---: |
| Opening balance | `142.00` | `107.61` |
| Additions | `+65.09` | `+80.74` |
| Unwinding of interest | `+6.39` | `+8.24` |
| Utilised during the year | `−66.77` | `−37.76` |
| Unused amounts reversed | `−0.54` | `−16.83` |
| **Closing balance** | **`146.17`** | **`142.00`** |
| — Non-current | `30.21` | `32.28` |
| — Current | `115.96` | `109.72` |

Separately, the Statement of Cash Flows / MD&A reports **`Warranty cost`: `₹60.35 crore` (FY25: `₹60.17 crore`)**. Treating any single line (`₹60.35 cr`, `₹65.09 cr`, `₹66.77 cr`, `₹30.21 cr`, or `₹146.17 cr`) interchangeably distorts comparisons across OEMs.

### 3. Raw CSV Outputs Compared

```csv
# ChatGPT (fails strict numeric parsing due to ~1)
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
Ola Electric,173794,NOT_DISCLOSED,~1,NOT_DISCLOSED,NOT_DISCLOSED

# Gemini (passes strict numeric parsing; warranty_cost_cr uses Cash Flow line item)
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35
Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
```

### 4. Takeaway for AI-Assisted Ops Pipelines

- **Avoid single-model reliance:** Two of four runs (**IRYS `Quick`** and **ChatGPT**) broke strict numeric CSV typing in the exact same column (`avg_tat_days`), while **Gemini** silently dropped `79.3%` (`₹115.96 cr`) of Ather's balance-sheet warranty provision by reading only the non-current line.
- **Why ServiceGate's architecture matters:** Schema-enforced ingestion (`clean_and_validate_df()`), explicit `DISCLOSED` / `NOT_DISCLOSED` / `NOT_COMPARABLE` states, and an immutable provenance-tracked `StatefulBlackboard` act as essential guardrails—not optional polish—when connecting LLM extraction to operational decisions.
