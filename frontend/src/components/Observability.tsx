import { useEffect, useState } from "react";
import { getKPIs } from "../api";
import type { AgentKPI, KPIs, PendingItem } from "../types-observability";
import { PriorityBadge } from "./Badges";

function fmtMs(v: number | null | undefined): string {
  if (v == null) return "-";
  if (v < 1000) return `${v.toFixed(0)} ms`;
  return `${(v / 1000).toFixed(2)} s`;
}

function fmtPct(v: number | null | undefined): string {
  if (v == null) return "-";
  return `${(v * 100).toFixed(0)}%`;
}

function fmtAge(min: number): string {
  if (min < 60) return `${min}m`;
  const h = Math.floor(min / 60);
  const m = min % 60;
  if (h < 24) return `${h}h ${m}m`;
  const d = Math.floor(h / 24);
  return `${d}d ${h % 24}h`;
}

interface Props {
  onOpenTicket: (publicId: string) => void;
}

export default function Observability({ onOpenTicket }: Props) {
  const [data, setData] = useState<KPIs | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function load() {
    setLoading(true);
    setErr(null);
    try {
      setData(await getKPIs());
    } catch (e: any) {
      setErr(e?.message || "Failed to load KPIs");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    const id = setInterval(load, 10_000);
    return () => clearInterval(id);
  }, []);

  if (err)
    return (
      <div className="bg-red-50 text-red-700 border border-red-200 rounded p-3 text-sm">
        {err}
      </div>
    );
  if (!data)
    return <div className="text-slate-500 text-sm p-3">Loading KPIs...</div>;

  const t = data.tickets;

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <h2 className="text-lg font-semibold text-cmrl-dark">Agent Observability</h2>
        <span className="text-xs text-slate-500">
          as of {new Date(data.as_of + "Z").toLocaleString()}
        </span>
        <button
          className="ml-auto text-xs px-2 py-1 rounded bg-slate-100 hover:bg-slate-200"
          onClick={load}
          disabled={loading}
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <KpiCard
          label="Total tickets"
          value={t.total.toString()}
          sub={`auto-sent ${t.auto_sent}`}
        />
        <KpiCard
          label="Pending human approval"
          value={t.pending_human_review.toString()}
          sub={`auto-send rate ${fmtPct(t.auto_send_rate)}`}
          accent={t.pending_human_review > 0 ? "amber" : "emerald"}
        />
        <KpiCard
          label="Avg pipeline latency"
          value={fmtMs(t.avg_pipeline_ms)}
          sub={`p95 ${fmtMs(t.p95_pipeline_ms)}`}
        />
        <KpiCard
          label="P1 / P2 / P3 / P4"
          value={`${t.by_priority["P1"] || 0} / ${t.by_priority["P2"] || 0} / ${
            t.by_priority["P3"] || 0
          } / ${t.by_priority["P4"] || 0}`}
          sub={`unset ${t.by_priority["unset"] || 0}`}
        />
      </div>

      <AgentLatencyTable agents={data.agents} />

      <PendingReviewList items={data.pending_review_queue} onOpen={onOpenTicket} />

      <StatusBreakdown by_status={t.by_status} by_department={t.by_department} />
    </div>
  );
}

function KpiCard({
  label,
  value,
  sub,
  accent,
}: {
  label: string;
  value: string;
  sub?: string;
  accent?: "amber" | "emerald";
}) {
  const accentCls =
    accent === "amber"
      ? "border-amber-200 bg-amber-50"
      : accent === "emerald"
      ? "border-emerald-200 bg-emerald-50"
      : "border-slate-200 bg-white";
  return (
    <div className={`rounded-xl border shadow-sm p-3 ${accentCls}`}>
      <div className="text-[11px] uppercase tracking-wider text-slate-500">{label}</div>
      <div className="text-2xl font-bold text-cmrl-dark mt-1">{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}
    </div>
  );
}

function AgentLatencyTable({ agents }: { agents: AgentKPI[] }) {
  const maxP95 = Math.max(1, ...agents.map((a) => a.p95_ms || 0));
  return (
    <div className="bg-white rounded-xl shadow p-4">
      <h3 className="font-semibold text-cmrl-dark mb-3">Per-agent KPIs</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="text-xs text-slate-500">
            <tr>
              <th className="text-left py-1">#</th>
              <th className="text-left py-1">Agent</th>
              <th className="text-right py-1">Runs</th>
              <th className="text-right py-1">OK</th>
              <th className="text-right py-1">Skip</th>
              <th className="text-right py-1">Err</th>
              <th className="text-right py-1">Success</th>
              <th className="text-right py-1">Avg</th>
              <th className="text-right py-1">p50</th>
              <th className="text-right py-1">p95</th>
              <th className="text-left py-1 pl-3 w-40">p95 latency</th>
            </tr>
          </thead>
          <tbody>
            {agents.map((a) => {
              const w = ((a.p95_ms || 0) / maxP95) * 100;
              const errCls = a.errors > 0 ? "text-red-600 font-semibold" : "text-slate-700";
              return (
                <tr key={a.agent_name} className="border-t">
                  <td className="py-1 text-xs text-slate-500">{a.step}</td>
                  <td className="py-1">{a.agent_name}</td>
                  <td className="py-1 text-right">{a.runs}</td>
                  <td className="py-1 text-right text-emerald-700">{a.ok}</td>
                  <td className="py-1 text-right text-slate-500">{a.skipped}</td>
                  <td className={`py-1 text-right ${errCls}`}>{a.errors}</td>
                  <td className="py-1 text-right">{fmtPct(a.success_rate)}</td>
                  <td className="py-1 text-right">{fmtMs(a.avg_ms)}</td>
                  <td className="py-1 text-right">{fmtMs(a.p50_ms)}</td>
                  <td className="py-1 text-right">{fmtMs(a.p95_ms)}</td>
                  <td className="py-1 pl-3">
                    <div className="h-2 bg-slate-100 rounded">
                      <div
                        className="h-2 bg-cmrl rounded"
                        style={{ width: `${w}%` }}
                      ></div>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PendingReviewList({
  items,
  onOpen,
}: {
  items: PendingItem[];
  onOpen: (id: string) => void;
}) {
  return (
    <div className="bg-white rounded-xl shadow p-4">
      <div className="flex items-center mb-3">
        <h3 className="font-semibold text-cmrl-dark">Pending human approval</h3>
        <span className="ml-2 text-xs px-2 py-0.5 rounded bg-amber-100 text-amber-800">
          {items.length}
        </span>
      </div>
      {items.length === 0 ? (
        <div className="text-sm text-slate-500">Nothing waiting on a human right now.</div>
      ) : (
        <ul className="divide-y">
          {items.map((p) => (
            <li key={p.public_id} className="py-2 flex items-start gap-3">
              <div className="pt-0.5">
                <PriorityBadge value={p.priority} />
              </div>
              <button
                onClick={() => onOpen(p.public_id)}
                className="text-left flex-1 hover:bg-slate-50 rounded px-2 py-1"
              >
                <div className="text-sm">
                  <span className="font-mono text-xs text-slate-500 mr-2">
                    {p.public_id}
                  </span>
                  <span className="text-slate-800">{p.category || "-"}</span>
                  <span className="text-slate-500"> · {p.department || "-"}</span>
                </div>
                <div className="text-xs text-slate-500 mt-0.5">
                  {p.review_reason}
                </div>
              </button>
              <div className="text-right text-xs text-slate-500 whitespace-nowrap">
                <div>age {fmtAge(p.age_minutes)}</div>
                <div>SLA {p.sla_hours ?? "-"}h</div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function StatusBreakdown({
  by_status,
  by_department,
}: {
  by_status: Record<string, number>;
  by_department: Record<string, number>;
}) {
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
      <BreakdownCard title="Tickets by status" data={by_status} />
      <BreakdownCard title="Tickets by department" data={by_department} />
    </div>
  );
}

function BreakdownCard({ title, data }: { title: string; data: Record<string, number> }) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <div className="bg-white rounded-xl shadow p-4">
      <h3 className="font-semibold text-cmrl-dark mb-2">{title}</h3>
      {entries.length === 0 ? (
        <div className="text-xs text-slate-500">No data yet.</div>
      ) : (
        <ul className="space-y-1">
          {entries.map(([k, v]) => (
            <li key={k} className="text-sm">
              <div className="flex items-center justify-between">
                <span className="text-slate-700 truncate pr-2">{k}</span>
                <span className="text-slate-500 text-xs">{v}</span>
              </div>
              <div className="h-1.5 bg-slate-100 rounded mt-0.5">
                <div
                  className="h-1.5 bg-cmrl-light rounded"
                  style={{ width: `${(v / max) * 100}%` }}
                ></div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
