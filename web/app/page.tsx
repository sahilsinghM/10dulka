"use client";

import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";
import type { Health } from "@/lib/types";

export default function Dashboard() {
  const { tenant } = useTenant();
  const { data: h, error } = useSWR<Health>(
    ["health", tenant],
    () => api.systemHealth(tenant),
    { refreshInterval: 5000 },
  );

  if (error)
    return (
      <p className="error">
        API unreachable at {api.base}. Is the backend running? ({String(error.message)})
      </p>
    );
  if (!h) return <p>Loading…</p>;

  const c = h.counts;
  return (
    <div>
      <h1>System health · {tenant}</h1>

      <section className="cards">
        <StatusCard label="API" value={h.api} ok={h.api === "ok"} />
        <StatusCard label="LLM" value={h.llm_enabled ? "enabled" : "stub"} ok={h.llm_enabled} />
        <StatusCard label="Memory" value={h.memory_backend} />
        <StatusCard label="Checkpointer" value={h.checkpointer} />
      </section>

      <h2>Pipeline</h2>
      <section className="cards">
        <Kpi label="Pending approvals" value={c.pending_approvals} accent />
        <Kpi label="In flight" value={c.in_flight} />
        <Kpi label="Shipped" value={c.shipped} />
        <Kpi label="Measured" value={c.measured} />
        <Kpi label="Pending measurement" value={c.pending_measurement} />
      </section>

      {h.roi && (
        <>
          <h2>Outcomes (ROI)</h2>
          <section className="cards">
            <Kpi label="Wins" value={h.roi.verdicts.win} />
            <Kpi label="Losses" value={h.roi.verdicts.loss} />
            <Kpi label="Neutral" value={h.roi.verdicts.neutral} />
            <Kpi label="Avg lift %" value={h.roi.avg_lift_pct} />
          </section>
        </>
      )}

      {h.autonomy && (
        <>
          <h2>Autonomy &amp; budget</h2>
          <section className="cards">
            <StatusCard
              label="Mode"
              value={h.autonomy.auto_approve_under_usd > 0 ? "supervised" : "copilot"}
              ok={h.autonomy.auto_approve_under_usd > 0}
            />
            <Kpi label="Auto-approve under $" value={h.autonomy.auto_approve_under_usd} />
            <Kpi label="Budget $" value={h.autonomy.monthly_budget_usd} />
            <Kpi label="Committed $" value={h.autonomy.committed_spend} />
            <Kpi label="Remaining $" value={h.autonomy.remaining_budget ?? 0} />
          </section>
        </>
      )}

      <h2>Agents</h2>
      <ul>
        {h.agents.map((a) => (
          <li key={a.role}>
            {a.role} <span className="muted">({a.kind})</span>
          </li>
        ))}
      </ul>

      <h2>Connectors (MCP)</h2>
      <table>
        <thead>
          <tr>
            <th>Name</th>
            <th>Transport</th>
            <th>Scopes</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {h.connectors.map((x) => (
            <tr key={x.name}>
              <td>{x.name}</td>
              <td>{x.transport}</td>
              <td>{x.scopes.join(", ")}</td>
              <td className="muted">{x.status}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StatusCard({ label, value, ok }: { label: string; value: string; ok?: boolean }) {
  const cls = ok === undefined ? "" : ok ? "good" : "warn";
  return (
    <div className={`card ${cls}`}>
      <div className="card-label">{label}</div>
      <div className="card-value">{value}</div>
    </div>
  );
}

function Kpi({ label, value, accent }: { label: string; value: number; accent?: boolean }) {
  return (
    <div className={`card ${accent ? "accent" : ""}`}>
      <div className="card-label">{label}</div>
      <div className="card-value">{value}</div>
    </div>
  );
}
