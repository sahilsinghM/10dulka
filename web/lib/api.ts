import type { AuditEvent, BriefDetail, BriefSummary, Health, TenantConfig } from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "content-type": "application/json" },
    cache: "no-store",
    ...init,
  });
  if (!res.ok) {
    throw new Error(`${res.status}: ${await res.text()}`);
  }
  return res.json() as Promise<T>;
}

const q = (s: string) => encodeURIComponent(s);

export const api = {
  base: BASE,
  tenants: () => req<{ tenants: string[] }>("/tenants"),
  systemHealth: (tenant: string) => req<Health>(`/system/health?tenant_id=${q(tenant)}`),
  briefs: (tenant: string, status?: string) =>
    req<{ briefs: BriefSummary[] }>(
      `/briefs?tenant_id=${q(tenant)}${status ? `&status=${q(status)}` : ""}`,
    ),
  brief: (id: string) => req<BriefDetail>(`/briefs/${q(id)}`),
  approvals: (tenant: string) =>
    req<{ approvals: BriefDetail[] }>(`/approvals?tenant_id=${q(tenant)}`),
  startBrief: (tenant_id: string, goal: string) =>
    req<{ brief_id: string }>("/briefs", {
      method: "POST",
      body: JSON.stringify({ tenant_id, goal }),
    }),
  decide: (
    id: string,
    action_id: string,
    decision: string,
    edited_payload?: Record<string, unknown>,
  ) =>
    req(`/briefs/${q(id)}/decision`, {
      method: "POST",
      body: JSON.stringify({ action_id, decision, edited_payload }),
    }),
  measure: (id: string, baseline?: number, observed?: number) =>
    req(`/briefs/${q(id)}/measure`, {
      method: "POST",
      body: JSON.stringify({ baseline, observed }),
    }),
  tenantConfig: (tenant: string) => req<TenantConfig>(`/tenants/${q(tenant)}/config`),
  setTenantConfig: (tenant: string, cfg: Partial<Omit<TenantConfig, "tenant_id">>) =>
    req<TenantConfig>(`/tenants/${q(tenant)}/config`, {
      method: "PUT",
      body: JSON.stringify(cfg),
    }),
  audit: (tenant: string) => req<{ events: AuditEvent[] }>(`/audit?tenant_id=${q(tenant)}`),
};
