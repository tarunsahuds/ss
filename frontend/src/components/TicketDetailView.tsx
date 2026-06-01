import type { TicketDetail } from "../types";
import { PriorityBadge, SeverityPill, StatusPill } from "./Badges";
import PipelineView from "./PipelineView";

export default function TicketDetailView({ ticket }: { ticket: TicketDetail }) {
  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl shadow p-5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="text-xl font-bold text-cmrl-dark">{ticket.public_id}</div>
          <PriorityBadge value={ticket.priority} />
          <StatusPill value={ticket.status} />
          {ticket.sla_hours != null && (
            <span className="text-xs text-slate-500">SLA {ticket.sla_hours}h</span>
          )}
          <span className="ml-auto text-xs text-slate-500">
            {new Date(ticket.created_at).toLocaleString()}
          </span>
        </div>

        <div className="mt-3 flex flex-wrap gap-2">
          <SeverityPill value={ticket.urgency} label="Urgency" />
          <SeverityPill value={ticket.impact} label="Impact" />
          {ticket.category && (
            <span className="px-2 py-0.5 rounded-md text-[11px] border bg-slate-100 text-slate-700">
              {ticket.category}
            </span>
          )}
          {ticket.department && (
            <span className="px-2 py-0.5 rounded-md text-[11px] border bg-cmrl-light/10 text-cmrl-dark border-cmrl-light/30">
              {ticket.department}
            </span>
          )}
          {ticket.detected_language && (
            <span className="px-2 py-0.5 rounded-md text-[11px] border bg-slate-100 text-slate-700">
              lang: {ticket.detected_language}
            </span>
          )}
        </div>

        <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3">
          <div>
            <div className="text-xs text-slate-500">
              Original message
              {ticket.detected_language && (
                <span className="ml-1 text-slate-400">
                  ({ticket.detected_language})
                </span>
              )}
            </div>
            <div className="bg-slate-50 rounded p-3 text-sm whitespace-pre-wrap">
              {ticket.original_text}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">
              Working (English)
              {ticket.detected_language === "en" && (
                <span className="ml-1 text-slate-400">(source already English)</span>
              )}
            </div>
            <div className="bg-slate-50 rounded p-3 text-sm whitespace-pre-wrap">
              {ticket.translated_text ?? ticket.original_text}
            </div>
          </div>
        </div>

        {ticket.is_valid_complaint === false && (
          <div className="mt-3 text-sm bg-amber-50 border border-amber-200 rounded p-3">
            Flagged as <b>{ticket.invalid_reason}</b>. Downstream agents skipped.
          </div>
        )}
      </div>

      <PipelineView runs={ticket.runs} />

      {ticket.knowledge_sources && (
        <div className="bg-white rounded-xl shadow p-5">
          <h3 className="font-semibold text-cmrl-dark mb-2">Knowledge sources</h3>
          {ticket.knowledge_sources.used_fallback && (
            <div className="text-xs text-amber-700 mb-2">
              No strong Freshdesk match (top {ticket.knowledge_sources.top_score?.toFixed(2)}).
              Policy fallback used.
            </div>
          )}
          <KBList title="Freshdesk history (primary)" items={ticket.knowledge_sources.primary || []} />
          <KBList title="Policy fallback" items={ticket.knowledge_sources.fallback || []} />
        </div>
      )}

      {ticket.draft_resolution && (
        <div className="bg-white rounded-xl shadow p-5">
          <div className="flex items-center gap-3 mb-2">
            <h3 className="font-semibold text-cmrl-dark">Drafted resolution</h3>
            <span className="text-xs text-slate-500">
              confidence {(ticket.draft_confidence ?? 0).toFixed(2)}
            </span>
            <span
              className={`ml-auto text-xs px-2 py-0.5 rounded ${
                ticket.requires_human_review
                  ? "bg-amber-100 text-amber-800"
                  : "bg-emerald-100 text-emerald-800"
              }`}
            >
              {ticket.requires_human_review ? "Escalated for review" : "Cleared for auto-send"}
            </span>
          </div>
          {ticket.review_reason && (
            <div className="text-xs text-slate-500 mb-2">{ticket.review_reason}</div>
          )}
          <pre className="bg-slate-50 rounded p-3 text-sm whitespace-pre-wrap font-sans">
            {ticket.draft_resolution}
          </pre>
        </div>
      )}

      {ticket.assigned_officer && (
        <div className="bg-white rounded-xl shadow p-5">
          <h3 className="font-semibold text-cmrl-dark mb-1">Assigned nodal officer</h3>
          <div className="text-sm">
            <b>{ticket.assigned_officer}</b>{" "}
            <span className="text-slate-500">&lt;{ticket.assigned_officer_email}&gt;</span>
          </div>
          <div className="text-xs text-slate-500">Department: {ticket.department}</div>
        </div>
      )}
    </div>
  );
}

function KBList({ title, items }: { title: string; items: any[] }) {
  if (!items.length) return null;
  return (
    <div className="mb-3">
      <div className="text-xs text-slate-500 mb-1">{title}</div>
      <ul className="space-y-1">
        {items.map((r) => (
          <li key={r.id} className="text-sm flex items-center gap-2">
            <span className="font-mono text-xs text-slate-500 w-20">{r.id}</span>
            <span className="text-slate-800">{r.title}</span>
            <span className="ml-auto text-xs text-slate-500">
              score {r.score} (bm25 {r.bm25}, sem {r.semantic})
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
