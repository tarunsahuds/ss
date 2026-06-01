from datetime import datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class ComplaintIn(BaseModel):
    customer_name: str = ""
    customer_email: str = ""
    channel: str = "web"
    text: str = Field(min_length=2)


class AgentRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    step: int
    agent_name: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    duration_ms: int | None
    input_summary: str | None
    output: dict | None
    error: str | None


class TicketSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    public_id: str
    created_at: datetime
    status: str
    priority: str | None
    urgency: str | None
    impact: str | None
    category: str | None
    department: str | None
    assigned_officer: str | None
    requires_human_review: bool | None


class TicketDetail(TicketSummary):
    customer_name: str
    customer_email: str
    channel: str
    original_text: str
    detected_language: str | None
    translated_text: str | None
    is_valid_complaint: bool | None
    invalid_reason: str | None
    sla_hours: int | None
    knowledge_sources: dict[str, Any] | None
    draft_resolution: str | None
    draft_confidence: float | None
    review_reason: str | None
    assigned_officer_email: str | None
    runs: list[AgentRunOut]
