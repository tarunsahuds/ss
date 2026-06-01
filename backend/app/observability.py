"""Agent observability: KPI aggregation over Ticket and AgentRun rows.

Volumes are small enough (a single FastAPI process backed by SQLite) that we
compute percentiles in Python rather than relying on engine-specific functions.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Iterable

from sqlalchemy.orm import Session

from .models import AgentRun, Ticket
from .pipeline import AGENT_STEPS


def _percentile(sorted_values: list[float], pct: float) -> float | None:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * pct
    lo = int(k)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = k - lo
    return sorted_values[lo] * (1 - frac) + sorted_values[hi] * frac


def _agent_step_lookup() -> dict[str, int]:
    return {name: idx for idx, (name, _) in enumerate(AGENT_STEPS, start=1)}


def _pipeline_durations(tickets: Iterable[Ticket]) -> list[int]:
    out: list[int] = []
    for t in tickets:
        if not t.runs:
            continue
        total = sum((r.duration_ms or 0) for r in t.runs)
        if total > 0:
            out.append(total)
    return out


def collect_kpis(db: Session) -> dict:
    tickets: list[Ticket] = db.query(Ticket).all()
    runs: list[AgentRun] = db.query(AgentRun).all()

    # --- ticket-level aggregates ---
    status_counter: Counter[str] = Counter(t.status for t in tickets)
    priority_counter: Counter[str] = Counter((t.priority or "unset") for t in tickets)
    department_counter: Counter[str] = Counter((t.department or "unassigned") for t in tickets)

    pending = [t for t in tickets if t.status == "awaiting_human_review"]
    auto_sent = status_counter.get("auto_sent", 0)
    decided = auto_sent + status_counter.get("awaiting_human_review", 0)
    auto_send_rate = (auto_sent / decided) if decided else None

    pipeline_durations = sorted(_pipeline_durations(tickets))
    avg_pipeline_ms = (
        sum(pipeline_durations) / len(pipeline_durations) if pipeline_durations else None
    )
    p50_pipeline_ms = _percentile(pipeline_durations, 0.50)
    p95_pipeline_ms = _percentile(pipeline_durations, 0.95)

    # --- per-agent aggregates ---
    step_lookup = _agent_step_lookup()
    by_agent: dict[str, dict] = defaultdict(
        lambda: {
            "agent_name": "",
            "step": 0,
            "runs": 0,
            "ok": 0,
            "skipped": 0,
            "errors": 0,
            "durations": [],
            "last_error": None,
            "last_error_at": None,
        }
    )
    for r in runs:
        bucket = by_agent[r.agent_name]
        bucket["agent_name"] = r.agent_name
        bucket["step"] = step_lookup.get(r.agent_name, 0)
        bucket["runs"] += 1
        if r.status == "ok":
            bucket["ok"] += 1
        elif r.status == "skipped":
            bucket["skipped"] += 1
        elif r.status == "error":
            bucket["errors"] += 1
            if (
                bucket["last_error_at"] is None
                or (r.finished_at and r.finished_at > bucket["last_error_at"])
            ):
                bucket["last_error"] = r.error
                bucket["last_error_at"] = r.finished_at
        if r.duration_ms is not None and r.status != "skipped":
            bucket["durations"].append(int(r.duration_ms))

    agents_payload: list[dict] = []
    for name, _ in AGENT_STEPS:
        b = by_agent.get(name) or {
            "agent_name": name,
            "step": step_lookup[name],
            "runs": 0,
            "ok": 0,
            "skipped": 0,
            "errors": 0,
            "durations": [],
            "last_error": None,
            "last_error_at": None,
        }
        durations = sorted(b["durations"])
        agents_payload.append(
            {
                "agent_name": name,
                "step": step_lookup[name],
                "runs": b["runs"],
                "ok": b["ok"],
                "skipped": b["skipped"],
                "errors": b["errors"],
                "success_rate": (b["ok"] / b["runs"]) if b["runs"] else None,
                "avg_ms": (sum(durations) / len(durations)) if durations else None,
                "p50_ms": _percentile(durations, 0.50),
                "p95_ms": _percentile(durations, 0.95),
                "max_ms": durations[-1] if durations else None,
                "last_error": b["last_error"],
                "last_error_at": (
                    b["last_error_at"].isoformat() if b["last_error_at"] else None
                ),
            }
        )

    # --- pending queue (oldest first by SLA pressure) ---
    pending.sort(key=lambda t: (_priority_order(t.priority), t.created_at))
    pending_queue = [
        {
            "public_id": t.public_id,
            "created_at": t.created_at.isoformat(),
            "priority": t.priority,
            "category": t.category,
            "department": t.department,
            "assigned_officer": t.assigned_officer,
            "review_reason": t.review_reason,
            "age_minutes": int(max(0, (datetime.utcnow() - t.created_at).total_seconds() // 60)),
            "sla_hours": t.sla_hours,
        }
        for t in pending
    ]

    return {
        "as_of": datetime.utcnow().isoformat(timespec="seconds"),
        "tickets": {
            "total": len(tickets),
            "by_status": dict(status_counter),
            "by_priority": dict(priority_counter),
            "by_department": dict(department_counter),
            "pending_human_review": len(pending),
            "auto_sent": auto_sent,
            "auto_send_rate": auto_send_rate,
            "avg_pipeline_ms": avg_pipeline_ms,
            "p50_pipeline_ms": p50_pipeline_ms,
            "p95_pipeline_ms": p95_pipeline_ms,
        },
        "agents": agents_payload,
        "pending_review_queue": pending_queue,
    }


def collect_agent_runs(
    db: Session, *, agent_name: str | None, limit: int
) -> list[dict]:
    q = db.query(AgentRun, Ticket).join(Ticket, Ticket.id == AgentRun.ticket_id)
    if agent_name:
        q = q.filter(AgentRun.agent_name == agent_name)
    q = q.order_by(AgentRun.started_at.desc()).limit(limit)
    rows = q.all()
    return [
        {
            "ticket_public_id": ticket.public_id,
            "ticket_priority": ticket.priority,
            "step": run.step,
            "agent_name": run.agent_name,
            "status": run.status,
            "started_at": run.started_at.isoformat(),
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "duration_ms": run.duration_ms,
            "input_summary": run.input_summary,
            "error": run.error,
        }
        for run, ticket in rows
    ]


_PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3, None: 4}


def _priority_order(p: str | None) -> int:
    return _PRIORITY_ORDER.get(p, 5)
