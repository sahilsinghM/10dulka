export interface ProposedAction {
  id: string;
  action: string;
  summary: string;
  rationale: string;
  projected_impact: string;
  cost_usd: number;
  reversibility: string;
  success_metric: string | null;
  measure_after_days: number;
  blocked: boolean;
  block_reasons: string[];
  payload: Record<string, unknown>;
}

export interface Outcome {
  id: string;
  metric: string;
  window_days: number;
  baseline: number;
  observed: number;
  lift_pct: number;
  verdict: "win" | "loss" | "neutral";
}

export interface BriefSummary {
  brief_id: string;
  tenant_id: string;
  goal: string;
  status: string;
  created_at: string;
  updated_at: string;
  action_count: number;
  outcome_count: number;
}

export interface BriefDetail extends BriefSummary {
  draft: string | null;
  proposed_actions: ProposedAction[];
  outcomes: Outcome[];
}

export interface Health {
  api: string;
  llm_enabled: boolean;
  memory_backend: string;
  checkpointer: string;
  connectors: { name: string; transport: string; scopes: string[]; status: string }[];
  agents: { role: string; kind: string }[];
  counts: {
    in_flight: number;
    pending_approvals: number;
    shipped: number;
    measured: number;
    pending_measurement: number;
  };
  roi: {
    measured: number;
    pending: number;
    verdicts: { win: number; loss: number; neutral: number };
    avg_lift_pct: number;
  } | null;
  autonomy: {
    auto_approve_under_usd: number;
    monthly_budget_usd: number;
    committed_spend: number;
    remaining_budget: number | null;
    brand_voice_set: boolean;
  } | null;
}

export interface TenantConfig {
  tenant_id: string;
  brand_voice: string;
  monthly_budget_usd: number;
  auto_approve_under_usd: number;
  banned_claims: string[];
}

export interface AuditEvent {
  ts: string;
  tenant_id: string;
  brief_id: string;
  event: string;
  detail: Record<string, unknown>;
}
