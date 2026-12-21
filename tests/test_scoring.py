"""Unit tests for ServiceGate data validation and scoring logic."""

import pandas as pd

from src.data import REQUIRED_COLUMNS, load_sample_data, validate_csv
from src.scoring import compute_city_scores


def test_sample_data_schema_and_count():
    df = load_sample_data()
    is_valid, missing = validate_csv(df)
    assert is_valid is True
    assert missing == []
    assert list(df.columns) == REQUIRED_COLUMNS
    assert len(df) == 6


def test_validate_csv_detects_missing_columns():
    df = pd.DataFrame([{"city": "Bengaluru", "active_fleet": 10000}])
    is_valid, missing = validate_csv(df)
    assert is_valid is False
    assert missing == ["service_centres", "avg_tat_days", "parts_pendency_pct"]


def test_balanced_preset_sample_gates_and_sorting():
    df = load_sample_data()
    res = compute_city_scores(df, max_fleet_per_centre=1000, green_tat_limit=2.5, amber_tat_limit=5.0)
    assert res["service_debt_score"].is_monotonic_decreasing
    gates = dict(zip(res["city"], res["gate_status"]))
    assert gates["Lucknow"].startswith("RED")
    assert gates["Jaipur"].startswith("RED")
    assert gates["Pune"].startswith("RED")
    assert gates["Hyderabad"].startswith("AMBER")
    assert gates["Chennai"].startswith("GREEN")
    assert gates["Bengaluru"].startswith("GREEN")


def test_growth_and_strict_presets_shift_gates():
    df = load_sample_data()
    growth = compute_city_scores(df, max_fleet_per_centre=1250, green_tat_limit=3.5, amber_tat_limit=6.5)
    strict = compute_city_scores(df, max_fleet_per_centre=800, green_tat_limit=2.0, amber_tat_limit=4.0)
    growth_gates = dict(zip(growth["city"], growth["gate_status"]))
    strict_gates = dict(zip(strict["city"], strict["gate_status"]))
    assert growth_gates["Pune"].startswith("AMBER")
    assert growth_gates["Hyderabad"].startswith("GREEN")
    assert strict_gates["Chennai"].startswith("AMBER")


def test_score_formula_exact_values_and_caps():
    zero_df = pd.DataFrame([
        {"city": "ZeroCity", "active_fleet": 0, "service_centres": 1, "avg_tat_days": 0.0, "parts_pendency_pct": 0}
    ])
    z = compute_city_scores(zero_df).iloc[0]
    assert z["service_debt_score"] == 0.0
    assert z["gate_status"].startswith("GREEN")

    max_df = pd.DataFrame([
        {"city": "Extreme", "active_fleet": 100000, "service_centres": 1, "avg_tat_days": 30.0, "parts_pendency_pct": 100}
    ])
    m = compute_city_scores(max_df).iloc[0]
    assert m["service_debt_score"] == 100.0
    assert m["gate_status"].startswith("RED")


def test_tat_override_forces_amber_or_red_even_with_low_score():
    df = pd.DataFrame([
        {"city": "TatBottleneck", "active_fleet": 500, "service_centres": 5, "avg_tat_days": 5.5, "parts_pendency_pct": 0}
    ])
    row = compute_city_scores(df, max_fleet_per_centre=1000, green_tat_limit=2.5, amber_tat_limit=5.0).iloc[0]
    assert row["service_debt_score"] < 35
    assert row["gate_status"].startswith("RED")


def test_recommend_action_respects_parts_pendency_threshold():
    df = pd.DataFrame([
        {"city": "GapLowParts", "active_fleet": 15000, "service_centres": 10, "avg_tat_days": 6.0, "parts_pendency_pct": 5},
        {"city": "GapHighParts", "active_fleet": 15000, "service_centres": 10, "avg_tat_days": 6.0, "parts_pendency_pct": 15},
        {"city": "NoGapLowParts", "active_fleet": 10000, "service_centres": 10, "avg_tat_days": 6.0, "parts_pendency_pct": 5},
        {"city": "NoGapHighParts", "active_fleet": 10000, "service_centres": 10, "avg_tat_days": 6.0, "parts_pendency_pct": 20},
    ])
    actions = dict(zip(*compute_city_scores(df)[["city", "recommended_action"]].values.T))
    assert "bring repair TAT down" in actions["GapLowParts"]
    assert "15%" not in actions["GapLowParts"]
    assert "cut parts pendency below 15%" in actions["GapHighParts"]
    assert actions["NoGapLowParts"] == "Stabilize workshop TAT before scaling."
    assert "spare-parts supply" in actions["NoGapHighParts"]


def test_zero_service_centres_does_not_divide_by_zero():
    df = pd.DataFrame([
        {"city": "NoWorkshop", "active_fleet": 5000, "service_centres": 0, "avg_tat_days": 1.0, "parts_pendency_pct": 5}
    ])
    row = compute_city_scores(df).iloc[0]
    assert row["fleet_per_centre"] == 5000.0
    assert row["gate_status"].startswith("AMBER")