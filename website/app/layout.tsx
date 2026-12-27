import type { Metadata } from "next";
import { Inter, JetBrains_Mono, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-space-grotesk",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "Holocube v1.2.27.12.26 — Stop Letting Your AI Coding Agent Grade Its Own Homework",
  description:
    "One zero-dependency plugin turning Antigravity, Claude Code & Codex into an 8-department MNC engineering org: DLP-scrubbed Planning & Resourcing, Queen-Bee Design & Coding, Graphify AST, Context7 MCP, Paranoid QA + Strix Security, and 10-Min Emergency Override.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`dark scroll-smooth ${spaceGrotesk.variable} ${inter.variable} ${jetbrainsMono.variable}`}
    >
      <body className="relative bg-surface text-on-surface font-body antialiased selection:bg-accent selection:text-on-accent overflow-x-hidden">
        {/* Subtle Logo-Blue (#38BDF8) Telemetry Motion & Dot Matrix — Retainer Backdrop */}
        <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
          <div className="precision-grid absolute inset-0" />
          <div className="absolute inset-x-0 top-52 h-px bg-gradient-to-r from-transparent via-accent/15 to-transparent" />
          <div className="absolute inset-y-0 left-1/2 w-px bg-gradient-to-b from-accent/12 via-outline/25 to-transparent" />
          <div className="telemetry-scan absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent/30 to-transparent" />
          <div className="glow-logo-blue absolute -top-28 left-1/4 w-96 h-96 md:w-[560px] md:h-[560px] rounded-full bg-accent/[0.08] blur-3xl" />
          <div className="glow-emerald-subtle absolute top-1/3 -right-16 w-80 h-80 md:w-[480px] md:h-[480px] rounded-full bg-success/[0.06] blur-3xl" />
          <div className="glow-blue-deep absolute bottom-0 left-1/3 w-72 h-72 md:w-[420px] md:h-[420px] rounded-full bg-accent/[0.05] blur-3xl" />
        </div>

        <div className="relative z-10 min-h-screen flex flex-col">
          <Navbar />
          <main className="flex-1">{children}</main>
          <Footer />
        </div>
      </body>
    </html>
  );
}
