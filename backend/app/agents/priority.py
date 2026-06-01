"""Agent 5: Priority Assignment (Impact x Urgency).

Pure deterministic step. Combines impact and urgency into P1..P4 and sets the SLA
clock. Matrix:

                    Urgency
                 Crit  High  Med  Low
    Impact Crit  P1    P1    P2   P2
           High  P1    P2    P2   P3
           Med   P2    P2    P3   P3
           Low   P2    P3    P3   P4
"""
from __future__ import annotations

from .base import PipelineContext

_LVL = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}

# rows = impact, cols = urgency, both ordered Critical, High, Medium, Low
_MATRIX = [
    ["P1", "P1", "P2", "P2"],
    ["P1", "P2", "P2", "P3"],
    ["P2", "P2", "P3", "P3"],
    ["P2", "P3", "P3", "P4"],
]

# SLA clock per CMRL Customer Care policy.
# P1 (urgent AND severe): act within 1 hour.
# P2 / P3 / P4: all resolved inside a single business day (< 24h).
SLA_HOURS = {"P1": 1, "P2": 4, "P3": 12, "P4": 23}


def compute(impact: str, urgency: str) -> tuple[str, int]:
    i = _LVL.get(impact, _LVL["Low"])
    u = _LVL.get(urgency, _LVL["Low"])
    p = _MATRIX[i][u]
    return p, SLA_HOURS[p]


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}
    priority, sla = compute(ctx.impact or "Low", ctx.urgency or "Low")
    ctx.priority = priority
    ctx.sla_hours = sla
    return {
        "impact": ctx.impact,
        "urgency": ctx.urgency,
        "priority": priority,
        "sla_hours": sla,
        "matrix_cell": f"impact={ctx.impact} x urgency={ctx.urgency} -> {priority}",
    }
