import type { AgentRun } from "../types";

const STEP_NAMES = [
  "Language Detection & Translation",
  "Complaint Classification",
  "Urgency Agent",
  "Impact Agent",
  "Priority Assignment",
  "Knowledge Agent",
  "Resolution Drafting Agent",
  "Human Review Decision Agent",
  "Notification Agent",
];

function statusDot(s: string) {
  switch (s) {
    case "ok":
      return "bg-emerald-500";
    case "skipped":
      return "bg-slate-300";
    case "error":
      return "bg-red-500";
    case "running":
      return "bg-amber-400 animate-pulse";
    default:
      return "bg-slate-200";
  }
}

export default function PipelineView({ runs }: { runs: AgentRun[] }) {
  const byStep = new Map<number, AgentRun>();
  runs.forEach((r) => byStep.set(r.step, r));

  return (
    <div className="bg-white rounded-xl shadow p-5">
      <h2 className="text-lg font-semibold text-cmrl-dark mb-4">Agent Pipeline</h2>
      <ol className="space-y-2">
        {STEP_NAMES.map((name, idx) => {
          const step = idx + 1;
          const r = byStep.get(step);
          return (
            <li key={step} className="border rounded-lg">
              <details className="group" open={r?.status === "error"}>
                <summary className="flex items-center gap-3 px-3 py-2 cursor-pointer select-none">
                  <span
                    className={`inline-block w-3 h-3 rounded-full ${statusDot(r?.status ?? "")}`}
                  ></span>
                  <span className="text-xs font-mono text-slate-500 w-6">#{step}</span>
                  <span className="font-medium text-slate-800">{name}</span>
                  <span className="ml-auto text-xs text-slate-500">
                    {r?.duration_ms != null ? `${r.duration_ms} ms` : ""}
                  </span>
                </summary>
                <div className="px-3 pb-3 text-xs space-y-2">
                  {r?.input_summary && (
                    <div>
                      <div className="text-slate-500">Input</div>
                      <div className="bg-slate-50 rounded p-2 font-mono whitespace-pre-wrap">
                        {r.input_summary}
                      </div>
                    </div>
                  )}
                  {r?.output && (
                    <div>
                      <div className="text-slate-500">Output</div>
                      <pre className="bg-slate-50 rounded p-2 overflow-x-auto">
                        {JSON.stringify(r.output, null, 2)}
                      </pre>
                    </div>
                  )}
                  {r?.error && (
                    <div className="text-red-700 bg-red-50 rounded p-2">{r.error}</div>
                  )}
                  {!r && <div className="text-slate-400 italic">No data yet</div>}
                </div>
              </details>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
