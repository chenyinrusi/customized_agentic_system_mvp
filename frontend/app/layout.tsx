import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agentic System MVP",
  description: "AI Agent system — Chat + Stats",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <nav style={{ background: "var(--surface)", padding: "12px 20px", display: "flex", gap: 20, borderBottom: "1px solid #333" }}>
          <a href="/" style={{ color: "var(--accent)", textDecoration: "none", fontWeight: 600 }}>Chat</a>
          <a href="/stats" style={{ color: "var(--accent)", textDecoration: "none" }}>Stats</a>
        </nav>
        <main style={{ minHeight: "calc(100vh - 49px)" }}>
          {children}
        </main>
      </body>
    </html>
  );
}
