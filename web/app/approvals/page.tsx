"use client";

import { useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";
import type { BriefDetail } from "@/lib/types";

export default function Approvals() {
  const { tenant } = useTenant();
  const { data, mutate } = useSWR(
    ["approvals", tenant],
    () => api.approvals(tenant),
    { refreshInterval: 5000 },
  );
  const approvals = data?.approvals ?? [];

  return (
    <div>
      <h1>Approval inbox · {tenant}</h1>
      {approvals.length === 0 && <p className="muted">Nothing awaiting approval. 🎉</p>}
      {approvals.map((b) => (
        <ApprovalCard key={b.brief_id} brief={b} onDone={() => mutate()} />
      ))}
    </div>
  );
}

function ApprovalCard({ brief, onDone }: { brief: BriefDetail; onDone: () => void }) {
  const action = brief.proposed_actions[0];
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [body, setBody] = useState(brief.draft ?? "");

  async function decide(decision: string) {
    setBusy(true);
    setErr(null);
    try {
      const edited = editing ? { ...(action?.payload ?? {}), body } : undefined;
      await api.decide(brief.brief_id, action?.id ?? "", decision, edited);
      onDone();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <div className="panel-head">
        <strong>{brief.goal}</strong>
        <span className="muted">{brief.brief_id}</span>
      </div>

      {action && (
        <div>
          <div>
            <b>{action.action}</b> — {action.summary}
          </div>
          <div className="muted">{action.rationale}</div>
          <div className="meta">
            cost ${action.cost_usd} · {action.reversibility} · metric {action.success_metric}
            {action.blocked && (
              <span className="badge danger"> blocked: {action.block_reasons.join("; ")}</span>
            )}
          </div>
        </div>
      )}

      {editing ? (
        <textarea
          rows={10}
          value={body}
          onChange={(e) => setBody(e.target.value)}
          style={{ width: "100%", marginTop: 10 }}
        />
      ) : (
        <details style={{ marginTop: 10 }}>
          <summary>Draft</summary>
          <pre>{brief.draft}</pre>
        </details>
      )}

      {err && <p className="error">{err}</p>}

      <div className="btns">
        <button className="primary" disabled={busy} onClick={() => decide("approve")}>
          {editing ? "Approve with edits" : "Approve"}
        </button>
        <button disabled={busy} onClick={() => decide("reject")}>
          Reject
        </button>
        <button disabled={busy} onClick={() => setEditing((v) => !v)}>
          {editing ? "Cancel edit" : "Edit draft"}
        </button>
      </div>
    </div>
  );
}
