"""TypedDict state shared across the 9 LangGraph nodes.

LangGraph merges each node's returned dict into this state. `agent_runs` uses a
reducer so each node can append its trace entry without clobbering prior ones.
"""
from __future__ import annotations

from operator import add
from typing import Annotated, Any, TypedDict


class TriageState(TypedDict, total=False):
    # Identity / inputs (set once by the orchestrator before graph.invoke)
    ticket_id: int
    public_id: str
    original_text: str
    customer_name: str
    customer_email: str
    channel: str

    # Agent 1 — Language Detection & Translation
    detected_language: str | None
    working_text: str | None
    translation_notes: str | None

    # Agent 2 — Classification
    is_valid_complaint: bool | None
    invalid_reason: str | None
    category: str | None
    department: str | None

    # Agent 3 — Urgency
    urgency: str | None
    urgency_rationale: str | None

    # Agent 4 — Impact
    impact: str | None
    impact_rationale: str | None

    # Agent 5 — Priority (deterministic)
    priority: str | None
    sla_hours: int | None

    # Agent 6 — Knowledge
    knowledge: dict[str, Any]

    # Agent 7 — Resolution Drafting
    draft_resolution: str | None
    draft_confidence: float | None
    draft_citations: list[dict]

    # Agent 8 — Human Review Decision
    requires_human_review: bool | None
    review_reason: str | None

    # Agent 9 — Notification / Assignment
    assigned_officer: str | None
    assigned_officer_email: str | None
    notifications: list[dict]

    # Accumulator: each node appends one trace entry. The `add` reducer means
    # node returns of the form {"agent_runs": [entry]} concatenate rather than
    # overwrite.
    agent_runs: Annotated[list[dict], add]
