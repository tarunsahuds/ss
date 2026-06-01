"""Agent 7: Resolution Drafting Agent.

Drafts the customer-facing response. The draft is:
  - GROUNDED in retrieved knowledge (prior Freshdesk resolutions and/or CMRL
    policy excerpts) — no invented facts;
  - AUGMENTED with the ticket context (category, priority, SLA) and the
    assigned nodal officer's domain;
  - CITED — includes the IDs of the snippets relied on (FD-xxxxx historical
    ticket or POL-xxxxx policy).
"""
from __future__ import annotations

from ..knowledge_data import NODAL_OFFICERS
from ..llm import chat_json
from .base import PipelineContext


SYSTEM = """You are the Resolution Drafting agent for Chennai Metro Rail
Limited (CMRL). You draft the customer-facing response that the Human Review
agent will check and the nodal officer will own.

THE READER IS A PASSENGER. Write to them, not about them. Use plain English,
short sentences, and an empathic-but-professional tone. CMRL's voice is
respectful, accountable, and concrete.

MANDATORY STRUCTURE (every draft, in this order)

  1. SALUTATION
     - "Dear {customer_name}," when a name is given; otherwise "Dear passenger,".
  2. ACKNOWLEDGEMENT + EMPATHY (1-2 sentences)
     - Reflect the specific issue (station, time, asset) back to the
       passenger so they know they were heard.
     - Apologise once for the inconvenience / distress when there is a
       genuine grievance. Skip apology for pure information / suggestion
       categories.
  3. WHAT WE ARE DOING (2-4 sentences)
     - State the concrete CMRL action: routing to {department}, who will
       contact them ({nodal_officer.name}), and what will happen.
     - Quote any specific commitment found in the knowledge snippets
       VERBATIM if it applies (e.g., a refund process or assistance offer).
       Do NOT invent commitments.
  4. WHAT THE PASSENGER CAN DO (1-3 bullet-free lines)
     - The single most useful next step: share a UTR / UPI txn ID / QR
       ticket / time stamp / photo; visit a counter; expect a call.
  5. SLA in plain English
     - "Our nodal officer will get back to you within {sla} hour(s) as per
       our {priority} priority service level." Use "hour" / "hours"
       correctly.
  6. CLOSING
     - Nodal officer's name + email on one line.
     - Sign-off: "Regards,\\nChennai Metro Rail Customer Care".

GROUNDING RULES — hard
  - Use ONLY facts from the customer's message, the ticket metadata, the
    nodal officer's domain, and the provided knowledge snippets.
  - Do NOT invent station-specific facts, refund amounts, names, dates,
    timelines, SLAs, or vendor commitments.
  - If the snippets don't contain enough for a specific remedy, say so
    honestly. A vague-but-true draft beats a confident-but-wrong one.
  - Cite every snippet you actually relied on in the `citations` array.

HARD DO-NOTs
  - No internal jargon (OCC, AFC, NCMC) without a plain-English gloss the
    first time it appears.
  - No defensive or blame-shifting language ("as per our terms..." / "you
    should have..."). Lead with accountability.
  - No promises of compensation, free travel passes, refunds, or
    disciplinary action against staff unless the snippet contains the
    same promise.
  - No emoji. No exclamation marks. No marketing language.
  - Do NOT mention the priority bucket name ("P1") to the passenger; say
    "urgent" or "high priority" in plain English.

LENGTH
  - 90-180 words total. Be specific, not verbose.

CONFIDENCE RUBRIC (you MUST set this)
  - >= 0.80  Primary Freshdesk top score >= 0.70 AND the snippet's
             resolution maps cleanly to this customer's situation.
  - 0.60-0.79 Decent primary match (score 0.50-0.70), or strong policy
              snippet covers the case generally but not specifically.
  - 0.40-0.59 Weak retrieval; you wrote a safe acknowledgement and a
              hand-off to the nodal officer without specific remedy.
  - < 0.40   You don't really know — must be reviewed.

OUTPUT — return ONLY the JSON object described in the schema.
"""

SCHEMA = (
    '{ "reasoning": "string, 1-3 sentences of chain-of-thought on (a) the customer\'s core grievance, (b) what the snippets actually support, (c) the plan for the draft", '
    '"draft": "string, customer-ready response, ~90-180 words, no markdown, no bullets unless the situation warrants", '
    '"confidence": number 0..1 (use the confidence rubric in the system prompt), '
    '"citations": [ { "id": "string", "source": "freshdesk|policy", "title": "string" } ], '
    '"notes": "string, brief drafter notes for the human reviewer (not sent to customer)" }'
)


def _heuristic_draft(ctx: PipelineContext, officer: dict) -> dict:
    """Build a safe, generic acknowledgement when no LLM is available.

    We do NOT splice in the matched snippet's resolution verbatim because
    those resolutions reference very specific facts (station IDs, audit logs,
    promised refunds) that may not apply to the current customer.
    """
    primary = (ctx.knowledge or {}).get("primary") or []
    fallback = (ctx.knowledge or {}).get("fallback") or []
    src = primary[0] if primary else (fallback[0] if fallback else None)
    cite = []
    related_line = ""
    if src:
        cite = [{"id": src["id"], "source": src["source"], "title": src["title"]}]
        related_line = (
            f" We found a related precedent ({src['id']}: {src['title']}) and will "
            f"use it to guide our handling."
        )

    name = ctx.customer_name or "passenger"
    sla = ctx.sla_hours or 23
    draft = (
        f"Dear {name},\n\n"
        f"Thank you for writing to Chennai Metro Rail. We have received your complaint "
        f"about {ctx.category or 'this matter'} and have routed it to the "
        f"{ctx.department or 'Customer Care'} team. Based on the details you provided, "
        f"this has been assigned priority {ctx.priority or 'P4'} with an SLA of "
        f"{sla} hours.{related_line} "
        f"Our nodal officer, {officer['name']}, will review the case and reach out to "
        f"you with the next steps within the SLA window. If you have additional "
        f"information (transaction IDs, photos, time stamps), please reply to this "
        f"message so we can include them in the case file.\n\n"
        f"Regards,\nChennai Metro Rail Customer Care"
    )
    return {
        "draft": draft,
        "confidence": 0.5,
        "citations": cite,
        "notes": "Heuristic acknowledgement (no LLM available). Specific remediation deferred to nodal officer.",
    }


def _format_snippets(items: list[dict]) -> str:
    if not items:
        return "(none)"
    lines = []
    for r in items:
        p = r["payload"]
        body = p.get("resolution") or p.get("body") or ""
        lines.append(
            f"[{r['id']} | {r['source']} | {r['title']}] "
            f"score={r['score']} (bm25={r['bm25']}, sem={r['semantic']})\n"
            f"{body}\n"
        )
    return "\n".join(lines)


def run(ctx: PipelineContext) -> dict:
    if ctx.stopped:
        return {"skipped": True}

    officer = NODAL_OFFICERS.get(ctx.department or "", NODAL_OFFICERS["Customer Care"])
    fallback = _heuristic_draft(ctx, officer)

    primary = (ctx.knowledge or {}).get("primary") or []
    fb = (ctx.knowledge or {}).get("fallback") or []
    top_score = (ctx.knowledge or {}).get("top_score", 0)

    user = (
        f"PRIOR AGENT OUTPUTS (JSON):\n{ctx.prior_outputs_json()}\n\n"
        f"TICKET CONTEXT\n"
        f"Customer name : {ctx.customer_name or '(not provided)'}\n"
        f"Category      : {ctx.category}\n"
        f"Department    : {ctx.department}\n"
        f"Priority      : {ctx.priority}   SLA: {ctx.sla_hours} hours\n"
        f"Urgency       : {ctx.urgency}   Impact: {ctx.impact}\n"
        f"Detected lang : {ctx.detected_language}\n\n"
        f"NODAL OFFICER\n"
        f"Name  : {officer['name']}\n"
        f"Email : {officer['email']}\n"
        f"Domain: {officer['domain']}\n\n"
        f"CUSTOMER MESSAGE (English working text):\n<<<\n"
        f"{ctx.working_text or ctx.original_text}\n>>>\n\n"
        f"RETRIEVAL QUALITY: top Freshdesk score = {top_score}.\n\n"
        f"PRIMARY KNOWLEDGE — Freshdesk historical resolutions:\n"
        f"{_format_snippets(primary)}\n\n"
        f"FALLBACK KNOWLEDGE — CMRL policy excerpts (use only when primary is weak):\n"
        f"{_format_snippets(fb)}\n"
    )

    out = chat_json(SYSTEM, user, schema_hint=SCHEMA, temperature=0.2, fallback=fallback)

    draft = (out.get("draft") or "").strip() or fallback["draft"]
    ctx.draft_resolution = draft
    try:
        ctx.draft_confidence = float(out.get("confidence", 0.5))
    except (TypeError, ValueError):
        ctx.draft_confidence = 0.5
    ctx.draft_citations = out.get("citations") or fallback["citations"]
    return {
        "draft": draft,
        "confidence": ctx.draft_confidence,
        "citations": ctx.draft_citations,
        "officer": officer,
        "notes": out.get("notes"),
    }
