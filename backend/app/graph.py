"""LangGraph StateGraph wiring the 9 agents.

Topology:

    START
      |
      v
    language ----> classification --(invalid)----------------------------------+
                          |                                                    |
                          |(valid)                                             |
                          v                                                    |
                       urgency -> impact -> priority -> knowledge ->           |
                          resolution -> review --------------------> notification
                                                                          |
                                                                          v
                                                                         END

Each node wraps the existing agent function (which operates on a
PipelineContext) and returns only the partial state updates LangGraph will
merge. Per-node timing + output is appended to state["agent_runs"], which the
orchestrator then persists to AgentRun rows for observability.
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from .agents import (
    classification,
    impact,
    knowledge,
    language,
    notification,
    priority,
    resolution,
    review,
    urgency,
)
from .agents.base import PipelineContext
from .graph_state import TriageState


# (step number, display name, callable taking PipelineContext)
AGENT_NODES: dict[str, tuple[int, str, Callable[[PipelineContext], dict]]] = {
    "language":       (1, "Language Detection & Translation", language.run),
    "classification": (2, "Complaint Classification",         classification.run),
    "urgency":        (3, "Urgency Agent",                    urgency.run),
    "impact":         (4, "Impact Agent",                     impact.run),
    "priority":       (5, "Priority Assignment",              priority.run),
    "knowledge":      (6, "Knowledge Agent",                  knowledge.run),
    "resolution":     (7, "Resolution Drafting Agent",        resolution.run),
    "review":         (8, "Human Review Decision Agent",      review.run),
    "notification":   (9, "Notification Agent",               notification.run),
}


# Fields that flow between agents in the PipelineContext.
_CTX_FIELDS = (
    "detected_language", "working_text", "translation_notes",
    "is_valid_complaint", "invalid_reason", "category", "department",
    "urgency", "urgency_rationale", "impact", "impact_rationale",
    "priority", "sla_hours", "knowledge",
    "draft_resolution", "draft_confidence", "draft_citations",
    "requires_human_review", "review_reason",
    "assigned_officer", "assigned_officer_email", "notifications",
)


def _ctx_from_state(state: TriageState) -> PipelineContext:
    """Build a PipelineContext hydrated from the current LangGraph state."""
    ctx = PipelineContext(
        ticket_id=state["ticket_id"],
        original_text=state["original_text"],
        customer_name=state.get("customer_name", ""),
        customer_email=state.get("customer_email", ""),
        channel=state.get("channel", "web"),
    )
    for f in _CTX_FIELDS:
        v = state.get(f)
        if v is not None:
            setattr(ctx, f, v)

    # Chain prior agents' outputs into ctx so each LLM prompt can include them.
    # We keep only the "output" payload (not timing/status) since that is what
    # the next agent reasons about.
    for run in state.get("agent_runs", []):
        name = run.get("agent_name")
        output = run.get("output")
        if name and output is not None:
            ctx.prior_outputs[name] = output

    return ctx


def _state_updates(ctx: PipelineContext) -> dict[str, Any]:
    """Snapshot the PipelineContext into a partial state dict."""
    return {field: getattr(ctx, field) for field in _CTX_FIELDS}


def _make_node(node_name: str):
    step, display_name, fn = AGENT_NODES[node_name]

    def node(state: TriageState) -> dict[str, Any]:
        started = datetime.utcnow()
        ctx = _ctx_from_state(state)
        t0 = time.perf_counter()
        error: str | None = None
        try:
            output = fn(ctx) or {}
        except Exception as exc:  # noqa: BLE001
            output = {}
            error = f"{type(exc).__name__}: {exc}"
        duration_ms = int((time.perf_counter() - t0) * 1000)

        if error:
            status = "error"
        elif isinstance(output, dict) and output.get("skipped"):
            status = "skipped"
        else:
            status = "ok"

        run_entry = {
            "step": step,
            "agent_name": display_name,
            "node_name": node_name,
            "status": status,
            "started_at": started.isoformat(),
            "finished_at": datetime.utcnow().isoformat(),
            "duration_ms": duration_ms,
            "input_summary": _summarize_input(ctx, step),
            "output": output,
            "error": error,
        }

        updates = _state_updates(ctx)
        updates["agent_runs"] = [run_entry]
        return updates

    node.__name__ = node_name
    return node


def _summarize_input(ctx: PipelineContext, step: int) -> str:
    if step == 1:
        return (ctx.original_text or "")[:200]
    if step == 2:
        return (ctx.working_text or ctx.original_text or "")[:200]
    if step in (3, 4):
        return f"cat={ctx.category}; text={(ctx.working_text or '')[:140]}"
    if step == 5:
        return f"impact={ctx.impact}; urgency={ctx.urgency}"
    if step == 6:
        return f"cat={ctx.category}; q={(ctx.working_text or '')[:140]}"
    if step == 7:
        primary = (ctx.knowledge or {}).get("primary") or []
        return f"priority={ctx.priority}; sources={[r['id'] for r in primary[:3]]}"
    if step == 8:
        return f"priority={ctx.priority}; conf={ctx.draft_confidence}"
    if step == 9:
        return f"review={ctx.requires_human_review}; dept={ctx.department}"
    return ""


def _classification_router(state: TriageState) -> str:
    """Conditional edge: invalid complaints skip the resolution path entirely."""
    if state.get("is_valid_complaint") is False:
        return "notification"
    return "urgency"


def build_graph():
    g: StateGraph = StateGraph(TriageState)

    for name in AGENT_NODES:
        g.add_node(name, _make_node(name))

    g.add_edge(START, "language")
    g.add_edge("language", "classification")
    g.add_conditional_edges(
        "classification",
        _classification_router,
        {"urgency": "urgency", "notification": "notification"},
    )
    g.add_edge("urgency", "impact")
    g.add_edge("impact", "priority")
    g.add_edge("priority", "knowledge")
    g.add_edge("knowledge", "resolution")
    g.add_edge("resolution", "review")
    g.add_edge("review", "notification")
    g.add_edge("notification", END)

    return g.compile()


# Module-level compiled graph — built once at import.
GRAPH = build_graph()
