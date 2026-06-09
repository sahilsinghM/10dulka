"use client";

import { useEffect, useState } from "react";
import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";
import type { TenantConfig } from "@/lib/types";

export default function Settings() {
  const { tenant } = useTenant();
  const { data, mutate } = useSWR<TenantConfig>(["config", tenant], () => api.tenantConfig(tenant));

  const [brandVoice, setBrandVoice] = useState("");
  const [budget, setBudget] = useState(0);
  const [autoApprove, setAutoApprove] = useState(0);
  const [banned, setBanned] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!data) return;
    setBrandVoice(data.brand_voice);
    setBudget(data.monthly_budget_usd);
    setAutoApprove(data.auto_approve_under_usd);
    setBanned(data.banned_claims.join(", "));
  }, [data]);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      await api.setTenantConfig(tenant, {
        brand_voice: brandVoice,
        monthly_budget_usd: Number(budget),
        auto_approve_under_usd: Number(autoApprove),
        banned_claims: banned
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      mutate();
      setMsg("Saved.");
    } catch (e) {
      setMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1>Settings · {tenant}</h1>
      <p className="muted">
        Governance config. Raise <b>auto-approve under $</b> above 0 to let cheap, reversible,
        unblocked actions ship without a human (supervised autonomy).
      </p>
      <form onSubmit={save} className="form">
        <label>
          Brand voice
          <input value={brandVoice} onChange={(e) => setBrandVoice(e.target.value)} />
        </label>
        <label>
          Monthly budget ($)
          <input type="number" value={budget} onChange={(e) => setBudget(+e.target.value)} />
        </label>
        <label>
          Auto-approve under ($)
          <input
            type="number"
            value={autoApprove}
            onChange={(e) => setAutoApprove(+e.target.value)}
          />
        </label>
        <label>
          Banned claims (comma-separated)
          <input value={banned} onChange={(e) => setBanned(e.target.value)} />
        </label>
        <button className="primary" disabled={busy}>
          Save
        </button>
        {msg && <p className={msg === "Saved." ? "muted" : "error"}>{msg}</p>}
      </form>
    </div>
  );
}
