import type { TicketDetail, TicketSummary } from "./types";

// In local dev the Vite proxy forwards /api to localhost:8000, so the base
// stays empty. In production (Render Static Site), VITE_API_BASE_URL points
// at the deployed backend. We accept either a bare hostname (cmrl-backend
// .onrender.com) or a full URL; we add the scheme if it's missing.
const raw = (import.meta.env.VITE_API_BASE_URL ?? "").trim().replace(/\/+$/, "");
const base = raw && !/^https?:\/\//i.test(raw) ? `https://${raw}` : raw;

async function jsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${body || res.statusText}`);
  }
  return (await res.json()) as T;
}

export async function health(): Promise<{ ok: boolean; llm_configured: boolean; model: string }> {
  return jsonOrThrow(await fetch(`${base}/api/health`));
}

export async function submitComplaint(payload: {
  customer_name: string;
  customer_email: string;
  channel: string;
  text: string;
}): Promise<TicketDetail> {
  return jsonOrThrow(
    await fetch(`${base}/api/tickets`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
  );
}

export async function listTickets(): Promise<TicketSummary[]> {
  return jsonOrThrow(await fetch(`${base}/api/tickets`));
}

export async function getTicket(id: string): Promise<TicketDetail> {
  return jsonOrThrow(await fetch(`${base}/api/tickets/${id}`));
}

export async function getKnowledgeBase(): Promise<any> {
  return jsonOrThrow(await fetch(`${base}/api/knowledge-base`));
}

export async function getKPIs(): Promise<import("./types-observability").KPIs> {
  return jsonOrThrow(await fetch(`${base}/api/observability/kpis`));
}
