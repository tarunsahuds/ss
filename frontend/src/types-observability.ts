export interface AgentKPI {
  agent_name: string;
  step: number;
  runs: number;
  ok: number;
  skipped: number;
  errors: number;
  success_rate: number | null;
  avg_ms: number | null;
  p50_ms: number | null;
  p95_ms: number | null;
  max_ms: number | null;
  last_error: string | null;
  last_error_at: string | null;
}

export interface PendingItem {
  public_id: string;
  created_at: string;
  priority: string | null;
  category: string | null;
  department: string | null;
  assigned_officer: string | null;
  review_reason: string | null;
  age_minutes: number;
  sla_hours: number | null;
}

export interface KPIs {
  as_of: string;
  tickets: {
    total: number;
    by_status: Record<string, number>;
    by_priority: Record<string, number>;
    by_department: Record<string, number>;
    pending_human_review: number;
    auto_sent: number;
    auto_send_rate: number | null;
    avg_pipeline_ms: number | null;
    p50_pipeline_ms: number | null;
    p95_pipeline_ms: number | null;
  };
  agents: AgentKPI[];
  pending_review_queue: PendingItem[];
}
