"""Agent 4: Impact Agent.

Scores how much CMRL's business / passenger operations are affected, on a
4-level scale. Impact is about SCOPE — number of passengers affected,
operational / financial exposure, regulatory / safety exposure.
(Time-pressure is scored separately by the Urgency agent.)
"""
from __future__ import annotations

import re

from ..llm import chat_json
from .base import PipelineContext


SYSTEM = """You are Agent 4 (Impact) in the Chennai Metro Rail Limited (CMRL)
triage pipeline. You ONLY assess SCOPE — number of passengers, stations or
trains affected, plus financial, regulatory and reputational exposure.
Never conflate impact with time-pressure (that is the Urgency agent's job).

OUTPUT SCALE: Critical / High / Medium / Low (must be one of these strings).

RUBRIC

Critical:
  - Line-wide or system-wide disruption (multiple stations / both lines).
  - Serious passenger harm: hospitalisation, fracture, severe injury,
    fatality, mass casualty risk.
  - Regulatory / legal exposure: police case, court notice, FIR threatened
    by customer, RTI, regulator notice, MoHUA escalation.
  - Reputational crisis: viral social-media pickup, mainstream press,
    MP/MLA reference.

High:
  - Whole-station impact (all AFC gates down, station closed, lift out for
    days).
  - Many passengers (>50) affected by the same incident.
  - Peak-hour or festival-day operational deficiency (crowds amplify scope).
  - Significant financial exposure (>= Rs.1,00,000) or systematic
    reconciliation issue across many transactions.
  - Vulnerable group at scale (accessibility blockage; schoolchildren
    stranded en masse).
  - Repeated / pattern complaint indicating a systemic problem.

Medium:
  - Single-asset impact (one train run, one gate, one TVM, one coach,
    one staff member).
  - A handful of passengers impacted.
  - Moderate financial exposure (Rs.1,000 - Rs.99,999) for one customer.
  - Single discourtesy / conduct incident.
  - Documented bruise / minor injury for one person (BUMPED to High if
    elderly / child / pregnant / PwD via overrides).

Low:
  - Single-passenger inconvenience with no wider effect.
  - Small amounts (< Rs.1,000), suggestions, generic feedback.
  - One-off cleanliness / signage observation.

OVERRIDES — apply BEFORE finalising the level (do not double-count):
  - Documented injury -> at least High; hospitalisation / fracture /
    severe injury -> Critical.
  - Regulatory / legal / media exposure language -> at least High.
  - Accessibility blockage at any station entry affecting all PwD users
    -> at least High.
  - Peak-hour or festival-day incident -> bump UP one level vs the same
    event off-peak.

REASONING — CHAIN OF THOUGHT (do internally, then emit JSON)
Step A — Read the customer message and PRIOR AGENT OUTPUTS (urgency level,
  category, language) for context.
Step B — Identify scope: how many passengers, stations, trains, gates,
  TVMs are touched? What is the financial / regulatory / reputational
  exposure?
Step C — Map scope to one of Critical / High / Medium / Low using the rubric.
Step D — Apply CMRL overrides if any fire.
Step E — Confirm you are scoring scope, not time-pressure.

OUTPUT — return ONLY a JSON object matching the schema. The "reasoning"
field is your internal chain-of-thought (1-2 sentences); "affected_scope"
names what is affected (e.g., "single passenger" / "one train run" /
"whole station" / "system-wide"); "rationale" is a one-line summary.
"""

SCHEMA = (
    '{ "reasoning": "string, 1-2 sentences of chain-of-thought (steps A-E)", '
    '"impact": "Critical|High|Medium|Low", '
    '"affected_scope": "string e.g. single passenger / one train / whole station / line / system", '
    '"rationale": "one short sentence summarising the final decision" }'
)


_CRITICAL_PAT = re.compile(
    r"\b(hospitali[sz]\w*|fatal\w*|death|died|killed|fractur\w*|broken bone|"
    r"unconscious|coma|mass casualt\w*|line[- ]wide|service[- ]wide|"
    r"media coverage|viral|news report|court|legal notice|"
    r"\bfir\b|regulator)\b",
    re.I,
)
_HIGH_PAT = re.compile(
    r"\b(injur\w*|hurt|bleed\w*|bruis\w*|all passengers|every passenger|"
    r"whole station|entire station|"
    r"wheelchair|elderly|senior citizen|pregnan\w*|"
    r"systematic|systemic|recurring|every day|daily for|repeatedly|"
    r"rs\.?\s?1[,.]?\d{2,}|"  # rough — Rs.100, Rs.1,000, Rs.1.5 lakh, etc.
    r"crore|lakh|"
    r"feeder bus|fleet)\b",
    re.I,
)
_MEDIUM_PAT = re.compile(
    r"\b(train|coach|gate|tvm|smart card|signal\w*|"
    r"delay\w*|cancel\w*|"
    r"rude|misbehav\w*|abus\w*|"
    r"refund\w*|charged twice|double charge|"
    r"few passengers|several passengers)\b",
    re.I,
)


def _heuristic(text: str, category: str | None) -> dict:
    t = text or ""
    if _CRITICAL_PAT.search(t):
        return {
            "impact": "Critical",
            "affected_scope": "wide / severe",
            "rationale": "Severe harm or line-wide / regulatory language.",
        }
    if _HIGH_PAT.search(t):
        return {
            "impact": "High",
            "affected_scope": "many passengers or vulnerable group",
            "rationale": "Wider scope or vulnerable-group impact.",
        }
    if _MEDIUM_PAT.search(t) or (category and category.startswith("Train Operations")):
        return {
            "impact": "Medium",
            "affected_scope": "single train run / single asset / handful of passengers",
            "rationale": "Operational issue affecting a station or run.",
        }
    return {
        "impact": "Low",
        "affected_scope": "single passenger",
        "rationale": "Single-passenger inconvenience.",
    }


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}
    text = ctx.working_text or ctx.original_text
    fallback = _heuristic(text, ctx.category)
    out = chat_json(
        SYSTEM,
        f"PRIOR AGENT OUTPUTS (JSON):\n{ctx.prior_outputs_json()}\n\n"
        f"WORKING CUSTOMER MESSAGE (English, between markers):\n<<<\n{text}\n>>>",
        schema_hint=SCHEMA,
        temperature=0.0,
        fallback=fallback,
    )
    ctx.impact = out.get("impact") or "Low"
    ctx.impact_rationale = out.get("rationale")
    return out
