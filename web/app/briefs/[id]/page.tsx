"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { api } from "@/lib/api";
import type { BriefDetail } from "@/lib/types";

export default function BriefDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const { data: b, mutate } = useSWR<BriefDetail>(
    ["brief", id],
    () => api.brief(id),
    { refreshInterval: 5000 },
  );

  const [baseline, setBaseline] = useState(100);
  const [observed, setObserved] = useState(150);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (!b) return <p>Loading…</p>;

  async function runMeasure() {
    setBusy(true);
    setErr(null);
    try {
      await api.measure(id, Number(baseline), Number(observed));
      mutate();
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1>{b.goal}</h1>
      <p>
        <span className={`badge ${b.status}`}>{b.status}</span>{" "}
        <span className="muted">{b.brief_id}</span>
      </p>

      <h2>Draft</h2>
      <pre>{b.draft}</pre>

      <h2>Proposed actions</h2>
      {b.proposed_actions.map((a) => (
        <div className="panel" key={a.id}>
          <b>{a.action}</b> — {a.summary}
          <div className="meta">
            metric: {a.success_metric} · window {a.measure_after_days}d · {a.reversibility}
          </div>
        </div>
      ))}

      <h2>Outcomes</h2>
      {b.outcomes.length === 0 ? (
        <p className="muted">Not measured yet.</p>
      ) : (
        b.outcomes.map((o) => (
          <div className="panel" key={o.id}>
            <span className={`badge ${o.verdict}`}>{o.verdict}</span> {o.metric}: {o.baseline} →{" "}
            {o.observed} ({o.lift_pct > 0 ? "+" : ""}
            {o.lift_pct}%) over {o.window_days}d
          </div>
        ))
      )}

      {b.status === "shipped" && (
        <div className="panel">
          <h3>Measure outcome (offline demo)</h3>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 12 }}>
            <label>
              Baseline
              <input type="number" value={baseline} onChange={(e) => setBaseline(+e.target.value)} />
            </label>
            <label>
              Observed
              <input type="number" value={observed} onChange={(e) => setObserved(+e.target.value)} />
            </label>
            <button className="primary" disabled={busy} onClick={runMeasure}>
              Measure
            </button>
          </div>
          {err && <p className="error">{err}</p>}
        </div>
      )}
    </div>
  );
}
