"""Sample dataset and CSV schema validation for ServiceGate."""

import pandas as pd

REQUIRED_COLUMNS = [
    "city",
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
