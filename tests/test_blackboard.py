"""Unit tests for ServiceGate's append-only Stateful Blackboard."""

import json
from dataclasses import FrozenInstanceError

import pandas as pd

from src.blackboard import (
    ALLOWED_ENTRY_TYPES,
    StatefulBlackboard,
    compute_state_fingerprint,
)
from src.data import (
    BENCHMARK_RUN_FIXTURES,
    audit_extraction_csv,
    load_sample_data,
)
from src.scoring import compute_city_scores


def _scored_sample(
    max_fleet: int = 1000,
    green_tat: float = 2.5,
    amber_tat: float = 5.0,
) -> pd.DataFrame:
    return compute_city_scores(
        load_sample_data(),
        max_fleet_per_centre=max_fleet,
        green_tat_limit=green_tat,
        amber_tat_limit=amber_tat,
    )


def test_portfolio_evaluation_builds_valid_provenance_chain():
    scored = _scored_sample()
    bb = StatefulBlackboard()

    assert bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample") is True
    assert bb.current_iteration == 0

    entry_ids = [e.id for e in bb.entries]
    assert len(entry_ids) == len(set(entry_ids))

    seen_ids: set[str] = set()
    for entry in bb.entries:
        assert entry.entry_type in ALLOWED_ENTRY_TYPES
        # Every evidence link must point to a previously appended entry
        for ref in entry.evidence_refs:
            assert ref in seen_ids
        seen_ids.add(entry.id)

    summary = bb.summary()
    assert summary["iterations"] == 1
    assert summary["entries_by_type"]["strategy"] == 1
    assert summary["entries_by_type"]["observation"] == 6
    assert summary["entries_by_type"]["calculation"] == 6
    assert summary["entries_by_type"]["analysis"] == 7  # 6 cities + 1 portfolio
    assert summary["entries_by_type"]["gap"] == 4  # Lucknow, Jaipur, Pune, Hyderabad
    assert summary["signals_by_status"] == {"open": 4, "addressed": 1, "expired": 0}


def test_portfolio_evaluation_deduplicates_identical_state():
    scored = _scored_sample()
    bb = StatefulBlackboard()

    fp1 = compute_state_fingerprint(scored, 1000, 2.5, 5.0, "sample")
    fp2 = compute_state_fingerprint(scored.iloc[::-1].copy(), 1000, 2.5, 5.0, "sample")
    assert fp1 == fp2  # Row order must not trigger duplicate evaluations

    assert bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample") is True
    count_after_first = len(bb.entries)
    assert bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample") is False
    assert len(bb.entries) == count_after_first


def test_simulation_resolves_signal_only_when_gate_improves():
    scored = _scored_sample()
    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample")

    lucknow_before = scored[scored["city"] == "Lucknow"].iloc[0]

    # Non-improving simulation (still RED) leaves Lucknow's signal open
    still_red = pd.Series({"service_debt_score": 65.0, "gate_status": "RED — Pause Expansion"})
    assert bb.record_simulation("Lucknow", lucknow_before, still_red, 1, 0.5, 0) is True
    # Identical simulation parameters deduplicate inside the same iteration
    assert bb.record_simulation("Lucknow", lucknow_before, still_red, 1, 0.5, 0) is False
    lucknow_sig = next(s for s in bb.signals if s.city == "Lucknow")
    assert lucknow_sig.status == "open"

    # Improving simulation (RED -> AMBER) marks Lucknow's signal addressed with evidence ref
    to_amber = pd.Series({"service_debt_score": 48.0, "gate_status": "AMBER — Hold & Expand Service"})
    assert bb.record_simulation("Lucknow", lucknow_before, to_amber, 4, 4.5, 15) is True
    lucknow_sig_updated = next(s for s in bb.signals if s.city == "Lucknow")
    assert lucknow_sig_updated.status == "addressed"
    assert len(lucknow_sig_updated.resolution_refs) == 1
    assert lucknow_sig_updated.resolution_refs[0] in {e.id for e in bb.entries}


def test_policy_change_increments_iteration_and_expires_open_signals():
    scored_balanced = _scored_sample(1000, 2.5, 5.0)
    scored_growth = _scored_sample(1250, 3.5, 6.5)

    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(scored_balanced, 1000, 2.5, 5.0, "sample")
    assert bb.record_portfolio_evaluation(scored_growth, 1250, 3.5, 6.5, "sample") is True

    assert bb.current_iteration == 1
    iter0_open = [s for s in bb.signals if s.iteration_created == 0 and s.status == "open"]
    iter0_expired = [s for s in bb.signals if s.iteration_created == 0 and s.status == "expired"]
    assert iter0_open == []
    assert len(iter0_expired) == 4


def test_zero_workshop_and_all_green_portfolios():
    zw_raw = pd.DataFrame([
        {"city": "ZeroOps", "active_fleet": 4000, "service_centres": 0, "avg_tat_days": 1.0, "parts_pendency_pct": 5}
    ])
    zw_scored = compute_city_scores(zw_raw)
    bb_zw = StatefulBlackboard()
    bb_zw.record_portfolio_evaluation(zw_scored, 1000, 2.5, 5.0, "upload")
    gap_entry = next(e for e in bb_zw.entries if e.entry_type == "gap")
    assert "zero active workshops" in gap_entry.content

    green_raw = pd.DataFrame([
        {"city": "CleanCity", "active_fleet": 2000, "service_centres": 5, "avg_tat_days": 1.0, "parts_pendency_pct": 5}
    ])
    green_scored = compute_city_scores(green_raw)
    bb_green = StatefulBlackboard()
    bb_green.record_portfolio_evaluation(green_scored, 1000, 2.5, 5.0, "upload")
    summary = bb_green.summary()
    assert summary["entries_by_type"]["gap"] == 0
    assert summary["signals_by_status"] == {"open": 0, "addressed": 1, "expired": 0}


def test_validation_immutability_and_exports():
    bb = StatefulBlackboard()
    e1 = bb.add_entry("strategy", "PORTFOLIO", "Init", "test", "seed_planner", confidence=0.9)

    try:
        e1.content = "mutated"  # type: ignore[misc]
        raise AssertionError("BlackboardEntry should be immutable")
    except FrozenInstanceError:
        pass

    bad_calls = [
        lambda: bb.add_entry("invalid", "Pune", "x", "test", "worker"),
        lambda: bb.add_entry("observation", "Pune", "x", "test", "worker", confidence=1.2),
        lambda: bb.add_entry("observation", "Pune", "x", "test", "worker", confidence=-0.1),
        lambda: bb.add_entry("observation", "Pune", "x", "test", "worker", confidence=float("nan")),
        lambda: bb.add_entry("analysis", "Pune", "x", "test", "worker", evidence_refs=("e999",)),
        lambda: bb.add_signal("Pune", "Fix?", priority="critical"),
        lambda: bb.update_signal("s001", "addressed"),
    ]
    for fn in bad_calls:
        try:
            fn()
            raise AssertionError("Expected ValueError or KeyError")
        except (ValueError, KeyError):
            pass

    sig = bb.add_signal("Pune", "Fix?", priority="high")
    try:
        bb.update_signal(sig.id, "unknown_status")
        raise AssertionError("Expected ValueError")
    except ValueError:
        pass
    try:
        bb.update_signal(sig.id, "addressed", resolution_refs=("e999",))
        raise AssertionError("Expected ValueError")
    except ValueError:
        pass

    payload = json.loads(bb.to_json())
    assert payload["schema"] == "servicegate.stateful_blackboard.v1"
    assert len(payload["entries"]) == 1
    assert len(payload["signals"]) == 1
    assert len(bb.entries_dataframe()) == 1
    assert len(bb.signals_dataframe()) == 1


def test_json_and_dict_round_trip_preserves_state_and_dedup():
    scored_balanced = _scored_sample(1000, 2.5, 5.0)
    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(scored_balanced, 1000, 2.5, 5.0, "sample")

    lucknow_before = scored_balanced[scored_balanced["city"] == "Lucknow"].iloc[0]
    to_amber = pd.Series({"service_debt_score": 48.0, "gate_status": "AMBER — Hold & Expand Service"})
    assert bb.record_simulation("Lucknow", lucknow_before, to_amber, 4, 4.5, 15) is True

    raw_json = bb.to_json()
    restored = StatefulBlackboard.from_json(raw_json)
    assert restored.summary() == bb.summary()
    assert restored.current_iteration == bb.current_iteration
    assert [e.to_dict() for e in restored.entries] == [e.to_dict() for e in bb.entries]
    assert [s.to_dict() for s in restored.signals] == [s.to_dict() for s in bb.signals]

    # Exact same portfolio and simulation must still deduplicate after reload
    assert restored.record_portfolio_evaluation(scored_balanced, 1000, 2.5, 5.0, "sample") is False
    assert restored.record_simulation("Lucknow", lucknow_before, to_amber, 4, 4.5, 15) is False

    # Policy change increments iteration without ID collisions and expires prior open signals
    scored_growth = _scored_sample(1250, 3.5, 6.5)
    assert restored.record_portfolio_evaluation(scored_growth, 1250, 3.5, 6.5, "sample") is True
    assert restored.current_iteration == 1
    all_ids = [e.id for e in restored.entries]
    assert len(all_ids) == len(set(all_ids))


def test_from_dict_rejects_invalid_schema_or_broken_refs():
    # Invalid JSON
    try:
        StatefulBlackboard.from_json("{broken")
        raise AssertionError("Expected ValueError")
    except ValueError:
        pass

    bad_payloads = [
        {"schema": "other.v1", "entries": [], "signals": []},
        {"schema": "servicegate.stateful_blackboard.v1", "entries": "nope", "signals": []},
        {
            "schema": "servicegate.stateful_blackboard.v1",
            "entries": [{"id": "e001", "entry_type": "bogus", "city": "Pune", "iteration": 0, "content": "x", "source": "s", "worker": "w", "confidence": 1.0, "evidence_refs": []}],
            "signals": [],
        },
        {
            "schema": "servicegate.stateful_blackboard.v1",
            "entries": [{"id": "e001", "entry_type": "strategy", "city": "Pune", "iteration": 0, "content": "x", "source": "s", "worker": "w", "confidence": 1.0, "evidence_refs": ["e999"]}],
            "signals": [],
        },
        {
            "schema": "servicegate.stateful_blackboard.v1",
            "entries": [{"id": "e001", "entry_type": "strategy", "city": "Pune", "iteration": 0, "content": "x", "source": "s", "worker": "w", "confidence": 1.0, "evidence_refs": []}],
            "signals": [{"id": "s001", "type": "question", "city": "Pune", "content": "?", "priority": "high", "status": "open", "resolution_refs": ["e999"], "iteration_created": 0}],
        },
    ]
    for payload in bad_payloads:
        try:
            StatefulBlackboard.from_dict(payload)
            raise AssertionError(f"Expected ValueError for {payload}")
        except ValueError:
            pass

    # Legacy v1 snapshot without 'meta' loads cleanly
    legacy = {
        "schema": "servicegate.stateful_blackboard.v1",
        "entries": [{"id": "e005", "entry_type": "strategy", "city": "PORTFOLIO", "iteration": 2, "content": "Legacy", "source": "s", "worker": "w", "confidence": 1.0, "evidence_refs": []}],
        "signals": [],
    }
    bb_legacy = StatefulBlackboard.from_dict(legacy)
    assert bb_legacy.current_iteration == 2
    next_entry = bb_legacy.add_entry("observation", "Pune", "New", "s", "w", evidence_refs=("e005",))
    assert next_entry.id == "e006"


def test_record_extraction_audit_appends_provenance_and_deduplicates():
    scored = _scored_sample()
    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample")
    open_before = bb.summary()["signals_by_status"]["open"]

    quick = BENCHMARK_RUN_FIXTURES["irys_quick"]
    quick_res = audit_extraction_csv(quick["csv"])
    assert bb.record_extraction_audit("irys_quick", quick["tool"], quick["csv"], quick_res, quick["caveat"]) is True
    # Repeat call deduplicates
    assert bb.record_extraction_audit("irys_quick", quick["tool"], quick["csv"], quick_res, quick["caveat"]) is False

    bench_entries = [e for e in bb.entries if e.city == "BENCHMARK"]
    assert [e.entry_type for e in bench_entries] == ["observation", "calculation", "gap", "analysis"]
    assert "nearly 1 (March 2026)" in bench_entries[2].content
    assert "REJECTED at Layer 1" in bench_entries[3].content

    # City open signals untouched
    assert bb.summary()["signals_by_status"]["open"] == open_before

def test_swarms_bridge_export_preserves_entries_signals_and_supports():
    from src.swarms_export import SWARMS_BRIDGE_SCHEMA, to_irys_swarms_snapshot

    scored = _scored_sample()
    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(scored, 1000, 2.5, 5.0, "sample")

    snap = to_irys_swarms_snapshot(bb)
    assert snap["schema"] == SWARMS_BRIDGE_SCHEMA
    assert len(snap["swarm"]["entries"]) == len(bb.entries)
    assert len(snap["swarm"]["signals"]) == len(bb.signals)
    assert any(item["supports"] for item in snap["swarm"]["entries"])
