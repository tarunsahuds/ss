"""Pipeline orchestration.

Creates a Ticket row, invokes the compiled LangGraph (see app/graph.py), then
persists the per-node traces emitted by the graph as AgentRun rows. The graph
itself owns the topology and conditional routing (invalid complaints skip the
resolution path); this module owns persistence + final-status accounting.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from .graph import AGENT_NODES, GRAPH
from .graph_state import TriageState
from .models import AgentRun, Ticket


# Preserved for backwards-compat with anything importing AGENT_STEPS.
AGENT_STEPS = [(display, fn) for _name, (_step, display, fn) in AGENT_NODES.items()]


def _new_public_id() -> str:
    return "CMRL-" + uuid.uuid4().hex[:8].upper()


def create_ticket(
    db: Session,
    *,
    text: str,
    customer_name: str,
    customer_email: str,
    channel: str,
) -> Ticket:
    ticket = Ticket(
        public_id=_new_public_id(),
        customer_name=customer_name,
        customer_email=customer_email,
        channel=channel,
        original_text=text,
        status="received",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def run_pipeline(db: Session, ticket: Ticket) -> Ticket:
    """Run the 9-agent LangGraph against a Ticket and persist the traces."""
    initial_state: TriageState = {
        "ticket_id": ticket.id,
        "public_id": ticket.public_id,
        "original_text": ticket.original_text,
        "customer_name": ticket.customer_name,
        "customer_email": ticket.customer_email,
        "channel": ticket.channel,
        # initialise mutable accumulators so reducers have something to fold into
        "knowledge": {},
        "draft_citations": [],
        "notifications": [],
        "agent_runs": [],
    }

    final_state: dict[str, Any] = GRAPH.invoke(initial_state)

    # Persist each per-node trace as an AgentRun row.
    for entry in final_state.get("agent_runs", []):
        db.add(
            AgentRun(
                ticket_id=ticket.id,
                step=entry["step"],
                agent_name=entry["agent_name"],
                status=entry["status"],
                started_at=_parse(entry.get("started_at")),
                finished_at=_parse(entry.get("finished_at")),
                duration_ms=entry.get("duration_ms"),
                input_summary=entry.get("input_summary"),
                output=_jsonable(entry.get("output")),
                error=entry.get("error"),
            )
        )

    _apply_state_to_ticket(ticket, final_state)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def _parse(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso)
    except Exception:
        return None


def _apply_state_to_ticket(ticket: Ticket, state: dict[str, Any]) -> None:
    detected = state.get("detected_language")
    working = state.get("working_text")

    ticket.detected_language = detected
    # Always persist an English working text — even when source was English.
    ticket.translated_text = working

    ticket.is_valid_complaint = state.get("is_valid_complaint")
    ticket.invalid_reason = state.get("invalid_reason")
    ticket.category = state.get("category")
    ticket.department = state.get("department")
    ticket.urgency = state.get("urgency")
    ticket.impact = state.get("impact")
    ticket.priority = state.get("priority")
    ticket.sla_hours = state.get("sla_hours")
    ticket.draft_resolution = state.get("draft_resolution")
    ticket.draft_confidence = state.get("draft_confidence")
    ticket.requires_human_review = state.get("requires_human_review")
    ticket.review_reason = state.get("review_reason")
    ticket.assigned_officer = state.get("assigned_officer")
    ticket.assigned_officer_email = state.get("assigned_officer_email")

    kb = state.get("knowledge") or {}
    if kb:
        ticket.knowledge_sources = _jsonable(
            {
                "primary": [_trim_kb(r) for r in (kb.get("primary") or [])],
                "fallback": [_trim_kb(r) for r in (kb.get("fallback") or [])],
                "used_fallback": kb.get("used_fallback"),
                "top_score": kb.get("top_score"),
            }
        )

    if state.get("is_valid_complaint") is False:
        ticket.status = "closed_invalid"
    elif state.get("requires_human_review"):
        ticket.status = "awaiting_human_review"
    else:
        ticket.status = "auto_sent"


def _trim_kb(r: dict) -> dict:
    return {
        "id": r["id"],
        "source": r["source"],
        "title": r["title"],
        "score": r["score"],
        "bm25": r["bm25"],
        "semantic": r["semantic"],
    }


def _jsonable(v: Any) -> Any:
    """Best-effort JSON-friendly conversion (numpy scalars, etc.)."""
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if isinstance(v, tuple):
        return [_jsonable(x) for x in v]
    if hasattr(v, "item"):
        try:
            return v.item()
        except Exception:
            return str(v)
    return v
