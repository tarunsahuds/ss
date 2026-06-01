import { useState } from "react";
import { submitComplaint } from "../api";
import type { TicketDetail } from "../types";

const SAMPLES: { label: string; text: string }[] = [
  {
    label: "TVM ate Rs.50",
    text: "I inserted a 50 rupee note at the token vending machine at Alandur station around 9am. The machine took the note but did not dispense the token and no refund came out.",
  },
  {
    label: "Escalator stopped (safety)",
    text: "The down escalator at Chennai Central metro stopped abruptly around 6pm and my mother who is 68 lost her balance. She has bruised her knee. This is dangerous.",
  },
  {
    label: "Smart card top-up missing",
    text: "I topped up my Chennai Metro travel card via UPI last evening for Rs.500. Money was debited from my account but the card balance is still the same.",
  },
  {
    label: "Tamil + English mix",
    text: "Naan train la AC velai seyyala in coach 3 from Wimco Nagar to Airport. Full journey romba humid ah irundhuchu.",
  },
  {
    label: "Spam example",
    text: "BUY CHEAP TICKETS NOW!!! http://promo.example free free free",
  },
];

interface Props {
  onSubmitted: (ticket: TicketDetail) => void;
}

export default function ComplaintForm({ onSubmitted }: Props) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [channel, setChannel] = useState("web");
  const [text, setText] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setSubmitting(true);
    try {
      const t = await submitComplaint({ customer_name: name, customer_email: email, channel, text });
      onSubmitted(t);
      setText("");
    } catch (e: any) {
      setErr(e?.message || "Failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="bg-white rounded-xl shadow p-5 space-y-3">
      <h2 className="text-lg font-semibold text-cmrl-dark">Submit a Complaint</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <input
          className="border rounded-md px-3 py-2 text-sm"
          placeholder="Your name (optional)"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <input
          className="border rounded-md px-3 py-2 text-sm"
          placeholder="Email (optional)"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </div>
      <select
        className="border rounded-md px-3 py-2 text-sm"
        value={channel}
        onChange={(e) => setChannel(e.target.value)}
      >
        <option value="web">Web</option>
        <option value="app">App</option>
        <option value="email">Email</option>
        <option value="twitter">Twitter / X</option>
        <option value="call_centre">Call Centre</option>
      </select>
      <textarea
        className="border rounded-md px-3 py-2 text-sm w-full h-32"
        placeholder="Describe your complaint..."
        value={text}
        onChange={(e) => setText(e.target.value)}
        required
        minLength={2}
      />
      <div className="flex flex-wrap gap-2 text-xs">
        <span className="text-slate-500 self-center">Try a sample:</span>
        {SAMPLES.map((s) => (
          <button
            key={s.label}
            type="button"
            onClick={() => setText(s.text)}
            className="px-2 py-1 rounded bg-slate-100 hover:bg-slate-200 text-slate-700"
          >
            {s.label}
          </button>
        ))}
      </div>
      {err && <div className="text-sm text-red-600">{err}</div>}
      <button
        type="submit"
        disabled={submitting || text.length < 2}
        className="bg-cmrl text-white px-4 py-2 rounded-md font-medium hover:bg-cmrl-dark disabled:opacity-50"
      >
        {submitting ? "Running 9-agent pipeline..." : "Submit & Triage"}
      </button>
    </form>
  );
}
