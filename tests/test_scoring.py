"""Unit tests for ServiceGate data validation, extraction guardrails, and scoring."""

import pandas as pd

from src.data import (
    BENCHMARK_RUN_FIXTURES,
    NUMERIC_COLUMNS,
    REQUIRED_COLUMNS,
    audit_extraction_csv,
    clean_and_validate_df,
    compute_upload_signature,
    load_sample_data,
    read_csv_bytes,
    validate_csv,
)
from src.scoring import compute_city_scores


def test_sample_data_schema_and_count():
    df = load_sample_data()
    is_valid, missing = validate_csv(df)
    assert is_valid is True
    assert missing == []
    assert list(df.columns) == REQUIRED_COLUMNS
    assert len(df) == 6
    cleaned, err = clean_and_validate_df(df)
    assert err is None
    assert cleaned is not None
    assert len(cleaned) == 6


def test_validate_csv_detects_missing_columns():
    df = pd.DataFrame([{"city": "Bengaluru", "active_fleet": 10000}])
    is_valid, missing = validate_csv(df)
    assert is_valid is False
    assert missing == ["service_centres", "avg_tat_days", "parts_pendency_pct"]


def test_clean_and_validate_df_drops_blank_cities_and_extra_columns():
    raw = pd.concat(
        [
            load_sample_data().assign(extra_col="ignored"),
            pd.DataFrame(
                [
                    {
                        "city": "   ",
                        "active_fleet": 1000,
                        "service_centres": 2,
                        "avg_tat_days": 1.5,
                        "parts_pendency_pct": 10,
                        "extra_col": "x",
                    },
                    {
                        "city": None,
                        "active_fleet": None,
                        "service_centres": None,
                        "avg_tat_days": None,
                        "parts_pendency_pct": None,
                        "extra_col": "y",
                    },
                ]
            ),
        ],
        ignore_index=True,
    )
    cleaned, err = clean_and_validate_df(raw)
    assert err is None
    assert list(cleaned.columns) == REQUIRED_COLUMNS
    assert len(cleaned) == 6


def test_clean_and_validate_df_rejects_bad_inputs():
    base = {
        "city": "TestCity",
        "active_fleet": 1000,
        "service_centres": 2,
        "avg_tat_days": 2.0,
        "parts_pendency_pct": 10,
    }

    # Missing column
    _, err = clean_and_validate_df(pd.DataFrame([{"city": "TestCity"}]))
    assert err is not None and "Missing required column" in err

    # Empty CSV
    _, err = clean_and_validate_df(pd.DataFrame(columns=REQUIRED_COLUMNS))
    assert err is not None and "no valid city rows" in err

    # Case-insensitive duplicate city
    dup_df = pd.DataFrame([base, {**base, "city": "testcity"}])
    _, err = clean_and_validate_df(dup_df)
    assert err is not None and "Duplicate city" in err

    # Non-numeric string & infinite value
    for col in NUMERIC_COLUMNS:
        _, err = clean_and_validate_df(pd.DataFrame([{**base, col: "N/A"}]))
        assert err is not None and col in err
        _, err = clean_and_validate_df(pd.DataFrame([{**base, col: float("inf")}]))
        assert err is not None and "infinite" in err

    # Bounds and whole-number rules (service_centres == 0 is now allowed; negatives rejected)
    bad_cases = [
        ("active_fleet", -1, "negative"),
        ("active_fleet", 1000.5, "whole numbers"),
        ("service_centres", -1, "negative"),
        ("service_centres", 2.5, "whole numbers"),
        ("avg_tat_days", -0.5, "negative"),
        ("parts_pendency_pct", -1, "between **0** and **100**"),
        ("parts_pendency_pct", 101, "between **0** and **100**"),
    ]
    for col, value, expected in bad_cases:
        cleaned, err = clean_and_validate_df(pd.DataFrame([{**base, col: value}]))
        assert cleaned is None
        assert err is not None and expected in err

    # Whole-number floats are accepted and coerced to int
    cleaned, err = clean_and_validate_df(
        pd.DataFrame([{**base, "active_fleet": 1000.0, "service_centres": 2.0}])
    )
    assert err is None
    assert cleaned["active_fleet"].dtype == int
    assert cleaned["service_centres"].dtype == int


def test_clean_and_validate_df_allows_zero_service_centres():
    raw = pd.DataFrame([
        {
            "city": "ZeroHub",
            "active_fleet": 1200,
            "service_centres": 0,
            "avg_tat_days": 1.0,
            "parts_pendency_pct": 5,
        }
    ])
    cleaned, err = clean_and_validate_df(raw)
    assert err is None
    assert cleaned is not None
    assert cleaned.iloc[0]["service_centres"] == 0
    assert cleaned["service_centres"].dtype == int

    scored = compute_city_scores(cleaned).iloc[0]
    assert scored["service_debt_score"] >= 60.0
    assert scored["gate_status"].startswith("RED")


def test_compute_upload_signature_detects_same_filename_changes():
    sig_a = compute_upload_signature("cities.csv", b"city,active_fleet\nPune,1000\n")
    sig_b = compute_upload_signature("cities.csv", b"city,active_fleet\nPune,2000\n")
    sig_a_repeat = compute_upload_signature("cities.csv", b"city,active_fleet\nPune,1000\n")
    assert sig_a == sig_a_repeat
    assert sig_a != sig_b
    assert sig_a.startswith("cities.csv:")


def test_read_csv_bytes_handles_utf8_bom():
    bom_csv = (
        "\ufeffcity,active_fleet,service_centres,avg_tat_days,parts_pendency_pct\n"
        "Mysuru,5000,0,1.5,10\n"
    ).encode("utf-8")
    raw_df = read_csv_bytes(bom_csv)
    cleaned, err = clean_and_validate_df(raw_df)
    assert err is None
    assert cleaned is not None
    assert list(cleaned.columns) == REQUIRED_COLUMNS
    assert cleaned.iloc[0]["city"] == "Mysuru"
    assert cleaned.iloc[0]["service_centres"] == 0


def test_audit_extraction_csv_replays_real_benchmark_fixtures():
    quick = audit_extraction_csv(BENCHMARK_RUN_FIXTURES["irys_quick"]["csv"])
    assert quick["strict_numeric_ok"] is False
    assert len(quick["violations"]) == 1
    assert quick["violations"][0]["column"] == "avg_tat_days"
    assert quick["violations"][0]["value"] == "nearly 1 (March 2026)"
    assert quick["servicegate_city_ok"] is False

    chatgpt = audit_extraction_csv(BENCHMARK_RUN_FIXTURES["chatgpt_pdf"]["csv"])
    assert chatgpt["strict_numeric_ok"] is False
    assert len(chatgpt["violations"]) == 1
    assert chatgpt["violations"][0]["column"] == "avg_tat_days"
    assert chatgpt["violations"][0]["value"] == "~1"
    assert chatgpt["servicegate_city_ok"] is False

    for key, expected_nd in [("irys_thorough", 6), ("gemini_url", 6), ("gemini_pdf", 6)]:
        res = audit_extraction_csv(BENCHMARK_RUN_FIXTURES[key]["csv"])
        assert res["strict_numeric_ok"] is True, f"{key} should pass Layer 1"
        assert res["not_disclosed_count"] == expected_nd
        assert res["numeric_disclosed_count"] == 4
        assert res["servicegate_city_ok"] is False
        assert "Missing required column" in (res["servicegate_city_error"] or "")

    # Bad custom inputs caught cleanly
    bad_empty = audit_extraction_csv("   ")
    assert bad_empty["strict_numeric_ok"] is False
    bad_inf = audit_extraction_csv(
        "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
        "TestOEM,100,10,inf,-2,\n"
    )
    assert bad_inf["strict_numeric_ok"] is False
    assert len(bad_inf["violations"]) == 3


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


def test_zero_service_centres_with_active_fleet_forces_red():
    df = pd.DataFrame([
        {"city": "NoWorkshop", "active_fleet": 5000, "service_centres": 0, "avg_tat_days": 1.0, "parts_pendency_pct": 5},
        {"city": "NoWorkshopParts", "active_fleet": 5000, "service_centres": 0, "avg_tat_days": 1.0, "parts_pendency_pct": 25},
        {"city": "EmptyCity", "active_fleet": 0, "service_centres": 0, "avg_tat_days": 0.0, "parts_pendency_pct": 0},
    ])
    rows = {r["city"]: r for _, r in compute_city_scores(df).iterrows()}

    assert rows["NoWorkshop"]["fleet_per_centre"] == 5000.0
    assert rows["NoWorkshop"]["service_debt_score"] >= 60.0
    assert rows["NoWorkshop"]["gate_status"].startswith("RED")
    assert "Zero workshops" in rows["NoWorkshop"]["recommended_action"]
    assert "15%" not in rows["NoWorkshop"]["recommended_action"]

    assert rows["NoWorkshopParts"]["gate_status"].startswith("RED")
    assert "15%" in rows["NoWorkshopParts"]["recommended_action"]

    assert rows["EmptyCity"]["service_debt_score"] == 0.0
    assert rows["EmptyCity"]["gate_status"].startswith("GREEN")


def test_clean_and_validate_rejects_booleans_and_parses_valid_commas():
    base = {
        "city": "TestCity",
        "active_fleet": 1000,
        "service_centres": 2,
        "avg_tat_days": 2.0,
        "parts_pendency_pct": 10,
    }
    for col in NUMERIC_COLUMNS:
        for bad_bool in (True, False, "true", "FALSE"):
            cleaned, err = clean_and_validate_df(pd.DataFrame([{**base, col: bad_bool}]))
            assert cleaned is None and err is not None and "boolean" in err

    cleaned_comma, err_comma = clean_and_validate_df(
        pd.DataFrame([{
            **base,
            "active_fleet": "42,000",
            "service_centres": "1,000",
            "avg_tat_days": "2.5",
            "parts_pendency_pct": "12",
        }])
    )
    assert err_comma is None and cleaned_comma is not None
    assert cleaned_comma["active_fleet"].iloc[0] == 42000
    assert cleaned_comma["service_centres"].iloc[0] == 1000

    cleaned_bad_comma, err_bad_comma = clean_and_validate_df(
        pd.DataFrame([{**base, "active_fleet": "42,00"}])
    )
    assert cleaned_bad_comma is None and err_bad_comma is not None


def test_extraction_audit_catches_booleans_and_basis_warnings():
    from src.data import audit_extraction_csv

    csv_text = (
        "company,fy26_units,service_centres,avg_tat_days,parts_pendency_pct,warranty_cost_cr\n"
        "Ather Energy,262942,548,true,NOT_DISCLOSED,30.21\n"
        "Ola Electric,173794,NOT_DISCLOSED,NOT_DISCLOSED,NOT_DISCLOSED,59"
    )
    res = audit_extraction_csv(csv_text)
    assert res["strict_numeric_ok"] is False
    assert any("Boolean" in v["reason"] for v in res["violations"])
    assert len(res["basis_warnings"]) == 2


def test_policy_validation_and_solver_verified_against_engine():
    from src.scoring import solve_min_interventions

    sample = load_sample_data()
    for bad_kwargs in (
        {"max_fleet_per_centre": 0},
        {"green_tat_limit": -1.0},
        {"green_tat_limit": 5.0, "amber_tat_limit": 5.0},
    ):
        try:
            compute_city_scores(sample, **bad_kwargs)
            raise AssertionError(f"Expected ValueError for {bad_kwargs}")
        except ValueError:
            pass

    for _, row in sample.iterrows():
        for target in ("AMBER", "GREEN"):
            plan = solve_min_interventions(row, 1000, 2.5, 5.0, target_gate=target)
            assert plan["feasible"] is True
            after = pd.DataFrame([{
                "city": row["city"],
                "active_fleet": int(row["active_fleet"]),
                "service_centres": int(row["service_centres"]) + int(plan["extra_centres"]),
                "avg_tat_days": round(max(0.0, float(row["avg_tat_days"]) - float(plan["tat_improvement"])), 2),
                "parts_pendency_pct": max(0.0, float(row["parts_pendency_pct"]) - int(plan["parts_improvement"])),
            }])
            tier = compute_city_scores(after, 1000, 2.5, 5.0).iloc[0]["gate_status"].split(" ")[0]
            if target == "GREEN":
                assert tier == "GREEN"
            else:
                assert tier in {"AMBER", "GREEN"}

    zw = {"city": "ZeroCity", "active_fleet": 2000, "service_centres": 0, "avg_tat_days": 1.0, "parts_pendency_pct": 5}
    zw_plan = solve_min_interventions(zw, target_gate="GREEN")
    assert zw_plan["feasible"] is True and zw_plan["extra_centres"] >= 1