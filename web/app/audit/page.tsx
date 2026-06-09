"use client";

import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";

export default function Audit() {
  const { tenant } = useTenant();
  const { data } = useSWR(["audit", tenant], () => api.audit(tenant), {
    refreshInterval: 5000,
  });
  const events = data?.events ?? [];

  return (
    <div>
      <h1>Audit log · {tenant}</h1>
      {events.length === 0 && <p className="muted">No events yet.</p>}
      {events.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Event</th>
              <th>Brief</th>
              <th>Detail</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e, i) => (
              <tr key={i}>
                <td className="muted">{new Date(e.ts).toLocaleString()}</td>
                <td>
                  <span className="badge">{e.event}</span>
                </td>
                <td className="muted">{e.brief_id}</td>
                <td className="muted">{JSON.stringify(e.detail)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
