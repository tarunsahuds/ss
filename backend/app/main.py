from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, init_db
from .graph import GRAPH
from .knowledge_data import FRESHDESK_HISTORY, NODAL_OFFICERS, POLICY_DOCS
from .models import Ticket
from .observability import collect_agent_runs, collect_kpis
from .pipeline import create_ticket, run_pipeline
from .schemas import ComplaintIn, TicketDetail, TicketSummary


settings = get_settings()
app = FastAPI(title="Chennai Metro Complaint Triage", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "llm_configured": settings.llm_configured,
        "model": settings.active_model_label,
        "orchestrator": "langgraph",
    }


@app.get("/api/graph")
def graph_topology() -> dict:
    """Expose the compiled LangGraph topology (nodes + edges + mermaid)."""
    g = GRAPH.get_graph()
    try:
        mermaid = g.draw_mermaid()
    except Exception:
        mermaid = None
    return {
        "nodes": [n.id if hasattr(n, "id") else str(n) for n in g.nodes.values()],
        "edges": [
            {
                "source": e.source,
                "target": e.target,
                "conditional": bool(getattr(e, "conditional", False)),
            }
            for e in g.edges
        ],
        "mermaid": mermaid,
    }


@app.post("/api/tickets", response_model=TicketDetail)
def submit_complaint(payload: ComplaintIn, db: Session = Depends(get_db)) -> TicketDetail:
    ticket = create_ticket(
        db,
        text=payload.text,
        customer_name=payload.customer_name,
        customer_email=payload.customer_email,
        channel=payload.channel,
    )
    ticket = run_pipeline(db, ticket)
    return TicketDetail.model_validate(ticket)


@app.get("/api/tickets", response_model=list[TicketSummary])
def list_tickets(limit: int = 50, db: Session = Depends(get_db)) -> list[TicketSummary]:
    limit = max(1, min(limit, 200))
    rows = db.query(Ticket).order_by(desc(Ticket.created_at)).limit(limit).all()
    return [TicketSummary.model_validate(r) for r in rows]


@app.get("/api/tickets/{public_id}", response_model=TicketDetail)
def get_ticket(public_id: str, db: Session = Depends(get_db)) -> TicketDetail:
    ticket = db.query(Ticket).filter(Ticket.public_id == public_id).one_or_none()
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return TicketDetail.model_validate(ticket)


@app.get("/api/observability/kpis")
def observability_kpis(db: Session = Depends(get_db)) -> dict:
    return collect_kpis(db)


@app.get("/api/observability/runs")
def observability_runs(
    agent_name: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
) -> list[dict]:
    limit = max(1, min(limit, 500))
    return collect_agent_runs(db, agent_name=agent_name, limit=limit)


@app.get("/api/knowledge-base")
def knowledge_base() -> dict:
    return {
        "freshdesk_count": len(FRESHDESK_HISTORY),
        "policy_count": len(POLICY_DOCS),
        "freshdesk": [
            {"id": t["id"], "title": t["title"], "category": t["category"]}
            for t in FRESHDESK_HISTORY
        ],
        "policies": [
            {"id": p["id"], "title": p["title"], "category": p["category"]} for p in POLICY_DOCS
        ],
        "nodal_officers": NODAL_OFFICERS,
    }
