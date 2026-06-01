import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class PipelineContext:
    """Mutable bag passed through the pipeline. Each agent reads what it needs and
    writes its result back. The orchestrator persists snapshots to the DB."""

    ticket_id: int
    original_text: str
    customer_name: str = ""
    customer_email: str = ""
    channel: str = "web"

    # Populated by the LangGraph node wrapper from state.agent_runs. Maps
    # display agent name -> the JSON-serialisable output dict that agent
    # produced earlier in the pipeline. Every LLM-backed agent injects this
    # into its user prompt so the model sees what previous agents decided.
    prior_outputs: dict[str, Any] = field(default_factory=dict)

    def prior_outputs_json(self) -> str:
        """Pretty-printed JSON of all prior agent outputs, for prompt context."""
        if not self.prior_outputs:
            return "{}  // (this is the first LLM agent in the pipeline)"
        return json.dumps(self.prior_outputs, indent=2, ensure_ascii=False, default=str)

    detected_language: str | None = None
    working_text: str | None = None  # English text used downstream
    translation_notes: str | None = None

    is_valid_complaint: bool | None = None
    invalid_reason: str | None = None
    category: str | None = None
    department: str | None = None

    urgency: str | None = None
    urgency_rationale: str | None = None
    impact: str | None = None
    impact_rationale: str | None = None
    priority: str | None = None
    sla_hours: int | None = None

    knowledge: dict[str, Any] = field(default_factory=dict)
    draft_resolution: str | None = None
    draft_confidence: float | None = None
    draft_citations: list[dict] = field(default_factory=list)

    requires_human_review: bool | None = None
    review_reason: str | None = None

    assigned_officer: str | None = None
    assigned_officer_email: str | None = None
    notifications: list[dict] = field(default_factory=list)

    stopped: bool = False  # set if an early agent decides the pipeline should halt


SEVERITY_ORDER = {"Low": 1, "Medium": 2, "High": 3, "Critical": 4}
