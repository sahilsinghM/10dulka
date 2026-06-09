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

  const [manual, setManual] = useState(false);
  const [baseline, setBaseline] = useState(100);
  const [observed, setObserved] = useState(150);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  if (!b) return <p>Loading…</p>;

  async function runMeasure() {
    setBusy(true);
    setErr(null);
    try {
      // Default: live — let the configured provider (GA4 or stub) measure.
      // Only inject baseline/observed when the operator opts into a manual demo.
      if (manual) {
        await api.measure(id, Number(baseline), Number(observed));
      } else {
        await api.measure(id);
      }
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
          <h3>Measure outcome</h3>
          <p className="muted">
            Live: uses the configured metrics provider (GA4 when set, else the stub). Toggle manual
            to inject demo numbers instead.
          </p>
          <label style={{ flexDirection: "row", alignItems: "center", gap: 6 }}>
            <input type="checkbox" checked={manual} onChange={(e) => setManual(e.target.checked)} />
            Inject manual metrics (demo)
          </label>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 12, marginTop: 8 }}>
            {manual && (
              <>
                <label>
                  Baseline
                  <input
                    type="number"
                    value={baseline}
                    onChange={(e) => setBaseline(+e.target.value)}
                  />
                </label>
                <label>
                  Observed
                  <input
                    type="number"
                    value={observed}
                    onChange={(e) => setObserved(+e.target.value)}
                  />
                </label>
              </>
            )}
            <button className="primary" disabled={busy} onClick={runMeasure}>
              {manual ? "Measure (manual)" : "Measure (live)"}
            </button>
          </div>
          {err && <p className="error">{err}</p>}
        </div>
      )}
    </div>
  );
}
