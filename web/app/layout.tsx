import "./globals.css";
import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import { TenantProvider } from "@/lib/tenant";

export const metadata: Metadata = {
  title: "Agentic Marketing — Operator Console",
  description: "System health + approval inbox for the agentic marketing org",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <TenantProvider>
          <Nav />
          <main className="container">{children}</main>
        </TenantProvider>
      </body>
    </html>
  );
}
