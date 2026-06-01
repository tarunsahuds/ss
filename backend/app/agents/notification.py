"""Agent 9: Notification Agent / Assign to Nodal Officer.

Assigns the ticket to the correct nodal officer, prepares notifications for the
officer and the customer, and updates the ticket status to close the loop.
Notifications are returned in the response (and persisted on the ticket) instead of
actually being sent so the system is safe to run anywhere.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from ..knowledge_data import NODAL_OFFICERS
from .base import PipelineContext


def _invalid_close_out(ctx: PipelineContext) -> list[dict]:
    """Produce a polite, helpful close-out note matched to the invalid reason.

    - General Enquiry  -> direct to FAQ / 24x7 helpline, invite a re-submit
                          with details if it was actually a complaint.
    - Spam             -> silently close. No outbound notification (we do
                          not want to engage with promo / bot traffic).
    - Unrelated Topic  -> route the passenger to the correct authority
                          (MTC / Indian Railways / etc.) instead of leaving
                          them hanging.
    """
    name = ctx.customer_name or "passenger"
    reason = ctx.invalid_reason or "General Enquiry"
    to = ctx.customer_email or "customer"

    if reason == "Spam":
        return []  # quietly close; no email to spam senders

    if reason == "Unrelated Topic":
        body = (
            f"Dear {name},\n\n"
            f"Thank you for writing to Chennai Metro Rail. We have reviewed your "
            f"message and it appears to be about a service that is not operated "
            f"by CMRL (for example, MTC city buses, share autos, or Southern "
            f"Railway / suburban trains).\n\n"
            f"For the right help, please reach out to the responsible operator:\n"
            f"- MTC buses           : helpdesk@mtcbus.tn.gov.in / 044-2538-3333\n"
            f"- Southern Railway    : 139 (rail enquiry)\n"
            f"- Traffic / road      : Chennai City Traffic Police 103\n\n"
            f"If your concern is actually about a Chennai Metro service, please "
            f"reply with the station, time and what happened, and we will open a "
            f"new complaint ticket.\n\n"
            f"Regards,\nChennai Metro Rail Customer Care"
        )
        subject = "Your message to Chennai Metro Rail — referred to the right authority"
    else:
        # General Enquiry (default for any unspecified invalid reason).
        body = (
            f"Dear {name},\n\n"
            f"Thank you for writing to Chennai Metro Rail. Your message looks "
            f"like a general enquiry rather than a complaint, so we have not "
            f"opened a service ticket for it.\n\n"
            f"For fares, timings, station information, and how to use NCMC / "
            f"smart cards, please visit https://chennaimetrorail.org or call our "
            f"24x7 helpline 1860-425-1515.\n\n"
            f"If you intended to report a specific issue (a failed transaction, "
            f"a service deficiency, a safety concern, conduct of staff, etc.), "
            f"please reply with the details — the station, the time, and what "
            f"happened — and we will register a complaint ticket immediately.\n\n"
            f"Regards,\nChennai Metro Rail Customer Care"
        )
        subject = "Your enquiry to Chennai Metro Rail"

    return [{"to": to, "channel": "email", "subject": subject, "body": body}]


def run(ctx: PipelineContext) -> dict:
    # The LangGraph conditional edge routes invalid complaints directly here,
    # skipping agents 3-8. We detect that case via is_valid_complaint (the
    # canonical state field), not via the transient ctx.stopped flag, because
    # ctx.stopped is not threaded through LangGraph state.
    if ctx.is_valid_complaint is False:
        # Invalid complaint: produce a polite close-out matched to the reason.
        ctx.notifications = _invalid_close_out(ctx)
        return {
            "assigned_officer": None,
            "status": "closed_invalid",
            "invalid_reason": ctx.invalid_reason,
            "notifications": ctx.notifications,
        }

    officer = NODAL_OFFICERS.get(ctx.department or "", NODAL_OFFICERS["Customer Care"])
    ctx.assigned_officer = officer["name"]
    ctx.assigned_officer_email = officer["email"]

    sla_deadline = datetime.utcnow() + timedelta(hours=ctx.sla_hours or 23)

    customer_notice = {
        "to": ctx.customer_email or "customer",
        "channel": "email",
        "subject": f"[{ctx.priority}] Chennai Metro Rail - your complaint has been received",
        "body": ctx.draft_resolution or "",
        "auto_send": not ctx.requires_human_review,
    }

    officer_notice = {
        "to": officer["email"],
        "channel": "email",
        "subject": (
            f"[{ctx.priority}] New ticket assigned: {ctx.category} "
            f"(SLA by {sla_deadline.isoformat(timespec='minutes')}Z)"
        ),
        "body": (
            f"Hello {officer['name']},\n\n"
            f"A new {ctx.priority} ticket has been assigned to you.\n"
            f"Category: {ctx.category}\n"
            f"Customer: {ctx.customer_name or '(unknown)'} <{ctx.customer_email or 'n/a'}>\n"
            f"Channel: {ctx.channel}\n"
            f"Detected language: {ctx.detected_language}\n"
            f"Human review required: {ctx.requires_human_review} -- {ctx.review_reason}\n\n"
            f"--- Original message ---\n{ctx.original_text}\n\n"
            f"--- Working (English) message ---\n{ctx.working_text}\n\n"
            f"--- Drafted reply (confidence {ctx.draft_confidence}) ---\n{ctx.draft_resolution}\n"
        ),
    }

    ctx.notifications = [customer_notice, officer_notice]

    status = "auto_sent" if not ctx.requires_human_review else "awaiting_human_review"
    return {
        "assigned_officer": officer["name"],
        "assigned_officer_email": officer["email"],
        "officer_domain": officer["domain"],
        "sla_deadline_utc": sla_deadline.isoformat(timespec="minutes"),
        "status": status,
        "notifications": ctx.notifications,
    }
