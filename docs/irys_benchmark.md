# IRYS Web-Platform Extraction Case Study (FY26 Indian E2W Filings)

**Date run:** December 21, 2026 (Cross-tool runs: December 22, 2026)  
**Tool:** Irys Web Platform (`Free Preview` Workbench — no self-serve API keys on this tier)  
**Scope note:** This is a reproducible **`n = 1` prompt, 2-filing case study**, not a generalizable statistical AI benchmark.  
**Documents used:**
- `Annual-Report-FY-25-26.pdf` — [Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf)
- `Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf` — [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)

> **Why this case study exists:** Real EV operations teams rarely start with clean city-level CSVs. This experiment tested whether an LLM document workbench (`Quick` vs. `Thorough`)—alongside **ChatGPT** and **Gemini**—can extract structured inputs for **ServiceGate** strictly from primary filings **without hallucinating missing metrics** or breaking downstream CSV schemas.

---

## Prompt Used (Identical Across All 5 Runs)

```text
Using ONLY the uploaded Ather Energy and Ola Electric FY26 documents already in this chat, extract a structured operational benchmark table for a service-readiness scorecard (ServiceGate). Do NOT estimate, extrapolate, or fill gaps from memory. Write "NOT_DISCLOSED" for any metric not explicitly stated in the documents.

1. Output a Markdown table with columns: Metric | Ather Energy (FY26) | Ola Electric (FY26) | Exact Source / Page or Section Citation
   Include: Total FY26 deliveries / units sold, Active cumulative fleet, Total authorised service centres (end of FY26), Average repair TAT (days), Spare-parts pendency (%), Warranty / service repair cost (Rs crore), and explicit operational quotes/admissions on backlogs, capacity, or parts shortages.
2. Output a strict 2-row CSV block using ONLY explicitly disclosed values (write NOT_DISCLOSED if missing):
   company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
3. List every metric marked NOT_DISCLOSED and explain why ServiceGate cannot safely auto-score those rows without city-level workshop data.
```

---

## `Quick` vs. `Thorough` Head-to-Head Results (IRYS Workbench)

| Evaluation Dimension | IRYS `Quick` Mode | IRYS `Thorough` Mode |
| --- | --- | --- |
| **Recorded timing** | `0:37` reasoning total (`20.8s` document review across 3 steps); output timestamp `8:14 PM IST` | Reasoning timer not captured; output timestamp `8:16 PM IST` |
| **Citation count & hygiene** | 5 citations listed, **skipped `[4]`** (`[1], [2], [3], [5], [6]`); generic label *"operational discussion"* | 7 citations (`[1]`–`[7]`), though `[4]`, `[5]`, and `[7]` repeat one section; named exact *"Management Discussion & Analysis"* |
| **Zero-hallucination check** | Passed — did not invent missing fleet, TAT, parts %, or Ola warranty figures | Passed — did not invent missing metrics or pull figures from unattached filings |
| **Strict numeric CSV compliance** | **Failed** — placed `"nearly 1 (March 2026)"` inside numeric `avg_tat_days` column | **Passed** — kept `"NOT_DISCLOSED"` and noted March data ≠ full-year numeric average |
| **Downstream ServiceGate compatibility** | Rejected by `src/data.py:clean_and_validate_df()` (non-numeric cell caught before scoring) | Safely flagged as unscorable (`NOT_DISCLOSED`) pending city-level workshop CSV |

### Raw IRYS CSV Outputs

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

- **Document boundary check (positive):** Ola Electric's separate [Q4 FY26 Shareholders' Letter](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/Ola_Electric_Q4_FY26_Shareholders_Letter.pdf) (not uploaded in these runs) reports **₹59 crore** in FY26 warranty cost (down from **₹555 crore** in FY25). All five runs properly returned `NOT_DISCLOSED` because the figure is absent from the Q4 & FY26 press release.
- **Ambiguity still requiring human audit:** In Ather Energy's FY25–26 Statement of Cash Flows, **`₹60.35 crore` is the FY26 warranty cost** and **`₹60.17 crore` is the FY25 comparative**. Across schedules, the real accounting distinction sits between that Cash Flow line (`₹60.35 cr`) and Note 17's *Provisions — Warranties* movement (`+₹65.09 cr` additions, `+₹6.39 cr` unwinding, `−₹66.77 cr` utilised, `−₹0.54 cr` reversed, **`₹146.17 cr` closing balance** = `₹30.21 cr` non-current + `₹115.96 cr` current).
- **PDF-read completeness check:** Comparing Gemini's URL/snippet run against its direct-PDF run showed **why file-truncation awareness matters**: the uploaded Ather PDF read cleanly through **98 PDF pages / printed p. 127 (mid-Note 1.3.8)**, omitting Notes 2–52 (including Note 17). The direct-PDF run explicitly flagged that cutoff instead of guessing Note 17—and also captured Ather's **`₹160.96 cr` deferred revenue**, **`₹124.96 cr` current balance-sheet provisions**, **`₹24.52 cr` rare-earth magnet revenue impact**, **`1,99,134` Rizta units**, and Ola's **`12,166` April 2026 registrations** (correctly excluded from FY26).
- **Core ServiceGate takeaway:** Public OEM filings report **national totals** and **directional % improvements** (e.g., *"69% reduction in parts pendency"* or *"service backlog fell from 14 days to 6 days"*), not city-level fleet load, workshop count, repair TAT, or ending parts pendency %. ServiceGate's illustrative 6-city dataset remains clearly labeled as modeled demo data until city-level CSV exports are uploaded.

---

## Cross-Tool Comparison (`Explore & Compare`: 5 Runs Across 3 Tools)

Same prompt and FY26 disclosures tested on December 22, 2026 across **IRYS (`Quick`, `Thorough`)**, **ChatGPT**, and **Gemini** (run twice: URL/snippet mode, then direct PDF upload).

### 1. Side-by-Side Extraction Scorecard

| Dimension | IRYS `Quick` | IRYS `Thorough` | ChatGPT (uploaded PDFs) | Gemini (URL/snippet read) | Gemini (direct PDF upload) |
| --- | --- | --- | --- | --- | --- |
| **Hallucination / unattached-filing check** | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`) | Passed (`NOT_DISCLOSED`; flagged unread pages) | Passed (`NOT_DISCLOSED`; flagged p. 127 / Note 1.3.8 cutoff) |
| **Ather FY26 units & centres** | `262,942` / `548` | `262,942` / `548` | `262,942` / `548` (`24` Gold, `700` ECs, Factory 3.0) | `262,942` (Q1–Q4 split) / `548` (`24` Gold) | `262,942` (Rizta `1,99,134`, `450` `63,808`, Q1–Q4, Mar `36,366`*) / `548` (`24` Gold, EC regional split) |
| **Ola FY26 deliveries & period hygiene** | Disclosed (`173,794`) | Disclosed (`173,794`) | `173,794`; `~9d → nearly 1d` (`−88%`), backlog `14 → 6d`, parts `−69%`, same-day `~87%` *(omitted Q4 `20,256`)* | `173,794` (`Q4: 20,256`); flagged April extends past Mar 31 | `173,794` (`Q4: 20,256`); explicitly excluded Apr `12,166` as FY27; flagged backlog window unspecified |
| **Ather warranty accounting precision** | Cash Flow `60.35` only; missed FY25 `60.17` & Note 17 | Cash Flow `60.35` only; missed FY25 `60.17` & Note 17 | Note 17 `+65.09` / `−66.77` / closing `146.17`; omitted `+6.39`, `−0.54` & Cash Flow `60.35` | Cash Flow `60.35` (`FY25: 60.17`), **but** listed only Non-Current `30.21` (missed `115.96` Current = **79.3%** of `146.17`) | Cash Flow `60.35` (`FY25: 60.17`); reported BS total Provisions (`96.40`* NC + `124.96` C) & `160.96` deferred rev.; **no Note 17 claim** because PDF ended at p. 127 |
| **Strict numeric CSV compliance** | **Failed** — `"nearly 1 (March 2026)"` in `avg_tat_days` | **Passed** — `NOT_DISCLOSED` | **Failed** — `~1` in `avg_tat_days` | **Passed** — `NOT_DISCLOSED` for Ola; `60.35` for Ather | **Passed** — `NOT_DISCLOSED` for Ola; `60.35` for Ather |
| **Citation hygiene** | 5 refs; skipped `[4]`, generic label | 7 refs (3 repeat one section); exact MD&A label | Page + section labels (`p. 7, 47, 48, 68, 163 Note 17`)* | PDF/report pages through p. 5; explicit snippet caveat | Printed page + section refs through p. 127; explicit Note 1.3.8 cutoff warning |
| **ServiceGate validator verdict** | Rejected by `clean_and_validate_df()` | Safe (unscorable) | Rejected by `clean_and_validate_df()` (`~1`) | Safe (`60.35` accepted pending basis review) | Safe (`60.35` accepted pending basis review) |

*\*Items reported by the tools and not independently re-verified visually against the rendered PDF pages in this pass: ChatGPT's exact page numbers (`p. 7, 47, 48, 68, 163`), Gemini direct-PDF's Balance Sheet non-current Provisions line (`₹96.40 cr`), its Ather March 2026 registrations (`36,366`), and its Note 1.3.3(e) wording ("net of vendor recoveries"). All Note 17 roll-forward numbers, `60.35` / `60.17`, `124.96`, `160.96`, `24.52`, `1,99,134`, `63,808`, and `12,166` were independently cross-checked.*

### 2. Independent Verification of Ather FY26 Note 17 (*Provisions — Warranties*)

Reconciled from `Annual-Report-FY-25-26.pdf` (₹ crore):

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

Separately, the Statement of Cash Flows reports **`Warranty cost`: `₹60.35 crore` (FY25: `₹60.17 crore`)**. Treating any single line (`₹60.35 cr`, `₹65.09 cr`, `₹66.77 cr`, `₹30.21 cr`, or `₹146.17 cr`) interchangeably distorts OEM comparisons.

### 3. Raw CSV Outputs (Clean, Uploadable Separate Blocks)

**ChatGPT output (fails strict numeric parsing due to `~1`):**
```csv
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
Ola Electric,173794,NOT_DISCLOSED,~1,NOT_DISCLOSED,NOT_DISCLOSED
```

**Gemini URL/snippet output (passes strict numeric parsing; `warranty_cost_cr` uses Cash Flow line item):**
```csv
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35
Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
```

**Gemini direct-PDF upload output (identical strict CSV; flagged p. 127 / Note 1.3.8 PDF cutoff):**
```csv
company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr
Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35
Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED
```

### 4. Practical Takeaways for AI-Assisted Ops Pipelines

- **Avoid single-model reliance:** In this `n = 1` prompt case study, **2 of 5 runs** (**IRYS `Quick`** and **ChatGPT**) broke strict numeric CSV typing in the exact same column (`avg_tat_days`), while Gemini's URL/snippet run silently omitted `79.3%` (`₹115.96 cr`) of Ather's closing warranty provision and its direct-PDF run truncated mid-Note 1.3.8 (though it responsibly flagged the missing pages).
- **Guardrails over blind trust:** Schema-enforced ingestion (`clean_and_validate_df()`), explicit `DISCLOSED` / `NOT_DISCLOSED` / `NOT_COMPARABLE` states, PDF-completeness checks, and an append-only provenance-tracked `StatefulBlackboard` help safeguard operational decisions before connecting LLM extraction to downstream scoring.
