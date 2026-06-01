"""Agent 3: Urgency Agent.

Scores how quickly action is required, on a 4-level scale.

URGENCY is about TIME-PRESSURE, not about how many people are affected.
"Impact" (Agent 4) handles scope and exposure.
"""
from __future__ import annotations

import re

from ..llm import chat_json
from .base import PipelineContext


SYSTEM = """You are Agent 3 (Urgency) in the Chennai Metro Rail Limited (CMRL)
triage pipeline. You ONLY assess TIME-PRESSURE. Scope / population impact is
the Impact agent's job — never conflate the two.

OUTPUT SCALE: Critical / High / Medium / Low (must be one of these strings).

RUBRIC

Critical (act within ~1 hour):
  - Active passenger safety risk: injury, fall, fire, smoke, electrocution,
    person on track, evacuation in progress.
  - Active threat / theft / harassment in progress.
  - Critical infrastructure failure happening NOW (signalling/OHE outage
    stopping services, train stuck between stations, station-wide AFC outage).
  - Explicit + credible safety wording ("fainted on platform", "bleeding",
    "child stuck in doors", "fire on coach").

High (act within hours, same day):
  - Issue is live RIGHT NOW or obviously ongoing and impeding a passenger's
    journey (stranded, lift out, train held, gate stuck).
  - Peak-hour service deficiency on a working day blocking commuters.
  - Customer-stated deadline within the next 24 hours (flight, exam,
    interview, hospital appointment).
  - Daily commuter with a broken / wrongly hot-listed smart card (active
    compounding loss).
  - Lift out at the only accessible entry, today.

Medium (act within 1-3 working days):
  - Recent incident (today / yesterday) but no longer live.
  - One-off refund / reimbursement request, no further loss accruing.
  - Discomfort / service-quality grievance that is not preventing travel.

Low (act within a working week):
  - Mild dissatisfaction, suggestions, generic feedback.
  - Aged events with no continuing impact.

CMRL-SPECIFIC OVERRIDES — apply BEFORE finalising the level:
  - Last-train / first-train scenario -> at least High; bump to Critical if
    the passenger is stranded with no alternative transport tonight.
  - Vulnerable group in distress (senior citizen, child, pregnant woman,
    PwD, visually impaired) -> bump UP one level.
  - Festival / special-event day -> bump UP one level vs the same event off-peak.

REASONING — CHAIN OF THOUGHT (do internally, then emit JSON)
Step A — Read the customer message and the PRIOR AGENT OUTPUTS to pick up
  context (category, language, working text).
Step B — Identify the strongest time-pressure signal in the message. Note
  the literal phrase(s) you used.
Step C — Map that signal to one of Critical / High / Medium / Low using the
  rubric above.
Step D — Apply CMRL-specific overrides if any fire. Do not double-count.
Step E — Confirm you are scoring time-pressure, not scope.

OUTPUT — return ONLY a JSON object matching the schema. The "reasoning"
field is your internal chain-of-thought (1-2 sentences across steps A-E);
"signals" is the literal phrases you keyed on; "rationale" is a one-line
summary of the final decision.
"""

SCHEMA = (
    '{ "reasoning": "string, 1-2 sentences of chain-of-thought (steps A-E)", '
    '"urgency": "Critical|High|Medium|Low", '
    '"signals": ["literal phrases/facts from the message that drove the score"], '
    '"rationale": "one short sentence summarising the final decision" }'
)


# Heuristic patterns for the no-LLM fallback.
# Stems like 'injur' must allow inflections — \binjur\w*\b catches injure, injured, injury, injuries.
_CRITICAL_PAT = re.compile(
    r"\b(injur\w*|fell|fall|fallen|bleed\w*|bruis\w*|fire|smoke|burn\w*|"
    r"electrocut\w*|shock|fainted|unconscious|evacuat\w*|trapped|"
    r"about to die|someone could die|hospitali[sz]\w*|fractur\w*)\b",
    re.I,
)
_HIGH_PAT = re.compile(
    r"\b(right now|happening now|currently|stuck|stranded|"
    r"blocking|blocked|out of service|out-of-service|"
    r"urgent|immediately|asap|today|need.{0,15}today|"
    r"flight tomorrow|interview tomorrow|exam tomorrow|"
    r"won'?t open|not opening|won'?t close|not closing|"
    r"rude|misbehav\w*|abus\w*|shout\w*)\b",
    re.I,
)
_MEDIUM_PAT = re.compile(
    r"\b(yesterday|last (night|evening|monday|tuesday|wednesday|"
    r"thursday|friday|saturday|sunday|week)|refund\w*|reimburs\w*|"
    r"charged twice|double charge|delay\w*)\b",
    re.I,
)


def _heuristic(text: str) -> dict:
    t = text or ""
    if _CRITICAL_PAT.search(t):
        return {
            "urgency": "Critical",
            "rationale": "Safety / injury wording present.",
            "signals": _CRITICAL_PAT.findall(t)[:4],
        }
    if _HIGH_PAT.search(t):
        return {
            "urgency": "High",
            "rationale": "Active / ongoing issue or near-term deadline.",
            "signals": _HIGH_PAT.findall(t)[:4],
        }
    if _MEDIUM_PAT.search(t):
        return {
            "urgency": "Medium",
            "rationale": "Recent but not live; refund / past delay.",
            "signals": _MEDIUM_PAT.findall(t)[:4],
        }
    return {"urgency": "Low", "rationale": "No strong urgency cue.", "signals": []}


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}
    text = ctx.working_text or ctx.original_text
    fallback = _heuristic(text)
    out = chat_json(
        SYSTEM,
        f"PRIOR AGENT OUTPUTS (JSON):\n{ctx.prior_outputs_json()}\n\n"
        f"WORKING CUSTOMER MESSAGE (English, between markers):\n<<<\n{text}\n>>>",
        schema_hint=SCHEMA,
        temperature=0.0,
        fallback=fallback,
    )
    ctx.urgency = out.get("urgency") or "Low"
    ctx.urgency_rationale = out.get("rationale")
    return out
