import type { TicketSummary } from "../types";
import { PriorityBadge, StatusPill } from "./Badges";

interface Props {
  tickets: TicketSummary[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export default function TicketList({ tickets, selectedId, onSelect }: Props) {
  return (
    <div className="bg-white rounded-xl shadow p-3 max-h-[calc(100vh-200px)] overflow-y-auto">
      <h2 className="text-sm font-semibold text-cmrl-dark px-2 py-1">Recent tickets</h2>
      {tickets.length === 0 && (
        <div className="text-xs text-slate-500 px-2 py-3">
          No tickets yet. Submit a complaint to see it here.
        </div>
      )}
      <ul className="space-y-1">
        {tickets.map((t) => {
          const active = t.public_id === selectedId;
          return (
            <li key={t.public_id}>
              <button
                onClick={() => onSelect(t.public_id)}
                className={`w-full text-left px-2 py-2 rounded-md border ${
                  active
                    ? "bg-cmrl/5 border-cmrl/30"
                    : "border-transparent hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs text-slate-600">{t.public_id}</span>
                  <PriorityBadge value={t.priority} />
                  <StatusPill value={t.status} />
                </div>
                <div className="mt-1 text-xs text-slate-600 truncate">
                  {t.category || t.department || "-"}
                </div>
                <div className="text-[11px] text-slate-400">
                  {new Date(t.created_at).toLocaleString()}
                </div>
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
