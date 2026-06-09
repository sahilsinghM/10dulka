"use client";

import { createContext, useContext, useEffect, useState } from "react";

interface TenantCtx {
  tenant: string;
  setTenant: (t: string) => void;
}

const Ctx = createContext<TenantCtx>({ tenant: "acme", setTenant: () => {} });

export function TenantProvider({ children }: { children: React.ReactNode }) {
  const [tenant, setTenantState] = useState("acme");

  useEffect(() => {
    const saved = window.localStorage.getItem("tenant");
    if (saved) setTenantState(saved);
  }, []);

  const setTenant = (t: string) => {
    setTenantState(t);
    window.localStorage.setItem("tenant", t);
  };

  return <Ctx.Provider value={{ tenant, setTenant }}>{children}</Ctx.Provider>;
}

export const useTenant = () => useContext(Ctx);
