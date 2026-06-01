interface PriorityProps {
  value: string | null | undefined;
}

const PRIORITY_STYLES: Record<string, string> = {
  P1: "bg-red-600 text-white",
  P2: "bg-orange-500 text-white",
  P3: "bg-yellow-400 text-slate-900",
  P4: "bg-emerald-500 text-white",
};

const SEVERITY_STYLES: Record<string, string> = {
  Critical: "bg-red-100 text-red-800 border-red-200",
  High: "bg-orange-100 text-orange-800 border-orange-200",
  Medium: "bg-yellow-100 text-yellow-800 border-yellow-200",
  Low: "bg-emerald-100 text-emerald-800 border-emerald-200",
};

export function PriorityBadge({ value }: PriorityProps) {
  const cls = (value && PRIORITY_STYLES[value]) || "bg-slate-200 text-slate-700";
  return (
    <span className={`px-2 py-0.5 rounded-md text-xs font-bold ${cls}`}>
      {value ?? "-"}
    </span>
  );
}

export function SeverityPill({ value, label }: { value: string | null | undefined; label: string }) {
  const cls = (value && SEVERITY_STYLES[value]) || "bg-slate-100 text-slate-600 border-slate-200";
  return (
    <span className={`px-2 py-0.5 rounded-md text-[11px] border ${cls}`}>
      {label}: <span className="font-semibold">{value ?? "-"}</span>
    </span>
  );
}

export function StatusPill({ value }: { value: string }) {
  const map: Record<string, string> = {
    received: "bg-slate-100 text-slate-700",
    auto_sent: "bg-emerald-100 text-emerald-800",
    awaiting_human_review: "bg-amber-100 text-amber-800",
    closed_invalid: "bg-slate-200 text-slate-700",
  };
  return (
    <span className={`px-2 py-0.5 rounded-md text-xs ${map[value] || "bg-slate-100 text-slate-700"}`}>
      {value}
    </span>
  );
}
