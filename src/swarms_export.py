"""Adapter exporting ServiceGate's StatefulBlackboard to an Irys-compatible envelope."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from src.blackboard import (
    INSPIRED_BY_URL,
    SCHEMA_VERSION as SERVICEGATE_BLACKBOARD_SCHEMA,
    StatefulBlackboard,
)

SWARMS_BRIDGE_SCHEMA = "servicegate.irys_swarms_bridge.v1"


def to_irys_swarms_snapshot(
    blackboard: StatefulBlackboard,
    task_id: str = "servicegate-fy26-e2w-readiness",
    source_corpus: tuple[str, ...] = (
        "Ather Energy Annual Report FY25-26",
        "Ola Electric Q4 FY26 Press Release",
    ),
) -> dict[str, Any]:
    """Convert a StatefulBlackboard into a portable Irys Stateful Swarms bridge JSON."""
    entries = [
        {
            "id": e.id,
            "type": e.entry_type,
            "scope": e.city,
            "iteration": e.iteration,
            "content": e.content,
            "supports": list(e.evidence_refs),
            "confidence": e.confidence,
            "worker": e.worker,
            "source": e.source,
            "created_at": e.created_at,
        }
        for e in blackboard.entries
    ]
    signals = [
        {
            "id": s.id,
            "type": s.signal_type,
            "scope": s.city,
            "question": s.content,
            "priority": s.priority,
            "status": s.status,
            "resolution_refs": list(s.resolution_refs),
            "iteration_created": s.iteration_created,
            "updated_at": s.updated_at,
        }
        for s in blackboard.signals
    ]
    return {
        "schema": SWARMS_BRIDGE_SCHEMA,
        "source_schema": SERVICEGATE_BLACKBOARD_SCHEMA,
        "upstream_reference": INSPIRED_BY_URL,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "task": {
            "task_id": task_id,
            "domain": "india-e2w-service-debt",
            "corpus": list(source_corpus),
        },
        "summary": blackboard.summary(),
        "swarm": {
            "entries": entries,
            "signals": signals,
        },
    }


def to_irys_swarms_json(
    blackboard: StatefulBlackboard,
    task_id: str = "servicegate-fy26-e2w-readiness",
) -> str:
    """Serialize the Irys-compatible bridge snapshot as formatted JSON."""
    return json.dumps(to_irys_swarms_snapshot(blackboard, task_id=task_id), indent=2)