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
        {/* Crisp Architectural Dot Telemetry Backdrop — Zero AI Neon Slop */}
        <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
          <div className="precision-grid absolute inset-0" />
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
