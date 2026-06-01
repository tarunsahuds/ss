# Chennai Metro - 9-Agent Complaint Triage

A working FastAPI + React reference implementation of the 9-agent complaint
triage pipeline for Chennai Metro Rail (CMRL).

```
┌─────────────────────────────────────────────────────────────────────┐
│  1. Language Detection & Translation                                │
│  2. Complaint Classification (valid? + category + department)       │
│  3. Urgency Agent             (Critical / High / Medium / Low)      │
│  4. Impact Agent              (Critical / High / Medium / Low)      │
│  5. Priority Assignment       (deterministic Impact × Urgency)       │
│  6. Knowledge Agent           (hybrid search: BM25 + embeddings)     │
│  7. Resolution Drafting Agent (grounded + cited)                    │
│  8. Human Review Decision Agent                                     │
│  9. Notification / Assign to Nodal Officer                          │
└─────────────────────────────────────────────────────────────────────┘
```

The pipeline runs end to end on a single FastAPI request. State, agent runs and
notifications are persisted to SQLite. The React frontend lets you submit a
complaint, watch each agent step, see the retrieved knowledge sources, the
drafted reply, the auto-send vs review decision and the assigned nodal officer.

## Repository layout

```
backend/
  app/
    agents/           # one file per agent
    config.py         # env-driven settings
    db.py             # SQLAlchemy engine + session
    models.py         # Ticket + AgentRun tables
    schemas.py        # Pydantic API models
    knowledge_data.py # seeded Freshdesk history + policy docs + nodal officers
    knowledge_index.py# hybrid (BM25 + embedding) index
    llm.py            # OpenAI helper with deterministic fallback
    pipeline.py       # orchestrator
    main.py           # FastAPI app + routes
  requirements.txt
  .env.example
frontend/
  src/
    components/
    api.ts
    App.tsx
    types.ts
  package.json
  tailwind.config.js
  vite.config.ts
README.md
```

## Backend — run it

Requirements: Python 3.10+.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# then edit .env and set OPENAI_API_KEY=sk-...
# (the system still runs without a key — agents fall back to deterministic stubs)

uvicorn app.main:app --reload --port 8000
```

Verify:

- `GET http://localhost:8000/api/health` → `{ "ok": true, "llm_configured": true, ... }`
- `POST http://localhost:8000/api/tickets` with `{ "text": "..." }` runs the full pipeline.
- `GET http://localhost:8000/api/tickets` lists recent tickets.
- `GET http://localhost:8000/api/tickets/{public_id}` returns the full detail incl. per-agent runs.
- `GET http://localhost:8000/api/knowledge-base` lists the seeded sources and nodal officers.

### Sample request

```bash
curl -X POST http://localhost:8000/api/tickets \
  -H "Content-Type: application/json" \
  -d '{
        "customer_name": "Priya R",
        "customer_email": "priya@example.com",
        "channel": "web",
        "text": "I inserted Rs.50 at the Alandur TVM around 9am, the machine took the note but did not dispense the token."
      }'
```

## Frontend — run it

Requirements: Node 18+.

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The Vite dev server proxies `/api/*` to FastAPI on
port 8000, so both must be running.

## Environment variables (backend/.env)

| Key                  | Default                            | Meaning                                                 |
|----------------------|------------------------------------|---------------------------------------------------------|
| `OPENAI_API_KEY`     | _empty_                            | If empty, agents use deterministic heuristics & stubs.  |
| `OPENAI_MODEL`       | `gpt-4o-mini`                      | Chat model used for agent decisions and drafting.       |
| `OPENAI_EMBED_MODEL` | `text-embedding-3-small`           | Embedding model for the Knowledge Agent's semantic side.|
| `DATABASE_URL`       | `sqlite:///./chennai_metro.db`     | Any SQLAlchemy URL.                                     |
| `ALLOWED_ORIGINS`    | `http://localhost:5173,...`        | Comma-separated CORS allowlist.                         |

## Priority matrix (Agent 5)

Deterministic — implemented in `backend/app/agents/priority.py`.

|                | Urg=Crit | Urg=High | Urg=Med | Urg=Low |
|----------------|----------|----------|---------|---------|
| Impact=Crit    | **P1**   | **P1**   | P2      | P2      |
| Impact=High    | **P1**   | P2       | P2      | P3      |
| Impact=Med     | P2       | P2       | P3      | P3      |
| Impact=Low     | P2       | P3       | P3      | **P4**  |

SLA clock (CMRL Customer Care policy):

| Priority | SLA   | Meaning                                |
|----------|-------|----------------------------------------|
| P1       | 1 h   | Urgent AND severe — same-hour action   |
| P2       | 4 h   | Same business day, fast turnaround     |
| P3       | 12 h  | Same business day                      |
| P4       | 23 h  | Resolve inside one calendar day        |


## Knowledge Agent (Agent 6)

- **Primary**: Freshdesk-style historical resolutions (12 seeded examples).
- **Fallback**: CMRL policy snippets (10 seeded), used when the top Freshdesk
  score < 0.45.
- Hybrid scoring: `0.55 * BM25 + 0.45 * cosine(embeddings)`.

To extend the knowledge base, edit `backend/app/knowledge_data.py` —
`FRESHDESK_HISTORY`, `POLICY_DOCS` and `NODAL_OFFICERS`. The index rebuilds on
the first request after a restart.

## Human review (Agent 8) — when does the draft escalate?

Any one of these forces escalation:

- Priority is P1.
- Category is safety- or conduct-related.
- Policy-sensitive language present (refund, medical, legal, FIR, media, RTI...).
- Knowledge Agent used policy fallback AND top score < 0.35.
- Drafter confidence < 0.60.

Otherwise the draft is cleared for auto-send.

## Deploying on Render.com

This repo ships with a Render Blueprint (`render.yaml`) that provisions:

- a Python Web Service for the FastAPI backend (`cmrl-backend`),
- a free Postgres database (`cmrl-db`), wired to the backend via `DATABASE_URL`,
- a Static Site for the React frontend (`cmrl-frontend`), wired to the backend
  via `VITE_API_BASE_URL`.

### One-time setup

1. Push this repo to GitHub.
   ```powershell
   git init
   git add .
   git commit -m "Initial commit"
   gh repo create chennai-metro-triage --public --source=. --push
   ```
2. In the Render dashboard, click **New +** -> **Blueprint** and select the
   repo. Render reads `render.yaml` and creates all three resources.
3. After the first deploy, open **cmrl-backend** -> **Environment** and set
   the four secrets that are marked `sync: false`:
   - `AZURE_OPENAI_API_KEY`
   - `AZURE_OPENAI_ENDPOINT`        (e.g. `https://your-resource.openai.azure.com/`)
   - `AZURE_OPENAI_DEPLOYMENT`      (the actual deployment name on your Azure resource)
   - `AZURE_OPENAI_EMBED_DEPLOYMENT` is pre-set to `text-embedding-3-small` — change it if your embedding deployment is named differently. If the deployment doesn't exist, the Knowledge Agent falls back to a hashing vector.
4. Trigger **Manual Deploy** on **cmrl-backend** so it reloads with the secrets.
5. Hit the frontend URL Render shows on the **cmrl-frontend** card.

### What's automatic vs manual

| Concern              | Handled by         |
|----------------------|--------------------|
| Backend `<-` Postgres | `fromDatabase` in `render.yaml`. |
| Frontend `<-` backend hostname | `fromService` populates `VITE_API_BASE_URL` at build time. Frontend `api.ts` adds the `https://` scheme. |
| Backend CORS allowlist | `fromService` populates `ALLOWED_ORIGINS` with the frontend hostname. `config.py` adds the scheme automatically. |
| HTTPS                | Render terminates TLS for both services for free. |
| Cold starts          | Free-tier services sleep after 15 min idle and take ~30s to wake. |

### Free-tier caveats

- Render's free Postgres expires after 90 days. Switch to the **Starter** plan
  ($7/month) or point `DATABASE_URL` at your own managed Postgres before then.
- Free web services sleep after 15 min idle; the first request after wake is slow.
- No persistent disks on the free tier — but with Postgres handling persistence,
  the ephemeral filesystem is fine.

### Local dev still works

- Local dev uses Vite's `/api` proxy (`VITE_API_BASE_URL` unset) and SQLite
  (`DATABASE_URL` unset). Nothing in `render.yaml` affects the local workflow.

## Notes on safety

- Notifications are not actually delivered — they are stored on the ticket so
  the system is safe to run anywhere. Replace `backend/app/agents/notification.py`
  with your real email / Freshdesk integration when wiring to production.
- The Knowledge Agent ships with synthetic CMRL-flavoured examples for
  demonstration. Replace with your real Freshdesk export and policy corpus.
