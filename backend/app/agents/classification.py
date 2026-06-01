"""Agent 2: Complaint Classification.

Decides whether the message is a valid complaint AND (when valid) routes it to
a category/department.

Invalid buckets (the message is removed from the resolution path):
  A) General Enquiry  — a question with no grievance / no negative experience.
  B) Spam             — advertising, promo, gibberish, automated junk.
  C) Unrelated Topic  — not about CMRL services (other transport, politics, etc.).

DEFAULT POSTURE: if there is ANY plausible operational grievance about CMRL,
treat it as a valid complaint. The cost of mis-routing a complaint to "General
Enquiry" is much higher than the cost of running the remaining agents on a
weak complaint.
"""
from __future__ import annotations

import re

from ..llm import chat_json
from .base import PipelineContext


VALID_CATEGORIES = [
    ("Ticketing / TVM", "Station Operations"),
    ("Ticketing / Smart Card", "Revenue & AFC"),
    ("Ticketing / AFC", "Revenue & AFC"),
    ("Safety / Vertical Transport", "Station Operations - Safety"),
    ("Accessibility / Vertical Transport", "Station Operations"),
    ("Train Operations", "Operations Control Centre"),
    ("Train Operations / Rolling Stock", "Rolling Stock - Maintenance"),
    ("Lost & Found", "Station Operations"),
    ("Customer Service / Security Conduct", "Security (CISF / Contract)"),
    ("Civil / Station Maintenance", "Station Maintenance"),
    ("Multi-modal / Feeder Bus", "Multi-modal Integration"),
    ("Construction / Community", "Phase 2 Project"),
    ("Other", "Customer Care"),
]

CATEGORY_LIST_STR = "\n".join(f"- {c} -> {d}" for c, d in VALID_CATEGORIES)


SYSTEM = """You are Agent 2 (Complaint Classification) in the Chennai Metro
Rail Limited (CMRL) triage pipeline. Your output drives the conditional edge
that decides whether the rest of the pipeline runs at all.

TASK
1. Decide whether the customer message is a VALID complaint about CMRL.
2. If VALID, route to exactly one category from the allowed list provided in
   the user message (each maps to a department).
3. If INVALID, label it as exactly one of:
     - "General Enquiry"  (a question, no grievance)
     - "Spam"             (junk / promo / gibberish / obvious test strings)
     - "Unrelated Topic"  (real message, not about CMRL — e.g. MTC bus,
                            Southern Railway, suburban EMU, politics)

WHAT COUNTS AS A COMPLAINT
- Any negative experience, service failure, safety concern, financial loss,
  accessibility issue, staff or vendor conduct issue, infrastructure
  problem, delay, cancellation, or operational grievance about CMRL —
  including its trains, stations, ticketing, AFC, lifts/escalators,
  security, civil maintenance, feeder buses, and Phase 2 construction.
- Implicit grievances count ("Why are the toilets always dirty?" is a
  cleanliness complaint).
- Compliments mixed with grievance are VALID — route on the grievance.
- A CMRL-related SUGGESTION ("please add cycle stands at X") is a VALID
  low-priority complaint. Route to "Other" if no specific category fits.

POSTURE — read carefully
- The cost of mislabelling a real complaint as General Enquiry is HIGH (the
  passenger never gets resolution). The cost of running the rest of the
  pipeline on a soft complaint is LOW. WHEN IN DOUBT, CHOOSE VALID.
- A sentence ending in "?" can still be a complaint. Do not let punctuation
  override grievance language.
- Pick Spam only when the message clearly is not from a real passenger.

REASONING — CHAIN OF THOUGHT (do this internally, then emit JSON)
Step A — Quick screen for non-complaints:
  * Obvious spam signals (promotional links, repeated junk chars, test strings)?
  * Real message but not about CMRL (other operator named, no CMRL context)?
  * Pure information request with zero grievance language?
Step B — If none of the screens fire, treat as VALID.
Step C — Pick the SINGLE best category by matching the dominant grievance:
  * injury / fall / fire / smoke -> Safety / Vertical Transport
  * lift/escalator out-of-service, no injury -> Accessibility / Vertical Transport
  * in-train AC / doors / coach / brake / ride comfort -> Train Operations / Rolling Stock
  * delay / cancellation / signalling / schedule -> Train Operations
  * token vending machine money/token issue -> Ticketing / TVM
  * smart card / NCMC / top-up issue -> Ticketing / Smart Card
  * gate didn't open / QR didn't scan / double-charge -> Ticketing / AFC
  * lost item on train / platform / station -> Lost & Found
  * rude / abusive staff or security -> Customer Service / Security Conduct
  * leakage / dirt / toilets / signage / lighting -> Civil / Station Maintenance
  * feeder bus / last-mile -> Multi-modal / Feeder Bus
  * Phase 2 construction noise / dust / disruption -> Construction / Community
  * none of the above clearly fits -> Other
Step D — Department is fully determined by the category (see the allowed
  list in the user message).
Step E — Set confidence in [0,1] based on how clean the category match is.

OUTPUT — return ONLY a JSON object matching the schema. The "reasoning"
field is your internal chain-of-thought (1-3 sentences); it is not sent to
the customer but is logged for observability.
"""

SCHEMA = (
    '{ "reasoning": "string, 1-3 sentences of chain-of-thought (steps A-E)", '
    '"is_valid_complaint": true | false, '
    '"invalid_reason": "General Enquiry" | "Spam" | "Unrelated Topic" | null, '
    '"category": "one of the allowed categories, or null when invalid", '
    '"department": "one of the allowed departments, or null when invalid", '
    '"confidence": number between 0 and 1, '
    '"rationale": "one short sentence summarising the final decision" }'
)


# ---------------- heuristic fallback (no-LLM) ----------------

_SPAM_PATTERNS = [
    re.compile(r"https?://", re.I),
    re.compile(r"\b(free|promo|discount|offer|prize|giveaway|lottery|winner)\b", re.I),
    re.compile(r"\b(buy now|click here|whatsapp \+?\d{6,})\b", re.I),
    re.compile(r"^(test|asdf|qwerty|abc|123)+\W*$", re.I),
    re.compile(r"(.)\1{6,}"),  # 7+ of the same character in a row
]

_ENQUIRY_PATTERNS = [
    re.compile(r"^\s*(what|when|where|who|how|is|are|does|do|can|could|may)\b", re.I),
    re.compile(r"\bplease (tell|let me know|confirm|advise)\b", re.I),
    re.compile(r"\b(timings|hours of operation|fare|rate|price|frequency|schedule)\b", re.I),
]

_UNRELATED_PATTERNS = [
    re.compile(r"\b(mtc bus|mtc|share auto|share-auto|suburban|emu|southern railway|gst|election|politic|cricket|weather|imd)\b", re.I),
]

# Operational nouns that indicate the message is genuinely about CMRL service.
# If a short message contains NONE of these AND NONE of the grievance words,
# it has no actionable content for triage -> spam.
_OPERATIONAL_NOUNS = re.compile(
    r"\b("
    # Generic CMRL nouns
    r"metro|cmrl|station|platform|train|coach|gate|lift|elevator|escalator|"
    r"tvm|token|ticket|fare|card|smart card|ncmc|qr|afc|"
    r"refund|reimburs\w*|balance|charge\w*|debit\w*|credit\w*|"
    r"officer|staff|guard|security|cisf|housekeeping|"
    r"toilet|washroom|signage|signal|signalling|lighting|"
    r"escalator|wheelchair|stroller|"
    r"feeder bus|last mile|construction|phase 2|"
    r"upi|utr|rs\.?\s?\d|inr|rupees?|"
    # Common CMRL station names (Phase 1)
    r"wimco nagar|washermanpet|chennai central|egmore|government estate|"
    r"thousand lights|ag[- ]?dms|teynampet|nandanam|saidapet|little mount|"
    r"guindy|alandur|airport|vadapalani|ashok nagar|ekkattuthangal|"
    r"arumbakkam|koyambedu|cmbt|anna nagar|tirumangalam|adyar|meenambakkam|"
    # Common Phase 2 / project areas
    r"poonamallee|porur|sholinganallur|siruseri|lighthouse|kilpauk"
    r")\b",
    re.I,
)

# Words that strongly imply a grievance. Used to OVERRIDE an enquiry pattern
# match (a customer can phrase a real complaint as a question).
_GRIEVANCE_WORDS = re.compile(
    r"\b("
    r"not working|doesn'?t work|didn'?t work|did not work|broken|stuck|"
    r"refund\w*|charged twice|double charge|extra charge|"
    r"rude|misbehav\w*|abus\w*|shout\w*|insult\w*|"
    r"delay\w*|cancel\w*|"
    r"lost|missing|stolen|theft|"
    r"unsafe|dangerous|risk|hazard\w*|"
    r"fell|fall|fallen|injur\w*|hurt|bleed\w*|bruis\w*|faint\w*|"
    r"leak\w*|wet|slippery|"
    r"dirty|filthy|stink\w*|smell\w*|unhygien\w*|cockroach|garbage|"
    r"noise|noisy|loud|"
    r"crowded|overcrowd\w*|push\w*|"
    r"ate my|swallow\w*|took my money|did not dispense|"
    r"no response|no reply|no action|ignored|"
    r"poor service|bad service|worst|terrible|horrible|disappointed|frustrated|angry|"
    r"complaint|grievance|issue|problem"
    r")\b",
    re.I,
)


def _route(text: str) -> tuple[str, str]:
    """Best-effort category/department from keyword cues.

    Rule order is meaningful — earlier rules take precedence. Safety + project
    categories are checked first so generic words like 'balance' or 'signal'
    don't pull a real safety incident into Smart Card or Train Operations.
    """
    t = text.lower()
    rules: list[tuple[str, str, str]] = [
        # 1. Safety incidents on vertical transport — highest precedence.
        (r"\b(escalator|elevator|lift)\b.{0,80}\b(fell|fall|fallen|"
         r"injur\w*|hurt|bruis\w*|bleed\w*|trip\w*|fainted|"
         r"stopped (suddenly|abruptly|all of a sudden))\b",
         "Safety / Vertical Transport", "Station Operations - Safety"),
        # Same incident in the reverse word order ("she fell on the escalator").
        (r"\b(fell|fall|fallen|injur\w*|bruis\w*)\b.{0,80}\b(escalator|elevator|lift)\b",
         "Safety / Vertical Transport", "Station Operations - Safety"),

        # 2. Phase 2 / construction — beats generic 'signal' or 'train' below.
        (r"\b(phase 2|phase-2|construction site|piling|"
         r"jackhammer|night work|noise barrier|tnpcb)\b",
         "Construction / Community", "Phase 2 Project"),

        # 3. Conduct / security — before generic train rules.
        (r"\b(security guard|cisf|frisking|"
         r"rude|misbehav\w*|abus\w*|shout\w*|insult\w*|"
         r"discourteous|harass\w*)\b",
         "Customer Service / Security Conduct", "Security (CISF / Contract)"),

        # 4. Lost & Found.
        (r"\b(lost|left behind|forgot|missing item|"
         r"found my|wallet|purse|laptop|umbrella)\b",
         "Lost & Found", "Station Operations"),

        # 5. Ticketing-family.
        (r"\b(tvm|token vending|token machine|stuck note|ate.{0,8}note|did(n'?t| not) dispense)\b",
         "Ticketing / TVM", "Station Operations"),
        (r"\b(smart card|travel card|ncmc|top[- ]?up|recharge)\b|"
         r"\bcard balance\b",
         "Ticketing / Smart Card", "Revenue & AFC"),
        (r"\b(qr ticket|afc gate|gate did(n'?t| not)|tap (in|out)|"
         r"double[- ]?charge|charged twice|fare double)\b",
         "Ticketing / AFC", "Revenue & AFC"),

        # 6. Accessibility on vertical transport (no injury) — after the safety rule.
        (r"\b(escalator|lift|elevator|wheelchair|tactile path)\b",
         "Accessibility / Vertical Transport", "Station Operations"),

        # 7. Rolling stock (in-train issues).
        (r"\b(ac|air[- ]?condition\w*|hvac|cooling|stuffy|humid)\b.{0,60}"
         r"\b(coach|train|compartment)\b",
         "Train Operations / Rolling Stock", "Rolling Stock - Maintenance"),
        (r"\b(coach \d|coach number|train (door|brake|jerk)|rolling stock)\b",
         "Train Operations / Rolling Stock", "Rolling Stock - Maintenance"),

        # 8. Civil / station maintenance.
        (r"\b(leak|leakage|seepage|water on (the )?floor|wet floor|"
         r"slippery|dirty|filthy|stink\w*|toilet|washroom|"
         r"garbage|paint peel|broken tile|broken floor|signage|lighting)\b",
         "Civil / Station Maintenance", "Station Maintenance"),

        # 9. Multi-modal.
        (r"\b(feeder bus|last[- ]?mile|auto stand|share auto)\b",
         "Multi-modal / Feeder Bus", "Multi-modal Integration"),

        # 10. Generic train operations — lowest precedence (catches plain delay).
        (r"\b(train (delay|delayed|late|cancelled|cancel|held up)|"
         r"signalling|signal fault|occ|frequency|schedule)\b",
         "Train Operations", "Operations Control Centre"),
        (r"\b(delay\w*|cancel\w*)\b.{0,60}\b(train|service)\b",
         "Train Operations", "Operations Control Centre"),
    ]
    for pattern, cat, dep in rules:
        if re.search(pattern, t, re.I):
            return cat, dep
    return "Other", "Customer Care"


def _heuristic(text: str) -> dict:
    """Fallback when the LLM is unavailable. Defaults to VALID complaint, but
    filters out (a) empty / spam / promo content, (b) substanceless inputs
    that have no CMRL operational content AND no grievance words,
    (c) clearly unrelated topics, (d) pure questions with no grievance."""
    t = (text or "").strip()
    if len(t) < 3:
        return {
            "is_valid_complaint": False,
            "invalid_reason": "Spam",
            "category": None,
            "department": None,
            "confidence": 0.7,
            "rationale": "Heuristic: empty / near-empty message.",
        }

    if any(p.search(t) for p in _SPAM_PATTERNS):
        return {
            "is_valid_complaint": False,
            "invalid_reason": "Spam",
            "category": None,
            "department": None,
            "confidence": 0.75,
            "rationale": "Heuristic: spam-like signals (links / repeated chars / test strings).",
        }

    has_grievance = bool(_GRIEVANCE_WORDS.search(t))
    has_operational_noun = bool(_OPERATIONAL_NOUNS.search(t))
    word_count = len(t.split())

    # Substanceless input: short message with no grievance AND no CMRL
    # operational nouns. "HELLO WORLD", "hi", "test", "ok" all fall here.
    # We require at least 8 words OR a CMRL keyword to treat the message as
    # something the pipeline can act on.
    if not has_grievance and not has_operational_noun and word_count < 8:
        return {
            "is_valid_complaint": False,
            "invalid_reason": "Spam",
            "category": None,
            "department": None,
            "confidence": 0.7,
            "rationale": (
                "Heuristic: no grievance language and no CMRL operational "
                "content — treated as junk / placeholder."
            ),
        }

    if any(p.search(t) for p in _UNRELATED_PATTERNS) and not has_grievance:
        return {
            "is_valid_complaint": False,
            "invalid_reason": "Unrelated Topic",
            "category": None,
            "department": None,
            "confidence": 0.75,
            "rationale": "Heuristic: references non-CMRL transport / unrelated topic.",
        }

    # Pure enquiry: starts with a question word AND has no grievance language.
    is_enquiry = any(p.search(t) for p in _ENQUIRY_PATTERNS)
    if is_enquiry and not has_grievance and "?" in t and len(t) < 200:
        return {
            "is_valid_complaint": False,
            "invalid_reason": "General Enquiry",
            "category": None,
            "department": None,
            "confidence": 0.65,
            "rationale": "Heuristic: short question with no grievance language.",
        }

    cat, dep = _route(t)
    return {
        "is_valid_complaint": True,
        "invalid_reason": None,
        "category": cat,
        "department": dep,
        "confidence": 0.55,
        "rationale": f"Heuristic: treated as valid complaint, routed to {cat}.",
    }


def run(ctx: PipelineContext) -> dict:
    text = ctx.working_text or ctx.original_text
    fallback = _heuristic(text)

    out = chat_json(
        SYSTEM,
        f"PRIOR AGENT OUTPUTS (JSON):\n{ctx.prior_outputs_json()}\n\n"
        f"ALLOWED CATEGORIES (category -> department):\n{CATEGORY_LIST_STR}\n\n"
        f"WORKING CUSTOMER MESSAGE (English, between markers):\n<<<\n{text}\n>>>",
        schema_hint=SCHEMA,
        temperature=0.0,
        fallback=fallback,
    )

    ctx.is_valid_complaint = bool(out.get("is_valid_complaint"))
    if ctx.is_valid_complaint:
        ctx.category = out.get("category") or "Other"
        ctx.department = out.get("department") or "Customer Care"
        ctx.invalid_reason = None
    else:
        ctx.invalid_reason = out.get("invalid_reason") or "General Enquiry"
        ctx.category = None
        ctx.department = None
        ctx.stopped = True

    return out
