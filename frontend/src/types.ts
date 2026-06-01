export interface AgentRun {
  step: number;
  agent_name: string;
  status: string; // running | ok | skipped | error
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  input_summary: string | null;
  output: Record<string, any> | null;
  error: string | null;
}

export interface KBHit {
  id: string;
  source: "freshdesk" | "policy";
  title: string;
  score: number;
  bm25: number;
  semantic: number;
}

export interface TicketSummary {
  public_id: string;
  created_at: string;
  status: string;
  priority: string | null;
  urgency: string | null;
  impact: string | null;
  category: string | null;
  department: string | null;
  assigned_officer: string | null;
  requires_human_review: boolean | null;
}

export interface TicketDetail extends TicketSummary {
  customer_name: string;
  customer_email: string;
  channel: string;
  original_text: string;
  detected_language: string | null;
  translated_text: string | null;
  is_valid_complaint: boolean | null;
  invalid_reason: string | null;
  sla_hours: number | null;
  knowledge_sources: {
    primary?: KBHit[];
    fallback?: KBHit[];
    used_fallback?: boolean;
    top_score?: number;
  } | null;
  draft_resolution: string | null;
  draft_confidence: number | null;
  review_reason: string | null;
  assigned_officer_email: string | null;
  runs: AgentRun[];
}
