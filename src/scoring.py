"""Service-Debt scoring, Red / Amber / Green gates, and minimum-fix solver."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def _validate_policy(
    max_fleet_per_centre: int,
    green_tat_limit: float,
    amber_tat_limit: float,
) -> None:
    if max_fleet_per_centre <= 0:
        raise ValueError(f"max_fleet_per_centre must be > 0, got {max_fleet_per_centre}.")
    if green_tat_limit < 0:
        raise ValueError(f"green_tat_limit must be >= 0, got {green_tat_limit}.")
    if amber_tat_limit <= green_tat_limit:
        raise ValueError(
            f"amber_tat_limit ({amber_tat_limit}) must exceed green_tat_limit ({green_tat_limit})."
        )


def compute_city_scores(
    df: pd.DataFrame,
    max_fleet_per_centre: int = 1000,
    green_tat_limit: float = 2.5,
    amber_tat_limit: float = 5.0,
) -> pd.DataFrame:
    """Calculate fleet load, composite Service-Debt score (0-100), and gate status."""
    _validate_policy(max_fleet_per_centre, green_tat_limit, amber_tat_limit)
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


def solve_min_interventions(
    row: pd.Series | dict[str, Any],
    max_fleet_per_centre: int = 1000,
    green_tat_limit: float = 2.5,
    amber_tat_limit: float = 5.0,
    target_gate: str = "GREEN",
) -> dict[str, Any]:
    """Compute a verified minimum operational intervention plan to reach target_gate.

    Uses ``compute_city_scores`` directly so every returned feasible plan is
    guaranteed to clear the active policy guardrails.
    """
    _validate_policy(max_fleet_per_centre, green_tat_limit, amber_tat_limit)
    target = target_gate.strip().upper()
    if target not in {"AMBER", "GREEN"}:
        raise ValueError(f"target_gate must be 'AMBER' or 'GREEN', got {target_gate!r}.")

    city = str(row["city"])
    fleet = int(row["active_fleet"])
    centres = int(row["service_centres"])
    tat = float(row["avg_tat_days"])
    parts = float(row["parts_pendency_pct"])

    def _eval(extra_c: int, tat_cut: float, parts_cut: int) -> pd.Series:
        cand = pd.DataFrame([{
            "city": city,
            "active_fleet": fleet,
            "service_centres": centres + extra_c,
            "avg_tat_days": round(max(0.0, tat - tat_cut), 2),
            "parts_pendency_pct": max(0.0, parts - parts_cut),
        }])
        return compute_city_scores(
            cand,
            max_fleet_per_centre=max_fleet_per_centre,
            green_tat_limit=green_tat_limit,
            amber_tat_limit=amber_tat_limit,
        ).iloc[0]

    rank = {"RED": 0, "AMBER": 1, "GREEN": 2}
    target_rank = rank[target]

    def _meets(res: pd.Series) -> bool:
        tier = str(res["gate_status"]).split(" ")[0]
        return rank.get(tier, 0) >= target_rank

    current = _eval(0, 0.0, 0)
    current_tier = str(current["gate_status"]).split(" ")[0]
    if rank.get(current_tier, 0) >= target_rank:
        return {
            "city": city,
            "current_gate": current_tier,
            "target_gate": target,
            "already_meets_target": True,
            "feasible": True,
            "extra_centres": 0,
            "tat_improvement": 0.0,
            "parts_improvement": 0,
            "projected_score": float(current["service_debt_score"]),
            "projected_gate": str(current["gate_status"]),
            "note": f"{city} already meets or exceeds the {target} gate.",
        }

    tat_limit = green_tat_limit if target == "GREEN" else amber_tat_limit
    min_centres = 1 if (centres <= 0 and fleet > 0) else 0
    min_tat_cut = round(max(0.0, math.ceil((tat - tat_limit) * 10 - 1e-9) / 10), 1)
    min_tat_cut = min(min_tat_cut, round(tat, 1))

    extra_c = min_centres
    tat_cut = min_tat_cut
    parts_cut = 0

    res = _eval(extra_c, tat_cut, parts_cut)
    if _meets(res):
        return {
            "city": city,
            "current_gate": current_tier,
            "target_gate": target,
            "already_meets_target": False,
            "feasible": True,
            "extra_centres": extra_c,
            "tat_improvement": tat_cut,
            "parts_improvement": parts_cut,
            "projected_score": float(res["service_debt_score"]),
            "projected_gate": str(res["gate_status"]),
            "note": "Minimal TAT / workshop constraint alone clears the gate.",
        }

    target_centres = int(-(-fleet // max_fleet_per_centre)) if fleet > 0 else 0
    load_gap = max(min_centres, target_centres - centres)
    for c in range(min_centres, load_gap + 1):
        res = _eval(c, tat_cut, parts_cut)
        if _meets(res):
            return {
                "city": city,
                "current_gate": current_tier,
                "target_gate": target,
                "already_meets_target": False,
                "feasible": True,
                "extra_centres": c,
                "tat_improvement": tat_cut,
                "parts_improvement": parts_cut,
                "projected_score": float(res["service_debt_score"]),
                "projected_gate": str(res["gate_status"]),
                "note": "Adding workshop capacity up to target fleet load clears the gate.",
            }
    extra_c = load_gap

    max_parts_cut = int(round(parts))
    for p in range(1, max_parts_cut + 1):
        res = _eval(extra_c, tat_cut, p)
        if _meets(res):
            return {
                "city": city,
                "current_gate": current_tier,
                "target_gate": target,
                "already_meets_target": False,
                "feasible": True,
                "extra_centres": extra_c,
                "tat_improvement": tat_cut,
                "parts_improvement": p,
                "projected_score": float(res["service_debt_score"]),
                "projected_gate": str(res["gate_status"]),
                "note": "Combined workshop expansion, TAT cap, and parts-pendency reduction clears the gate.",
            }
    parts_cut = max_parts_cut

    steps = int(round((tat - tat_cut) * 10))
    for s in range(1, steps + 1):
        cand_tat_cut = round(min(tat, tat_cut + s * 0.1), 1)
        res = _eval(extra_c, cand_tat_cut, parts_cut)
        if _meets(res):
            return {
                "city": city,
                "current_gate": current_tier,
                "target_gate": target,
                "already_meets_target": False,
                "feasible": True,
                "extra_centres": extra_c,
                "tat_improvement": cand_tat_cut,
                "parts_improvement": parts_cut,
                "projected_score": float(res["service_debt_score"]),
                "projected_gate": str(res["gate_status"]),
                "note": "Requires tightening TAT beyond the gate ceiling alongside capacity and parts fixes.",
            }
    tat_cut = round(tat, 1)

    for c in range(extra_c + 1, extra_c + 201):
        res = _eval(c, tat_cut, parts_cut)
        if _meets(res):
            return {
                "city": city,
                "current_gate": current_tier,
                "target_gate": target,
                "already_meets_target": False,
                "feasible": True,
                "extra_centres": c,
                "tat_improvement": tat_cut,
                "parts_improvement": parts_cut,
                "projected_score": float(res["service_debt_score"]),
                "projected_gate": str(res["gate_status"]),
                "note": "Requires over-building workshops beyond standard fleet target.",
            }

    final_res = _eval(extra_c, tat_cut, parts_cut)
    return {
        "city": city,
        "current_gate": current_tier,
        "target_gate": target,
        "already_meets_target": False,
        "feasible": False,
        "extra_centres": extra_c,
        "tat_improvement": tat_cut,
        "parts_improvement": parts_cut,
        "projected_score": float(final_res["service_debt_score"]),
        "projected_gate": str(final_res["gate_status"]),
        "note": f"Could not reach {target} within 200 extra workshops.",
    }