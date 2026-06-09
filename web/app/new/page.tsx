"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";

export default function NewBrief() {
  const { tenant, setTenant } = useTenant();
  const [t, setT] = useState(tenant);
  const [goal, setGoal] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const router = useRouter();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await api.startBrief(t, goal);
      setTenant(t);
      router.push("/approvals");
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1>New brief</h1>
      <form onSubmit={submit} className="form">
        <label>
          Tenant
          <input value={t} onChange={(e) => setT(e.target.value)} required />
        </label>
        <label>
          Goal
          <input
            value={goal}
            onChange={(e) => setGoal(e.target.value)}
            placeholder="best CRM for startups"
            required
          />
        </label>
        <button className="primary" disabled={busy}>
          Create &amp; draft
        </button>
        {err && <p className="error">{err}</p>}
      </form>
      <p className="muted" style={{ marginTop: 16 }}>
        The agent drafts content and proposes an action; it then waits for you in the approval inbox.
      </p>
    </div>
  );
}
