"use client";

import useSWR from "swr";
import { api } from "@/lib/api";
import { useTenant } from "@/lib/tenant";

export function TenantSelector() {
  const { tenant, setTenant } = useTenant();
  const { data } = useSWR("tenants", () => api.tenants());
  const tenants = data?.tenants ?? [];
  const options = Array.from(new Set([tenant, ...tenants])).filter(Boolean);

  return (
    <div className="tenant">
      <label htmlFor="tenant">Tenant</label>
      <select id="tenant" value={tenant} onChange={(e) => setTenant(e.target.value)}>
        {options.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
    </div>
  );
}
