"""Append-only, provenance-tracked Stateful Blackboard for ServiceGate.

Inspired by the persistent blackboard architecture in Irys Stateful Swarms
(https://github.com/dl1683/irys-stateful-swarms): instead of discarding
intermediate reasoning on every UI interaction, ServiceGate persists typed
entries (observation, calculation, analysis, gap, strategy) and targeted
signals (open / addressed / expired) with explicit upstream evidence links,
and supports validated JSON snapshot export and reload across sessions.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

SCHEMA_VERSION = "servicegate.stateful_blackboard.v1"
INSPIRED_BY_URL = "https://github.com/dl1683/irys-stateful-swarms"
ALLOWED_ENTRY_TYPES = ("observation", "calculation", "analysis", "gap", "strategy")
ALLOWED_SIGNAL_STATUSES = ("open", "addressed", "expired")
ALLOWED_PRIORITIES = ("high", "medium", "low")
_ID_SUFFIX_RE = re.compile(r"^[es](\d+)$")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _extract_numeric_suffix(identifier: str) -> int:
    match = _ID_SUFFIX_RE.match(identifier)
    return int(match.group(1)) if match else 0


def compute_state_fingerprint(
    scored_df: pd.DataFrame,
    max_fleet_per_centre: int,
    green_tat_limit: float,
    amber_tat_limit: float,
    source_label: str,
) -> str:
    """Return a deterministic full SHA-256 fingerprint for a scored portfolio state."""
    cols = [
        "city",
        "active_fleet",
        "service_centres",
        "avg_tat_days",
        "parts_pendency_pct",
        "service_debt_score",
        "gate_status",
    ]
    available = [c for c in cols if c in scored_df.columns]
    working = scored_df[available].copy()
    if "city" in working.columns:
        working["_sort_key"] = working["city"].astype(str).str.strip().str.lower()
        working = working.sort_values(["_sort_key", "city"]).drop(columns=["_sort_key"])
    records = working.to_dict(orient="records")
    payload = {
        "source": source_label,
        "policy": {
            "max_fleet_per_centre": int(max_fleet_per_centre),
            "green_tat_limit": float(green_tat_limit),
            "amber_tat_limit": float(amber_tat_limit),
        },
        "rows": records,
    }
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class BlackboardEntry:
    """Immutable typed analytical entry with explicit provenance."""

    id: str
    entry_type: str
    city: str
    iteration: int
    content: str
    source: str
    worker: str
    confidence: float
    evidence_refs: tuple[str, ...] = ()
    created_at: str = field(default_factory=_utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "entry_type": self.entry_type,
            "city": self.city,
            "iteration": self.iteration,
            "content": self.content,
            "source": self.source,
            "worker": self.worker,
            "confidence": self.confidence,
            "evidence_refs": list(self.evidence_refs),
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class BlackboardSignal:
    """Immutable snapshot of a targeted operational question (open -> addressed / expired)."""

    id: str
    signal_type: str
    city: str
    content: str
    priority: str
    status: str = "open"
    resolution_refs: tuple[str, ...] = ()
    iteration_created: int = 0
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.signal_type,
            "city": self.city,
            "content": self.content,
            "priority": self.priority,
            "status": self.status,
            "resolution_refs": list(self.resolution_refs),
            "iteration_created": self.iteration_created,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class StatefulBlackboard:
    """Append-only analytical memory with signal lifecycle and provenance tracking."""

    def __init__(self) -> None:
        self._entries: list[BlackboardEntry] = []
        self._signals: list[BlackboardSignal] = []
        self._entry_ids: set[str] = set()
        self._signal_ids: set[str] = set()
        self._next_entry_num: int = 1
        self._next_signal_num: int = 1
        self._iteration: int = 0
        self._last_state_fingerprint: str | None = None
        self._seen_sim_keys: set[str] = set()
        self._seen_extraction_keys: set[str] = set()

    @property
    def entries(self) -> tuple[BlackboardEntry, ...]:
        return tuple(self._entries)

    @property
    def signals(self) -> tuple[BlackboardSignal, ...]:
        return tuple(self._signals)

    @property
    def current_iteration(self) -> int:
        return self._iteration

    def add_entry(
        self,
        entry_type: str,
        city: str,
        content: str,
        source: str,
        worker: str,
        confidence: float = 1.0,
        evidence_refs: tuple[str, ...] = (),
        iteration: int | None = None,
    ) -> BlackboardEntry:
        """Append a validated immutable entry; verify all evidence_refs exist."""
        if entry_type not in ALLOWED_ENTRY_TYPES:
            raise ValueError(
                f"Invalid entry_type {entry_type!r}. Must be one of {ALLOWED_ENTRY_TYPES}."
            )
        conf = float(confidence)
        if not (math.isfinite(conf) and 0.0 <= conf <= 1.0):
            raise ValueError(f"confidence must be finite and between 0.0 and 1.0, got {confidence}.")
        missing_refs = [ref for ref in evidence_refs if ref not in self._entry_ids]
        if missing_refs:
            raise ValueError(f"Unknown evidence_refs: {missing_refs}")

        entry_id = f"e{self._next_entry_num:03d}"
        self._next_entry_num += 1
        entry = BlackboardEntry(
            id=entry_id,
            entry_type=entry_type,
            city=str(city).strip() or "PORTFOLIO",
            iteration=self._iteration if iteration is None else int(iteration),
            content=content,
            source=source,
            worker=worker,
            confidence=round(conf, 2),
            evidence_refs=tuple(evidence_refs),
        )
        self._entries.append(entry)
        self._entry_ids.add(entry_id)
        return entry

    def add_signal(
        self,
        city: str,
        content: str,
        priority: str = "high",
        signal_type: str = "question",
        iteration_created: int | None = None,
    ) -> BlackboardSignal:
        """Register a targeted open question on the blackboard."""
        if priority not in ALLOWED_PRIORITIES:
            raise ValueError(
                f"Invalid priority {priority!r}. Must be one of {ALLOWED_PRIORITIES}."
            )
        signal_id = f"s{self._next_signal_num:03d}"
        self._next_signal_num += 1
        signal = BlackboardSignal(
            id=signal_id,
            signal_type=signal_type,
            city=str(city).strip() or "PORTFOLIO",
            content=content,
            priority=priority,
            status="open",
            iteration_created=(
                self._iteration if iteration_created is None else int(iteration_created)
            ),
        )
        self._signals.append(signal)
        self._signal_ids.add(signal_id)
        return signal

    def update_signal(
        self,
        signal_id: str,
        status: str,
        resolution_refs: tuple[str, ...] = (),
    ) -> BlackboardSignal:
        """Transition a signal status and attach verified resolution entry IDs."""
        if status not in ALLOWED_SIGNAL_STATUSES:
            raise ValueError(
                f"Invalid status {status!r}. Must be one of {ALLOWED_SIGNAL_STATUSES}."
            )
        missing_refs = [ref for ref in resolution_refs if ref not in self._entry_ids]
        if missing_refs:
            raise ValueError(f"Unknown resolution_refs: {missing_refs}")
        for idx, signal in enumerate(self._signals):
            if signal.id == signal_id:
                merged_refs = list(signal.resolution_refs)
                for ref in resolution_refs:
                    if ref not in merged_refs:
                        merged_refs.append(ref)
                updated = replace(
                    signal,
                    status=status,
                    resolution_refs=tuple(merged_refs),
                    updated_at=_utc_now_iso(),
                )
                self._signals[idx] = updated
                return updated
        raise KeyError(f"Signal {signal_id!r} not found.")

    def record_portfolio_evaluation(
        self,
        scored_df: pd.DataFrame,
        max_fleet_per_centre: int,
        green_tat_limit: float,
        amber_tat_limit: float,
        source_label: str,
    ) -> bool:
        """Record a scored portfolio evaluation if state/policy changed.

        Returns True when a new iteration was appended, False when deduplicated.
        """
        fingerprint = compute_state_fingerprint(
            scored_df=scored_df,
            max_fleet_per_centre=max_fleet_per_centre,
            green_tat_limit=green_tat_limit,
            amber_tat_limit=amber_tat_limit,
            source_label=source_label,
        )
        if fingerprint == self._last_state_fingerprint:
            return False

        # Start iteration 0 on first evaluation, increment thereafter
        if self._last_state_fingerprint is None:
            self._iteration = 0
        else:
            self._iteration += 1
            now = _utc_now_iso()
            self._signals = [
                replace(sig, status="expired", updated_at=now)
                if sig.status == "open"
                else sig
                for sig in self._signals
            ]
        self._last_state_fingerprint = fingerprint
        self._seen_sim_keys.clear()

        it = self._iteration
        red_count = int(scored_df["gate_status"].str.startswith("RED").sum())
        amber_count = int(scored_df["gate_status"].str.startswith("AMBER").sum())
        green_count = int(scored_df["gate_status"].str.startswith("GREEN").sum())

        # 1. Seed planner: strategy + targeted portfolio question
        strategy = self.add_entry(
            entry_type="strategy",
            city="PORTFOLIO",
            content=(
                f"Evaluate {len(scored_df)} city/cities under guardrails: "
                f"max {max_fleet_per_centre} EVs/centre, Green TAT <= {green_tat_limit:.1f}d, "
                f"Amber TAT <= {amber_tat_limit:.1f}d (weights 35/40/25)."
            ),
            source=source_label,
            worker="seed_planner",
            confidence=1.0,
            iteration=it,
        )
        q_portfolio = self.add_signal(
            city="PORTFOLIO",
            content="Which cities fail the scaling gate and what operational bottleneck blocks each?",
            priority="high",
            iteration_created=it,
        )

        # 2. Per-city observation -> calculation -> analysis -> gap chain
        blocker_refs: list[str] = []
        for _, row in scored_df.iterrows():
            city = str(row["city"])
            fleet = int(row["active_fleet"])
            centres = int(row["service_centres"])
            tat = float(row["avg_tat_days"])
            parts = float(row["parts_pendency_pct"])
            fpc = float(row["fleet_per_centre"])
            score = float(row["service_debt_score"])
            gate = str(row["gate_status"])
            action = str(row["recommended_action"])

            obs = self.add_entry(
                entry_type="observation",
                city=city,
                content=(
                    f"{city} input metrics: {fleet:,} active EVs, {centres} service centre(s), "
                    f"{tat:.1f}d avg repair TAT, {parts:.0f}% parts pendency."
                ),
                source=source_label,
                worker="data_ingestor",
                confidence=1.0,
                evidence_refs=(strategy.id,),
                iteration=it,
            )
            calc = self.add_entry(
                entry_type="calculation",
                city=city,
                content=(
                    f"{city} fleet load = {fpc:.0f} EVs/centre; "
                    f"composite Service-Debt Score = {score:.1f}/100."
                ),
                source=source_label,
                worker="scoring_engine",
                confidence=1.0,
                evidence_refs=(obs.id,),
                iteration=it,
            )
            analysis = self.add_entry(
                entry_type="analysis",
                city=city,
                content=f"{city} gate decision: {gate}. Recommended action: {action}",
                source=source_label,
                worker="gate_evaluator",
                confidence=1.0,
                evidence_refs=(calc.id,),
                iteration=it,
            )

            if not gate.startswith("GREEN"):
                blockers: list[str] = []
                if centres <= 0 and fleet > 0:
                    blockers.append("zero active workshops for non-zero fleet")
                if fpc > max_fleet_per_centre:
                    blockers.append(
                        f"fleet load {fpc:.0f} > target {max_fleet_per_centre}/centre"
                    )
                if gate.startswith("RED") and tat > amber_tat_limit:
                    blockers.append(
                        f"TAT {tat:.1f}d > Amber limit {amber_tat_limit:.1f}d"
                    )
                elif tat > green_tat_limit:
                    blockers.append(
                        f"TAT {tat:.1f}d > Green limit {green_tat_limit:.1f}d"
                    )
                if parts >= 15:
                    blockers.append(f"parts pendency {parts:.0f}% >= 15% threshold")
                if gate.startswith("RED") and score >= 60:
                    blockers.append(f"composite score {score:.1f} >= 60.0 RED limit")
                elif gate.startswith("AMBER") and score >= 35:
                    blockers.append(f"composite score {score:.1f} >= 35.0 AMBER limit")
                gap = self.add_entry(
                    entry_type="gap",
                    city=city,
                    content=f"{city} blockers: " + ("; ".join(blockers) or "composite score threshold exceeded") + ".",
                    source=source_label,
                    worker="gate_evaluator",
                    confidence=0.95,
                    evidence_refs=(analysis.id,),
                    iteration=it,
                )
                blocker_refs.append(gap.id)
                target_gate = "AMBER" if gate.startswith("RED") else "GREEN"
                self.add_signal(
                    city=city,
                    content=f"What capacity/TAT/parts fix moves {city} from {gate.split(' ')[0]} to {target_gate}?",
                    priority="high" if gate.startswith("RED") else "medium",
                    iteration_created=it,
                )

        portfolio_summary = self.add_entry(
            entry_type="analysis",
            city="PORTFOLIO",
            content=(
                f"Portfolio snapshot (iteration {it}): {red_count} RED, "
                f"{amber_count} AMBER, {green_count} GREEN."
            ),
            source=source_label,
            worker="gate_evaluator",
            confidence=1.0,
            evidence_refs=tuple(blocker_refs) if blocker_refs else (strategy.id,),
            iteration=it,
        )
        self.update_signal(
            q_portfolio.id,
            status="addressed",
            resolution_refs=(portfolio_summary.id, *blocker_refs),
        )
        return True

    def record_simulation(
        self,
        city: str,
        before_row: pd.Series,
        after_row: pd.Series,
        extra_centres: int,
        tat_improvement: float,
        parts_improvement: int,
    ) -> bool:
        """Append a What-If simulation chained strictly to the gate evaluation.

        Returns False for no-op scenarios or duplicate parameters in the same iteration.
        """
        extra_c = int(extra_centres)
        tat_imp = round(float(tat_improvement), 2)
        parts_imp = int(parts_improvement)

        if extra_c == 0 and math.isclose(tat_imp, 0.0, abs_tol=1e-9) and parts_imp == 0:
            return False

        for col in ("service_debt_score", "gate_status"):
            if col not in before_row or col not in after_row:
                raise ValueError(f"before_row and after_row must include {col!r}.")

        sim_key = f"{self._iteration}|{city}|{extra_c}|{tat_imp}|{parts_imp}"
        if sim_key in self._seen_sim_keys:
            return False
        self._seen_sim_keys.add(sim_key)

        before_score = float(before_row["service_debt_score"])
        after_score = float(after_row["service_debt_score"])
        before_gate = str(before_row["gate_status"])
        after_gate = str(after_row["gate_status"])

        # Chain strictly to gate_evaluator analysis (never to a prior simulation)
        upstream = [
            e.id for e in reversed(self._entries)
            if e.city == city
            and e.entry_type == "analysis"
            and e.worker == "gate_evaluator"
            and e.iteration == self._iteration
        ]
        if not upstream:
            upstream = [
                e.id for e in reversed(self._entries)
                if e.city == city
                and e.entry_type == "analysis"
                and e.worker == "gate_evaluator"
            ]
        evidence = (upstream[0],) if upstream else ()

        calc = self.add_entry(
            entry_type="calculation",
            city=city,
            content=(
                f"What-If (+{extra_c} centres, -{tat_imp:.1f}d TAT, "
                f"-{parts_imp}% parts): score {before_score:.1f} -> {after_score:.1f} "
                f"({after_score - before_score:+.1f})."
            ),
            source="what_if_simulator",
            worker="simulator_worker",
            confidence=1.0,
            evidence_refs=evidence,
            iteration=self._iteration,
        )
        analysis = self.add_entry(
            entry_type="analysis",
            city=city,
            content=f"Simulated gate shift for {city}: {before_gate} -> {after_gate}.",
            source="what_if_simulator",
            worker="simulator_worker",
            confidence=1.0,
            evidence_refs=(calc.id,),
            iteration=self._iteration,
        )

        # Mark current-iteration open city signal addressed if gate tier improved
        rank = {"RED": 0, "AMBER": 1, "GREEN": 2}
        before_rank = rank.get(before_gate.split(" ")[0], 0)
        after_rank = rank.get(after_gate.split(" ")[0], 0)
        if after_rank > before_rank:
            for sig in list(self._signals):
                if (
                    sig.city == city
                    and sig.status == "open"
                    and sig.iteration_created == self._iteration
                ):
                    self.update_signal(
                        sig.id,
                        status="addressed",
                        resolution_refs=(analysis.id,),
                    )
                    break
        return True

    def record_extraction_audit(
        self,
        run_key: str,
        run_label: str,
        csv_text: str,
        audit_result: dict[str, Any],
        caveat: str = "",
    ) -> bool:
        """Append a 2-layer AI extraction CSV guardrail audit without altering city signals."""
        digest = hashlib.sha256(csv_text.strip().encode("utf-8")).hexdigest()[:12]
        audit_key = f"{self._iteration}|{run_key}|{digest}"
        if audit_key in self._seen_extraction_keys:
            return False
        self._seen_extraction_keys.add(audit_key)

        obs = self.add_entry(
            entry_type="observation",
            city="BENCHMARK",
            content=(
                f"Audited extraction CSV '{run_label}' ({audit_result['row_count']} row(s), "
                f"{audit_result['numeric_disclosed_count']} numeric cell(s), "
                f"{audit_result['not_disclosed_count']} NOT_DISCLOSED cell(s))."
            ),
            source=f"guardrail_lab:{run_key}",
            worker="extraction_auditor",
            confidence=1.0,
            iteration=self._iteration,
        )

        layer1_label = "PASS" if audit_result["strict_numeric_ok"] else "REJECTED"
        layer2_label = "PASS" if audit_result["servicegate_city_ok"] else "BLOCKED"
        calc = self.add_entry(
            entry_type="calculation",
            city="BENCHMARK",
            content=(
                f"Layer 1 strict numeric check: {layer1_label} "
                f"({len(audit_result['violations'])} violation(s)). "
                f"Layer 2 city-schema check: {layer2_label}."
            ),
            source=f"guardrail_lab:{run_key}",
            worker="schema_validator",
            confidence=1.0,
            evidence_refs=(obs.id,),
            iteration=self._iteration,
        )

        final_ref = calc.id
        gap_parts: list[str] = []
        if audit_result["violations"]:
            viol_text = "; ".join(
                f"{v['company']}.{v['column']}={v['value']!r} ({v['reason']})"
                for v in audit_result["violations"]
            )
            gap_parts.append(f"Strict CSV violation(s): {viol_text}")
        if not audit_result["servicegate_city_ok"] and audit_result["servicegate_city_error"]:
            gap_parts.append(f"City-gate block: {audit_result['servicegate_city_error']}")
        if caveat:
            gap_parts.append(f"Audit caveat: {caveat}")

        if gap_parts:
            gap = self.add_entry(
                entry_type="gap",
                city="BENCHMARK",
                content=" | ".join(gap_parts),
                source=f"guardrail_lab:{run_key}",
                worker="guardrail_gate",
                confidence=0.95,
                evidence_refs=(calc.id,),
                iteration=self._iteration,
            )
            final_ref = gap.id

        verdict = (
            "REJECTED at Layer 1 (strict numeric typing failed) before scoring."
            if not audit_result["strict_numeric_ok"]
            else (
                "PASSED Layer 1 strict numeric typing; held at Layer 2 pending city-level workshop data."
                if not audit_result["servicegate_city_ok"]
                else "PASSED both Layer 1 and Layer 2 validation."
            )
        )
        self.add_entry(
            entry_type="analysis",
            city="BENCHMARK",
            content=f"Guardrail verdict for '{run_label}': {verdict}",
            source=f"guardrail_lab:{run_key}",
            worker="guardrail_gate",
            confidence=1.0,
            evidence_refs=(final_ref,),
            iteration=self._iteration,
        )
        return True

    def summary(self) -> dict[str, Any]:
        """Return compact counts of blackboard state for KPI cards and README proofs."""
        by_type = {t: 0 for t in ALLOWED_ENTRY_TYPES}
        for e in self._entries:
            by_type[e.entry_type] += 1

        by_status = {s: 0 for s in ALLOWED_SIGNAL_STATUSES}
        for s in self._signals:
            by_status[s.status] += 1

        return {
            "iterations": self._iteration + (1 if self._entries else 0),
            "total_entries": len(self._entries),
            "entries_by_type": by_type,
            "total_signals": len(self._signals),
            "signals_by_status": by_status,
            "provenance_links": sum(len(e.evidence_refs) for e in self._entries),
        }

    def entries_dataframe(self) -> pd.DataFrame:
        rows = [
            {
                "ID": e.id,
                "Iter": e.iteration,
                "Type": e.entry_type,
                "City": e.city,
                "Worker": e.worker,
                "Confidence": e.confidence,
                "Evidence Refs": ", ".join(e.evidence_refs) if e.evidence_refs else "-",
                "Content": e.content,
                "Timestamp (UTC)": e.created_at,
            }
            for e in self._entries
        ]
        return pd.DataFrame(rows)

    def signals_dataframe(self) -> pd.DataFrame:
        rows = [
            {
                "ID": s.id,
                "Iter": s.iteration_created,
                "City": s.city,
                "Priority": s.priority,
                "Status": s.status,
                "Resolution Refs": ", ".join(s.resolution_refs) if s.resolution_refs else "-",
                "Question": s.content,
                "Updated (UTC)": s.updated_at,
            }
            for s in self._signals
        ]
        return pd.DataFrame(rows)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_VERSION,
            "inspired_by": INSPIRED_BY_URL,
            "meta": {
                "current_iteration": self._iteration,
                "last_state_fingerprint": self._last_state_fingerprint,
                "seen_sim_keys": sorted(self._seen_sim_keys),
                "seen_extraction_keys": sorted(self._seen_extraction_keys),
            },
            "summary": self.summary(),
            "entries": [e.to_dict() for e in self._entries],
            "signals": [s.to_dict() for s in self._signals],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> StatefulBlackboard:
        """Restore and validate a StatefulBlackboard from an exported v1 dict."""
        if not isinstance(payload, dict):
            raise ValueError("Blackboard snapshot must be a JSON object.")
        if payload.get("schema") != SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported schema {payload.get('schema')!r}. Expected {SCHEMA_VERSION!r}."
            )

        raw_entries = payload.get("entries")
        raw_signals = payload.get("signals")
        if not isinstance(raw_entries, list) or not isinstance(raw_signals, list):
            raise ValueError("Snapshot must contain 'entries' and 'signals' lists.")

        bb = cls()
        max_entry_num = 0
        max_iter_seen = 0

        for idx, raw in enumerate(raw_entries, start=1):
            if not isinstance(raw, dict):
                raise ValueError(f"Entry #{idx} must be an object.")
            entry_id = str(raw.get("id", "")).strip()
            if not entry_id or entry_id in bb._entry_ids:
                raise ValueError(f"Invalid or duplicate entry id: {entry_id!r}.")
            entry_type = raw.get("entry_type")
            if entry_type not in ALLOWED_ENTRY_TYPES:
                raise ValueError(f"Invalid entry_type {entry_type!r} in entry {entry_id!r}.")
            conf = float(raw.get("confidence", 1.0))
            if not (math.isfinite(conf) and 0.0 <= conf <= 1.0):
                raise ValueError(f"Invalid confidence {conf!r} in entry {entry_id!r}.")
            iteration = int(raw.get("iteration", 0))
            if iteration < 0:
                raise ValueError(f"Negative iteration {iteration} in entry {entry_id!r}.")
            refs_raw = raw.get("evidence_refs", [])
            if not isinstance(refs_raw, list):
                raise ValueError(f"evidence_refs must be a list in entry {entry_id!r}.")
            refs = tuple(str(r) for r in refs_raw)
            missing_refs = [r for r in refs if r not in bb._entry_ids]
            if missing_refs:
                raise ValueError(
                    f"Entry {entry_id!r} references missing/future evidence_refs: {missing_refs}"
                )

            entry = BlackboardEntry(
                id=entry_id,
                entry_type=entry_type,
                city=str(raw.get("city", "PORTFOLIO")).strip() or "PORTFOLIO",
                iteration=iteration,
                content=str(raw.get("content", "")),
                source=str(raw.get("source", "snapshot")),
                worker=str(raw.get("worker", "unknown")),
                confidence=round(conf, 2),
                evidence_refs=refs,
                created_at=str(raw.get("created_at") or _utc_now_iso()),
            )
            bb._entries.append(entry)
            bb._entry_ids.add(entry_id)
            max_entry_num = max(max_entry_num, _extract_numeric_suffix(entry_id))
            max_iter_seen = max(max_iter_seen, iteration)

        max_signal_num = 0
        for idx, raw in enumerate(raw_signals, start=1):
            if not isinstance(raw, dict):
                raise ValueError(f"Signal #{idx} must be an object.")
            sig_id = str(raw.get("id", "")).strip()
            if not sig_id or sig_id in bb._signal_ids:
                raise ValueError(f"Invalid or duplicate signal id: {sig_id!r}.")
            priority = raw.get("priority", "high")
            if priority not in ALLOWED_PRIORITIES:
                raise ValueError(f"Invalid priority {priority!r} in signal {sig_id!r}.")
            status = raw.get("status", "open")
            if status not in ALLOWED_SIGNAL_STATUSES:
                raise ValueError(f"Invalid status {status!r} in signal {sig_id!r}.")
            iter_created = int(raw.get("iteration_created", 0))
            if iter_created < 0:
                raise ValueError(f"Negative iteration_created {iter_created} in signal {sig_id!r}.")
            res_raw = raw.get("resolution_refs", [])
            if not isinstance(res_raw, list):
                raise ValueError(f"resolution_refs must be a list in signal {sig_id!r}.")
            res_refs = [str(r) for r in res_raw]
            missing_res = [r for r in res_refs if r not in bb._entry_ids]
            if missing_res:
                raise ValueError(
                    f"Signal {sig_id!r} references missing resolution_refs: {missing_res}"
                )

            created_at = str(raw.get("created_at") or _utc_now_iso())
            signal = BlackboardSignal(
                id=sig_id,
                signal_type=str(raw.get("type", "question")),
                city=str(raw.get("city", "PORTFOLIO")).strip() or "PORTFOLIO",
                content=str(raw.get("content", "")),
                priority=priority,
                status=status,
                resolution_refs=tuple(res_refs),
                iteration_created=iter_created,
                created_at=created_at,
                updated_at=str(raw.get("updated_at") or created_at),
            )
            bb._signals.append(signal)
            bb._signal_ids.add(sig_id)
            max_signal_num = max(max_signal_num, _extract_numeric_suffix(sig_id))
            max_iter_seen = max(max_iter_seen, iter_created)

        meta = payload.get("meta")
        if isinstance(meta, dict):
            meta_iter = meta.get("current_iteration")
            bb._iteration = max(max_iter_seen, int(meta_iter)) if meta_iter is not None else max_iter_seen
            fp = meta.get("last_state_fingerprint")
            bb._last_state_fingerprint = str(fp) if fp is not None else None
            bb._seen_sim_keys = {str(k) for k in meta.get("seen_sim_keys", [])}
            bb._seen_extraction_keys = {str(k) for k in meta.get("seen_extraction_keys", [])}
        else:
            bb._iteration = max_iter_seen
            bb._last_state_fingerprint = None

        bb._next_entry_num = max(max_entry_num + 1, len(bb._entries) + 1)
        bb._next_signal_num = max(max_signal_num + 1, len(bb._signals) + 1)
        return bb

    @classmethod
    def from_json(cls, raw_json: str) -> StatefulBlackboard:
        """Parse and validate a StatefulBlackboard from a JSON string."""
        try:
            payload = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON snapshot: {exc}") from exc
        return cls.from_dict(payload)

    def save_json(self, path: str | Path) -> Path:
        """Persist the blackboard snapshot to a UTF-8 JSON file on disk."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.to_json(), encoding="utf-8")
        return target

    @classmethod
    def load_json(cls, path: str | Path) -> StatefulBlackboard:
        """Load and validate a persisted blackboard JSON snapshot from disk."""
        return cls.from_json(Path(path).read_text(encoding="utf-8"))