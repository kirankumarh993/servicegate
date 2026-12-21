# IRYS Web-Platform Extraction Benchmark (FY26 Indian E2W Filings)

**Date run:** December 21, 2026  
**Tool:** Irys Web Platform (`Free Preview` Workbench — no self-serve API keys available on this tier)  
**Documents attached in Workbench:**
- `Annual-Report-FY-25-26.pdf` — [Ather Energy Annual Report FY25–26](https://media.atherenergy.com/Annual-Report-FY-25-26.pdf)
- `Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf` — [Ola Electric Q4 & FY26 Press Release](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/q4/Ola_Electric_Mobility_Limited_Press_Release_Q4_FY26_v2.pdf)

> **Why this benchmark exists:** Real EV operations teams rarely start with clean city-level CSVs. This experiment tested whether an LLM document workbench (`Quick` vs. `Thorough`) can extract structured inputs for **ServiceGate** strictly from primary corporate filings **without hallucinating missing metrics** or breaking downstream CSV schemas.

---

## Prompt Used (Identical Across Both Modes)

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

- **Document boundary check (positive):** Ola Electric's separate [Q4 FY26 Shareholders' Letter](https://cdn.olaelectric.com/sites/evdp/pages/investor/financials/fy26/Ola_Electric_Q4_FY26_Shareholders_Letter.pdf) (not uploaded in that Workbench chat) reports **₹59 crore** in FY26 warranty cost (down from ₹555 crore in FY25). Both IRYS modes properly returned `NOT_DISCLOSED` because the figure was absent from the attached press release.
- **Ambiguity still requiring human audit:** Ather Energy's FY25–26 Annual Report contains both **₹60.35 crore** and **₹60.17 crore** warranty cost figures across separate financial schedules. Neither IRYS mode surfaced the companion figure or labeled the reporting basis, underscoring why financial/ops inputs still need human verification before gate scoring.
- **Core ServiceGate takeaway:** Public OEM filings report **national totals** and **directional % improvements** (e.g., *"69% reduction in parts pendency"* or *"service backlog fell from 14 days to 6 days"*), not city-level fleet load, workshop count, repair TAT, or ending parts pendency %. ServiceGate's illustrative 6-city dataset remains clearly labeled as modeled demo data until city-level CSV exports are uploaded.