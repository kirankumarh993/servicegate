"""Sample dataset and CSV schema/value validation for ServiceGate."""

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


def validate_csv(df: pd.DataFrame) -> tuple[bool, list[str]]:
    """Check whether an uploaded CSV contains all required columns."""
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    return len(missing) == 0, missing


def clean_and_validate_df(raw_df: pd.DataFrame) -> tuple[pd.DataFrame | None, str | None]:
    """Validate schema, types, bounds, finiteness, and duplicate cities."""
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
    if (df["service_centres"] < 1).any():
        return None, "Column **service_centres** must be at least **1** for every city."
    if ((df["service_centres"] % 1) != 0).any():
        return None, "Column **service_centres** must contain whole numbers."
    if (df["avg_tat_days"] < 0).any():
        return None, "Column **avg_tat_days** cannot contain negative values."
    if ((df["parts_pendency_pct"] < 0) | (df["parts_pendency_pct"] > 100)).any():
        return None, "Column **parts_pendency_pct** must be between **0** and **100**."

    df["active_fleet"] = df["active_fleet"].astype(int)
    df["service_centres"] = df["service_centres"].astype(int)
    return df, None