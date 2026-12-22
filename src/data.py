"""Sample dataset, CSV validation, upload hashing, and extraction-audit fixtures."""

from __future__ import annotations

import hashlib
import io
import math
from typing import Any

import pandas as pd

REQUIRED_COLUMNS = [
    "city",
    "active_fleet",
    "service_centres",
    "avg_tat_days",
    "parts_pendency_pct",
]

NUMERIC_COLUMNS = [
    "active_fleet",
    "service_centres",
    "avg_tat_days",
    "parts_pendency_pct",
]

BENCHMARK_EXTRACTION_COLUMNS = [
    "company",
    "fy26_units",
    "service_centres",
    "avg_tat_days",
    "parts_pendency_pct",
    "warranty_cost_cr",
]

BENCHMARK_NUMERIC_COLUMNS = [
    "fy26_units",
    "service_centres",
    "avg_tat_days",
    "parts_pendency_pct",
    "warranty_cost_cr",
]

NOT_DISCLOSED_SENTINEL = "NOT_DISCLOSED"

# Exact FY26 extraction CSV outputs from docs/irys_benchmark.md (n = 1 prompt case study)
BENCHMARK_RUN_FIXTURES: dict[str, dict[str, str]] = {
    "irys_quick": {
        "label": "IRYS Quick Mode (Dec 21, 2026) — FAILS strict numeric typing",
        "tool": "IRYS Workbench (Quick)",
        "input_mode": "Uploaded PDFs (Ather FY25–26 AR + Ola Q4 FY26 PR)",
        "expected_layer1": "FAIL",
        "caveat": (
            'Placed "nearly 1 (March 2026)" into numeric avg_tat_days; '
            "extracted Ather Cash Flow 60.35 cr only (missed FY25 60.17 cr & Note 17)."
        ),
        "csv": (
            "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
            "Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35\n"
            "Ola Electric,173794,NOT_DISCLOSED,nearly 1 (March 2026),NOT_DISCLOSED,NOT_DISCLOSED"
        ),
    },
    "irys_thorough": {
        "label": "IRYS Thorough Mode (Dec 21, 2026) — PASSES strict numeric typing",
        "tool": "IRYS Workbench (Thorough)",
        "input_mode": "Uploaded PDFs (Ather FY25–26 AR + Ola Q4 FY26 PR)",
        "expected_layer1": "PASS",
        "caveat": (
            "Kept NOT_DISCLOSED for non-annual Ola TAT; extracted Ather Cash Flow 60.35 cr only "
            "(missed FY25 60.17 cr comparative & Note 17 closing balance 146.17 cr)."
        ),
        "csv": (
            "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
            "Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35\n"
            "Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED"
        ),
    },
    "chatgpt_pdf": {
        "label": "ChatGPT — PDF Upload (Dec 22, 2026) — FAILS strict numeric typing",
        "tool": "ChatGPT",
        "input_mode": "Uploaded PDFs (Ather FY25–26 AR + Ola Q4 FY26 PR)",
        "expected_layer1": "FAIL",
        "caveat": (
            'Placed "~1" into numeric avg_tat_days (tilde breaks float parsing and mixes March '
            "snapshot with FY average); omitted Note 17 unwinding (+6.39), reversal (-0.54) & Cash Flow 60.35 cr."
        ),
        "csv": (
            "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
            "Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED\n"
            "Ola Electric,173794,NOT_DISCLOSED,~1,NOT_DISCLOSED,NOT_DISCLOSED"
        ),
    },
    "gemini_url": {
        "label": "Gemini — URL / Snippet Read (Dec 22, 2026) — PASSES strict typing (Note 17 gap)",
        "tool": "Gemini (URL/snippet read)",
        "input_mode": "Linked URLs (PDF rendering truncated after Ather PDF p. 5)",
        "expected_layer1": "PASS",
        "caveat": (
            "CSV typing passed, but narrative omitted ₹115.96 cr Current warranty provision "
            "(79.3% of Ather Note 17 closing balance ₹146.17 cr)."
        ),
        "csv": (
            "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
            "Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35\n"
            "Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED"
        ),
    },
    "gemini_pdf": {
        "label": "Gemini — Direct PDF Upload (Dec 22, 2026) — PASSES strict typing (p. 127 cutoff flagged)",
        "tool": "Gemini (direct PDF upload)",
        "input_mode": "Uploaded PDFs (Ather PDF ended at 98 pages / printed p. 127, mid-Note 1.3.8)",
        "expected_layer1": "PASS",
        "caveat": (
            "CSV typing passed and tool explicitly flagged the p. 127 Note 1.3.8 cutoff "
            "instead of guessing omitted Note 17 provisions."
        ),
        "csv": (
            "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
            "Ather Energy,262942,548,NOT_DISCLOSED,NOT_DISCLOSED,60.35\n"
            "Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED"
        ),
    },
}


def load_sample_data() -> pd.DataFrame:
    """Return an illustrative dataset modeled on Indian E2W city profiles."""
    rows = [
        {"city": "Bengaluru", "active_fleet": 42000, "service_centres": 48, "avg_tat_days": 1.6, "parts_pendency_pct": 8},
        {"city": "Chennai", "active_fleet": 26500, "service_centres": 29, "avg_tat_days": 2.1, "parts_pendency_pct": 11},
        {"city": "Hyderabad", "active_fleet": 28000, "service_centres": 26, "avg_tat_days": 3.4, "parts_pendency_pct": 18},
        {"city": "Pune", "active_fleet": 31000, "service_centres": 22, "avg_tat_days": 5.2, "parts_pendency_pct": 26},
        {"city": "Jaipur", "active_fleet": 19500, "service_centres": 11, "avg_tat_days": 7.8, "parts_pendency_pct": 35},
        {"city": "Lucknow", "active_fleet": 16800, "service_centres": 9, "avg_tat_days": 8.9, "parts_pendency_pct": 41},
    ]
    return pd.DataFrame(rows)


def compute_upload_signature(filename: str, raw_bytes: bytes) -> str:
    """Return a content-aware upload key so same-filename re-uploads re-validate."""
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    return f"{filename}:{digest}"


def read_csv_bytes(raw_bytes: bytes) -> pd.DataFrame:
    """Decode UTF-8 (including Excel UTF-8 BOM) CSV bytes into a DataFrame."""
    return pd.read_csv(io.BytesIO(raw_bytes), encoding="utf-8-sig")


def validate_csv(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Check whether an uploaded CSV contains all required columns."""
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    return len(missing) == 0, missing


def clean_and_validate_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame | None, str | None]:
    """Validate schema, types, bounds, finiteness, and duplicate cities.

    Allows ``service_centres == 0`` so cities with active vehicles and zero
    workshops pass ingestion and trigger the RED gate floor (60.0) in scoring.
    """
    is_valid, missing = validate_csv(raw_df)
    if not is_valid:
        return None, f"Missing required column(s): **{', '.join(missing)}**."

    df = raw_df[REQUIRED_COLUMNS].copy()
    df["city"] = df["city"].where(df["city"].notna(), "").astype(str).str.strip()
    df = df[
        (df["city"] != "") & (~df["city"].str.lower().isin(["nan", "none"]))
    ].reset_index(drop=True)
    if df.empty:
        return None, "The uploaded CSV has no valid city rows."

    dupes = df["city"].str.lower()[df["city"].str.lower().duplicated()].unique().tolist()
    if dupes:
        return None, f"Duplicate city name(s) found: **{', '.join(dupes)}**. Keep one row per city."

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
        if df[col].isna().any() or df[col].isin([float("inf"), float("-inf")]).any():
            return None, f"Column **{col}** contains blank, infinite, or non-numeric values. Please fix them and re-upload."

    if (df["active_fleet"] < 0).any():
        return None, "Column **active_fleet** cannot contain negative values."
    if ((df["active_fleet"] % 1) != 0).any():
        return None, "Column **active_fleet** must contain whole numbers."
    if (df["service_centres"] < 0).any():
        return None, "Column **service_centres** cannot contain negative values."
    if ((df["service_centres"] % 1) != 0).any():
        return None, "Column **service_centres** must contain whole numbers."
    if (df["avg_tat_days"] < 0).any():
        return None, "Column **avg_tat_days** cannot contain negative values."
    if ((df["parts_pendency_pct"] < 0) | (df["parts_pendency_pct"] > 100)).any():
        return None, "Column **parts_pendency_pct** must be between **0** and **100**."

    df["active_fleet"] = df["active_fleet"].astype(int)
    df["service_centres"] = df["service_centres"].astype(int)
    return df, None


def _check_extraction_cell(row_num: int, company: str, col: str, raw_val: str) -> tuple[str, dict[str, Any] | None]:
    """Validate one cell in an AI-extracted OEM benchmark CSV."""
    val = raw_val.strip()
    if val == NOT_DISCLOSED_SENTINEL:
        return "not_disclosed", None
    if val == "":
        return "violation", {
            "row": row_num,
            "company": company,
            "column": col,
            "value": "(blank)",
            "reason": "Blank cell; expected finite number or exact NOT_DISCLOSED.",
        }
    try:
        parsed = float(val)
    except ValueError:
        return "violation", {
            "row": row_num,
            "company": company,
            "column": col,
            "value": val,
            "reason": "Non-numeric string breaks strict float parsing.",
        }
    if not math.isfinite(parsed):
        return "violation", {
            "row": row_num,
            "company": company,
            "column": col,
            "value": val,
            "reason": "Non-finite value (NaN / Inf) is not allowed.",
        }
    if parsed < 0:
        return "violation", {
            "row": row_num,
            "company": company,
            "column": col,
            "value": val,
            "reason": "Negative value is invalid for operational metrics.",
        }
    return "numeric", None


def audit_extraction_csv(csv_text: str) -> dict[str, Any]:
    """Audit an AI-extracted OEM benchmark CSV across two validation layers.

    Layer 1 enforces strict numeric typing (or exact ``NOT_DISCLOSED`` sentinel)
    on ``BENCHMARK_NUMERIC_COLUMNS``. Layer 2 passes the raw DataFrame through
    ServiceGate's city-level validator ``clean_and_validate_df()``.
    """
    stripped = csv_text.strip()
    if not stripped:
        return {
            "strict_numeric_ok": False,
            "missing_columns": list(BENCHMARK_EXTRACTION_COLUMNS),
            "row_count": 0,
            "numeric_disclosed_count": 0,
            "not_disclosed_count": 0,
            "violations": [
                {
                    "row": 0,
                    "company": "-",
                    "column": "-",
                    "value": "",
                    "reason": "CSV input is empty.",
                }
            ],
            "servicegate_city_ok": False,
            "servicegate_city_error": "CSV input is empty.",
            "preview_df": pd.DataFrame(),
        }

    try:
        raw_df = pd.read_csv(
            io.StringIO(stripped),
            dtype=str,
            keep_default_na=False,
        )
    except Exception as exc:
        return {
            "strict_numeric_ok": False,
            "missing_columns": [],
            "row_count": 0,
            "numeric_disclosed_count": 0,
            "not_disclosed_count": 0,
            "violations": [
                {
                    "row": 0,
                    "company": "-",
                    "column": "-",
                    "value": "",
                    "reason": f"Could not parse CSV: {exc}",
                }
            ],
            "servicegate_city_ok": False,
            "servicegate_city_error": f"Could not parse CSV: {exc}",
            "preview_df": pd.DataFrame(),
        }

    raw_df.columns = [str(col).strip() for col in raw_df.columns]
    missing_cols = [col for col in BENCHMARK_EXTRACTION_COLUMNS if col not in raw_df.columns]
    violations: list[dict[str, Any]] = []
    numeric_disclosed = 0
    not_disclosed = 0

    if missing_cols:
        violations.append(
            {
                "row": 0,
                "company": "-",
                "column": ", ".join(missing_cols),
                "value": "(missing header)",
                "reason": "Missing required extraction benchmark column(s).",
            }
        )
    elif raw_df.empty:
        violations.append(
            {
                "row": 0,
                "company": "-",
                "column": "-",
                "value": "",
                "reason": "CSV has headers but zero data rows.",
            }
        )
    else:
        for row_idx, row in raw_df.iterrows():
            company = str(row.get("company", "")).strip() or f"Row {int(row_idx) + 1}"
            for col in BENCHMARK_NUMERIC_COLUMNS:
                outcome, err = _check_extraction_cell(
                    int(row_idx) + 1, company, col, str(row.get(col, ""))
                )
                if outcome == "not_disclosed":
                    not_disclosed += 1
                elif outcome == "numeric":
                    numeric_disclosed += 1
                elif err is not None:
                    violations.append(err)

    cleaned_city_df, city_err = clean_and_validate_df(raw_df)
    return {
        "strict_numeric_ok": len(violations) == 0,
        "missing_columns": missing_cols,
        "row_count": int(len(raw_df)),
        "numeric_disclosed_count": numeric_disclosed,
        "not_disclosed_count": not_disclosed,
        "violations": violations,
        "servicegate_city_ok": cleaned_city_df is not None and city_err is None,
        "servicegate_city_error": city_err,
        "preview_df": raw_df,
    }