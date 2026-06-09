"use client";

import Link from "next/link";
import { TenantSelector } from "./TenantSelector";

export function Nav() {
  return (
    <header className="nav">
      <div className="brand">🧭 Agentic Marketing</div>
      <nav className="links">
        <Link href="/">Dashboard</Link>
        <Link href="/approvals">Approvals</Link>
        <Link href="/briefs">Briefs</Link>
        <Link href="/new">New brief</Link>
        <Link href="/audit">Audit</Link>
        <Link href="/settings">Settings</Link>
      </nav>
      <TenantSelector />
    </header>
  );
}
