"""Service-Debt scoring and Red / Amber / Green gate evaluation."""

import pandas as pd


def compute_city_scores(
    df: pd.DataFrame,
    max_fleet_per_centre: int = 1000,
    green_tat_limit: float = 2.5,
    amber_tat_limit: float = 5.0,
) -> pd.DataFrame:
    """Calculate fleet load, composite Service-Debt score (0-100), and gate status."""
    scored = df.copy()
    zero_workshop_mask = (scored["service_centres"] <= 0) & (scored["active_fleet"] > 0)
    scored["fleet_per_centre"] = (
        scored["active_fleet"] / scored["service_centres"].clip(lower=1)
    ).round(0)

    # Normalized sub-scores (0 = healthy, 100 = severe stress)
    load_risk = (scored["fleet_per_centre"] / (max_fleet_per_centre * 2) * 100).clip(0, 100)
    load_risk = load_risk.where(~zero_workshop_mask, 100.0)
    tat_risk = (scored["avg_tat_days"] / 10.0 * 100).clip(0, 100)
    parts_risk = scored["parts_pendency_pct"].clip(0, 100)

    raw_score = (0.35 * load_risk + 0.40 * tat_risk + 0.25 * parts_risk).round(1)
    scored["service_debt_score"] = raw_score.where(~zero_workshop_mask, raw_score.clip(lower=60.0))

    def assign_gate(row: pd.Series) -> str:
        if row["service_centres"] <= 0 and row["active_fleet"] > 0:
            return "RED — Pause Expansion"
        if row["service_debt_score"] < 35 and row["avg_tat_days"] <= green_tat_limit:
            return "GREEN — Scale"
        if row["service_debt_score"] < 60 and row["avg_tat_days"] <= amber_tat_limit:
            return "AMBER — Hold & Expand Service"
        return "RED — Pause Expansion"

    def recommend_action(row: pd.Series) -> str:
        target_centres = int(-(-row["active_fleet"] // max_fleet_per_centre))
        gap = max(0, target_centres - max(0, int(row["service_centres"])))
        if row["service_centres"] <= 0 and row["active_fleet"] > 0:
            needed = max(1, target_centres)
            if row["parts_pendency_pct"] >= 15:
                return f"Zero workshops for active fleet — open ~{needed} service centre(s) and cut parts pendency below 15%."
            return f"Zero workshops for active fleet — open ~{needed} service centre(s) immediately."
        if row["gate_status"].startswith("GREEN"):
            return "Safe to increase marketing and dealer allocation."
        if gap > 0:
            if row["parts_pendency_pct"] >= 15:
                return f"Add ~{gap} service centre(s) and cut parts pendency below 15%."
            return f"Add ~{gap} service centre(s) and bring repair TAT down."
        if row["parts_pendency_pct"] >= 15:
            return "Stabilize workshop TAT and spare-parts supply before scaling."
        return "Stabilize workshop TAT before scaling."

    scored["gate_status"] = scored.apply(assign_gate, axis=1)
    scored["recommended_action"] = scored.apply(recommend_action, axis=1)
    return scored.sort_values("service_debt_score", ascending=False).reset_index(drop=True)