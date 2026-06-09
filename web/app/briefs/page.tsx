"use client";

import Link from "next/link";
import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";

export default function Briefs() {
  const { tenant } = useTenant();
  const { data } = useSWR(["briefs", tenant], () => api.briefs(tenant), {
    refreshInterval: 5000,
  });
  const briefs = data?.briefs ?? [];

  return (
    <div>
      <h1>Briefs · {tenant}</h1>
      {briefs.length === 0 ? (
        <p className="muted">
          No briefs yet. <Link href="/new">Create one</Link>.
        </p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Goal</th>
              <th>Status</th>
              <th>Actions</th>
              <th>Outcomes</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {briefs.map((b) => (
              <tr key={b.brief_id}>
                <td>{b.goal}</td>
                <td>
                  <span className={`badge ${b.status}`}>{b.status}</span>
                </td>
                <td>{b.action_count}</td>
                <td>{b.outcome_count}</td>
                <td>
                  <Link href={`/briefs/${b.brief_id}`}>open</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
