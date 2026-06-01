"""Agent 8: Human Review Decision Agent.

Gatekeeper before dispatch. Decides whether the drafted resolution may be
auto-sent to the customer OR must be escalated for a human to review and approve.

Rules-first, LLM-assisted second:
  1. Hard policy rules (priority, safety, regulatory) ALWAYS force escalation.
  2. Confidence threshold on the draft.
  3. Knowledge-retrieval quality threshold.
  4. (Optional) LLM second-opinion when rules pass, for an extra sanity check.

Returns ESCALATE or AUTO_SEND with a structured reason.
"""
from __future__ import annotations

import re

from .base import PipelineContext


# Categories where the draft always needs a human eye before going out.
SAFETY_CATEGORIES = {
    "Safety / Vertical Transport",
    "Customer Service / Security Conduct",
}

# Word-boundary patterns so "fir" doesn't match "confirmed", "fire" doesn't
# match "firearm" inside a longer policy word, etc. Each pattern represents a
# concept that a human should sign off on before CMRL commits to it externally.
POLICY_SENSITIVE_PATTERNS = {
    "refund / reimbursement": re.compile(
        r"\b(refund|reimburs|compensation|ex[- ]?gratia|payout)\b", re.I
    ),
    "medical / injury": re.compile(
        r"\b(medical|injur|hospital|ambulance|first aid|fracture|bruis|bleed|fainted)\b",
        re.I,
    ),
    "legal / police / media": re.compile(
        r"\b(fir|police|lawyer|legal|court|notice|media|press|news|reporter|rti|"
        r"consumer forum|ombudsman)\b",
        re.I,
    ),
    "vulnerable group": re.compile(
        r"\b(child|children|minor|elderly|senior citizen|pregnan|wheelchair|"
        r"visually impaired|hearing impaired|disabled|pwd)\b",
        re.I,
    ),
}


AUTO_SEND_CONFIDENCE_THRESHOLD = 0.60
WEAK_KB_TOP_SCORE_THRESHOLD = 0.35


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}

    reasons: list[str] = []

    # Rule 1 — Priority gate. P1 must always be reviewed.
    if ctx.priority == "P1":
        reasons.append("Priority is P1 (Critical) — policy requires human review.")

    # Rule 2 — Safety / conduct categories always reviewed.
    if (ctx.category or "") in SAFETY_CATEGORIES:
        reasons.append(
            f"Category '{ctx.category}' is safety / conduct sensitive — always reviewed."
        )

    # Rule 3 — Policy-sensitive language in the customer message OR the draft.
    text_to_scan = (
        f"{ctx.working_text or ''}\n\n{ctx.draft_resolution or ''}"
    )
    matched: list[str] = []
    for label, pat in POLICY_SENSITIVE_PATTERNS.items():
        m = pat.search(text_to_scan)
        if m:
            matched.append(f"{label} ('{m.group(0).lower()}')")
    if matched:
        reasons.append(
            "Policy-sensitive language present: " + "; ".join(matched) + "."
        )

    # Rule 4 — Weak retrieval forced a policy fallback with very weak score.
    kb = ctx.knowledge or {}
    if kb.get("used_fallback") and (kb.get("top_score") or 0.0) < WEAK_KB_TOP_SCORE_THRESHOLD:
        reasons.append(
            "No strong Freshdesk match (top score "
            f"{kb.get('top_score', 0):.2f}); relied on policy fallback."
        )

    # Rule 5 — Drafter confidence below threshold.
    conf = ctx.draft_confidence or 0.0
    if conf < AUTO_SEND_CONFIDENCE_THRESHOLD:
        reasons.append(
            f"Drafting confidence {conf:.2f} below the "
            f"{AUTO_SEND_CONFIDENCE_THRESHOLD:.2f} auto-send threshold."
        )

    requires_review = bool(reasons)
    ctx.requires_human_review = requires_review
    ctx.review_reason = " ".join(reasons) if requires_review else "All auto-send criteria met."

    return {
        "requires_human_review": requires_review,
        "decision": "ESCALATE" if requires_review else "AUTO_SEND",
        "reasons": reasons,
        "thresholds": {
            "auto_send_confidence": AUTO_SEND_CONFIDENCE_THRESHOLD,
            "weak_kb_top_score": WEAK_KB_TOP_SCORE_THRESHOLD,
        },
    }
