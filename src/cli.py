"""Headless CLI for ServiceGate scoring, guardrail audits, and blackboard continuation.

Examples:
    python -m src.cli score - --solve --save-board audit.json
    python -m src.cli audit-fixtures
    python -m src.cli audit-extraction extracted.csv --save-board audit.json
    python -m src.cli inspect-board audit.json --swarms-bridge
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from src.blackboard import StatefulBlackboard
from src.data import (
    BENCHMARK_RUN_FIXTURES,
    audit_extraction_csv,
    clean_and_validate_df,
    load_sample_data,
    read_csv_bytes,
)
from src.scoring import compute_city_scores, solve_min_interventions
from src.swarms_export import to_irys_swarms_snapshot


def _cmd_score(args: argparse.Namespace) -> int:
    if args.csv_path == "-":
        raw_df = load_sample_data()
        source_label = "sample_dataset"
    else:
        raw_bytes = Path(args.csv_path).read_bytes()
        raw_df = read_csv_bytes(raw_bytes)
        source_label = f"file:{Path(args.csv_path).name}"

    cleaned, err = clean_and_validate_df(raw_df)
    if err or cleaned is None:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    scored = compute_city_scores(
        cleaned,
        max_fleet_per_centre=args.max_fleet,
        green_tat_limit=args.green_tat,
        amber_tat_limit=args.amber_tat,
    )
    print(
        scored[["city", "service_debt_score", "gate_status", "fleet_per_centre", "avg_tat_days"]].to_string(
            index=False
        )
    )

    if args.solve:
        print("\nMinimum-Intervention Plans (target: GREEN):")
        for _, row in scored.iterrows():
            plan = solve_min_interventions(
                row,
                max_fleet_per_centre=args.max_fleet,
                green_tat_limit=args.green_tat,
                amber_tat_limit=args.amber_tat,
                target_gate="GREEN",
            )
            if not plan["already_meets_target"]:
                print(
                    f"  - {plan['city']} ({plan['current_gate']} -> {plan['target_gate']}): "
                    f"+{plan['extra_centres']} centres, -{plan['tat_improvement']:.1f}d TAT, "
                    f"-{plan['parts_improvement']}% parts -> score {plan['projected_score']:.1f}"
                )

    if args.save_board:
        board_path = Path(args.save_board)
        bb = StatefulBlackboard.load_json(board_path) if board_path.exists() else StatefulBlackboard()
        appended = bb.record_portfolio_evaluation(
            scored_df=scored,
            max_fleet_per_centre=args.max_fleet,
            green_tat_limit=args.green_tat,
            amber_tat_limit=args.amber_tat,
            source_label=source_label,
        )
        bb.save_json(board_path)
        status = "appended new iteration" if appended else "deduplicated (unchanged state)"
        print(f"\nBlackboard {status} -> {board_path} (iter {bb.current_iteration}, {len(bb.entries)} entries)")

    return 0


def _cmd_audit_fixtures(_args: argparse.Namespace) -> int:
    rows = []
    for key, meta in BENCHMARK_RUN_FIXTURES.items():
        res = audit_extraction_csv(meta["csv"])
        rows.append({
            "Fixture": key,
            "Tool": meta["tool"],
            "Layer 1": "PASS" if res["strict_numeric_ok"] else "FAIL",
            "Violations": len(res["violations"]),
            "Basis Warnings": len(res["basis_warnings"]),
            "NOT_DISCLOSED": res["not_disclosed_count"],
            "Layer 2 City Gate": "PASS" if res["servicegate_city_ok"] else "BLOCKED",
        })
    print(f"FY26 Benchmark Fixtures ({len(rows)} recorded runs):")
    print(pd.DataFrame(rows).to_string(index=False))
    return 0


def _cmd_audit_extraction(args: argparse.Namespace) -> int:
    csv_text = Path(args.csv_path).read_text(encoding="utf-8-sig")
    res = audit_extraction_csv(csv_text)
    print(f"Layer 1 (Strict Numeric): {'PASS' if res['strict_numeric_ok'] else 'FAIL'}")
    print(f"Layer 2 (City Schema):    {'PASS' if res['servicegate_city_ok'] else 'BLOCKED'}")
    print(f"Disclosed numeric: {res['numeric_disclosed_count']} | NOT_DISCLOSED: {res['not_disclosed_count']}")
    if res["violations"]:
        print("\nViolations:")
        print(pd.DataFrame(res["violations"]).to_string(index=False))
    if res["basis_warnings"]:
        print("\nAccounting-Basis Warnings:")
        print(pd.DataFrame(res["basis_warnings"]).to_string(index=False))

    if args.save_board:
        board_path = Path(args.save_board)
        bb = StatefulBlackboard.load_json(board_path) if board_path.exists() else StatefulBlackboard()
        label = args.label or Path(args.csv_path).name
        bb.record_extraction_audit(
            run_key=args.run_key or Path(args.csv_path).stem,
            run_label=label,
            csv_text=csv_text,
            audit_result=res,
        )
        bb.save_json(board_path)
        print(f"\nAudit logged -> {board_path}")

    return 0 if res["strict_numeric_ok"] else 2


def _cmd_inspect_board(args: argparse.Namespace) -> int:
    bb = StatefulBlackboard.load_json(args.board_path)
    if args.swarms_bridge:
        print(json.dumps(to_irys_swarms_snapshot(bb), indent=2))
    else:
        print(json.dumps(bb.summary(), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ServiceGate CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_score = sub.add_parser("score", help="Score a city-level CSV (use '-' for sample data)")
    p_score.add_argument("csv_path", help="Path to CSV file or '-' for bundled sample data")
    p_score.add_argument("--max-fleet", type=int, default=1000)
    p_score.add_argument("--green-tat", type=float, default=2.5)
    p_score.add_argument("--amber-tat", type=float, default=5.0)
    p_score.add_argument("--solve", action="store_true", help="Print minimum interventions to hit GREEN")
    p_score.add_argument("--save-board", help="Persist or resume a StatefulBlackboard JSON file")
    p_score.set_defaults(func=_cmd_score)

    p_fix = sub.add_parser("audit-fixtures", help="Replay all 5 recorded FY26 benchmark runs")
    p_fix.set_defaults(func=_cmd_audit_fixtures)

    p_audit = sub.add_parser("audit-extraction", help="Audit an AI-extracted OEM benchmark CSV")
    p_audit.add_argument("csv_path", help="Path to raw CSV output file")
    p_audit.add_argument("--label", help="Human-readable run label")
    p_audit.add_argument("--run-key", help="Identifier key for blackboard deduplication")
    p_audit.add_argument("--save-board", help="Log the audit finding into a blackboard JSON file")
    p_audit.set_defaults(func=_cmd_audit_extraction)

    p_board = sub.add_parser("inspect-board", help="Validate and inspect a saved blackboard JSON")
    p_board.add_argument("board_path", help="Path to saved blackboard JSON file")
    p_board.add_argument("--swarms-bridge", action="store_true", help="Emit Irys Stateful Swarms bridge JSON")
    p_board.set_defaults(func=_cmd_inspect_board)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
