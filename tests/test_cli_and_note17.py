"""Tests for Note 17 math verifier, frozen signals, mid-TAT gaps, full SHA-256, and CLI."""

from dataclasses import FrozenInstanceError
from pathlib import Path

import pandas as pd

from src.blackboard import StatefulBlackboard, compute_state_fingerprint
from src.cli import main as cli_main
from src.data import (
    BENCHMARK_RUN_FIXTURES,
    compute_upload_signature,
    load_sample_data,
    verify_ather_note17_math,
)
from src.scoring import compute_city_scores


def test_ather_note17_reconciliation_balances():
    check = verify_ather_note17_math()
    assert check["fy26_reconciles"] is True
    assert check["fy25_reconciles"] is True
    assert check["fy26_rollforward"] == 146.17
    assert check["fy26_split_sum"] == 146.17
    assert check["fy26_current_share_pct"] == 79.3


def test_frozen_signal_full_sha256_and_mid_tat_red_gap():
    scored = compute_city_scores(load_sample_data())
    assert len(compute_state_fingerprint(scored, 1000, 2.5, 5.0, "sample")) == 64
    sig_str = compute_upload_signature("fleet.csv", b"a,b\n1,2")
    assert len(sig_str.split(":", 1)[1]) == 64

    mid_tat = compute_city_scores(
        pd.DataFrame([{
            "city": "MidTatRed",
            "active_fleet": 2000,
            "service_centres": 1,
            "avg_tat_days": 4.0,
            "parts_pendency_pct": 100,
        }]),
        1000,
        2.5,
        5.0,
    )
    bb = StatefulBlackboard()
    bb.record_portfolio_evaluation(mid_tat, 1000, 2.5, 5.0, "test")
    sig = bb.signals[0]
    try:
        sig.status = "addressed"  # type: ignore[misc]
        raise AssertionError("BlackboardSignal must be frozen/immutable")
    except FrozenInstanceError:
        pass
    assert isinstance(sig.resolution_refs, tuple)

    gap_text = next(e.content for e in bb.entries if e.entry_type == "gap")
    assert "Green limit 2.5d" in gap_text
    assert "60.0 RED limit" in gap_text


def test_cli_end_to_end_score_audit_and_swarms_bridge(tmp_path: Path):
    board_path = tmp_path / "board.json"
    assert cli_main(["score", "-", "--solve", "--save-board", str(board_path)]) == 0
    assert board_path.exists()
    # Second identical run deduplicates
    assert cli_main(["score", "-", "--save-board", str(board_path)]) == 0
    bb = StatefulBlackboard.load_json(board_path)
    assert bb.current_iteration == 0

    quick_csv = tmp_path / "quick.csv"
    quick_csv.write_text(BENCHMARK_RUN_FIXTURES["irys_quick"]["csv"], encoding="utf-8")
    assert cli_main(["audit-extraction", str(quick_csv), "--save-board", str(board_path)]) == 2

    assert cli_main(["audit-fixtures"]) == 0
    assert cli_main(["inspect-board", str(board_path), "--swarms-bridge"]) == 0
