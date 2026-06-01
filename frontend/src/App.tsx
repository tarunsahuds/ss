import { useEffect, useState } from "react";
import ComplaintForm from "./components/ComplaintForm";
import Observability from "./components/Observability";
import TicketDetailView from "./components/TicketDetailView";
import TicketList from "./components/TicketList";
import { getTicket, health, listTickets } from "./api";
import type { TicketDetail, TicketSummary } from "./types";

type Tab = "triage" | "observability";

export default function App() {
  const [tab, setTab] = useState<Tab>("triage");
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selected, setSelected] = useState<TicketDetail | null>(null);
  const [hb, setHb] = useState<{ ok: boolean; llm_configured: boolean; model: string } | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function refreshList() {
    try {
      setTickets(await listTickets());
    } catch (e: any) {
      setErr(e?.message || "Failed to load tickets");
    }
  }

  useEffect(() => {
    health().then(setHb).catch(() => setHb({ ok: false, llm_configured: false, model: "" }));
    refreshList();
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setSelected(null);
      return;
    }
    getTicket(selectedId)
      .then(setSelected)
      .catch((e) => setErr(e?.message || "Failed to load ticket"));
  }, [selectedId]);

  function handleSubmitted(t: TicketDetail) {
    setSelected(t);
    setSelectedId(t.public_id);
    refreshList();
  }

  function openTicketFromObservability(publicId: string) {
    setSelectedId(publicId);
    setTab("triage");
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-cmrl text-white shadow">
        <div className="max-w-7xl mx-auto px-5 py-4 flex items-center gap-4">
          <div className="text-2xl font-bold">CMRL</div>
          <div>
            <div className="text-sm opacity-90">Chennai Metro Rail</div>
            <div className="text-xs opacity-75">9-Agent Complaint Triage Pipeline</div>
          </div>
          <nav className="ml-6 flex gap-1 bg-white/10 rounded-md p-1 text-sm">
            <TabBtn active={tab === "triage"} onClick={() => setTab("triage")}>
              Triage
            </TabBtn>
            <TabBtn active={tab === "observability"} onClick={() => setTab("observability")}>
              Observability
            </TabBtn>
          </nav>
          <div className="ml-auto text-xs flex items-center gap-3">
            {hb && (
              <span
                className={`px-2 py-1 rounded ${
                  hb.llm_configured ? "bg-emerald-500" : "bg-amber-400 text-slate-900"
                }`}
                title={hb.model}
              >
                {hb.llm_configured ? `LLM: ${hb.model}` : "LLM not configured (fallback mode)"}
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-5 py-5">
        {err && (
          <div className="bg-red-50 text-red-700 border border-red-200 rounded p-3 text-sm mb-4">
            {err}
          </div>
        )}

        {tab === "triage" ? (
          <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-5">
            <aside>
              <TicketList tickets={tickets} selectedId={selectedId} onSelect={setSelectedId} />
            </aside>
            <section className="space-y-5">
              <ComplaintForm onSubmitted={handleSubmitted} />
              {selected ? (
                <TicketDetailView ticket={selected} />
              ) : (
                <div className="bg-white rounded-xl shadow p-8 text-center text-slate-500">
                  Submit a complaint above, or pick a ticket from the list to see the agent pipeline.
                </div>
              )}
            </section>
          </div>
        ) : (
          <Observability onOpenTicket={openTicketFromObservability} />
        )}
      </main>
    </div>
  );
}

function TabBtn({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`px-3 py-1 rounded ${
        active ? "bg-white text-cmrl-dark font-semibold" : "text-white/90 hover:bg-white/10"
      }`}
    >
      {children}
    </button>
  );
}
