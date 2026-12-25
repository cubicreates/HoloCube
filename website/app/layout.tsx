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
  title: "Holocube — Turn Your AI Coding App Into a Full Engineering Company",
  description:
    "Portable, zero-dependency AI virtual software engineering org for Antigravity 2.0, Claude Code & Codex. Created by Cubicreates.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html
      lang="en"
      className={`dark scroll-smooth ${spaceGrotesk.variable} ${inter.variable} ${jetbrainsMono.variable}`}
    >
      <body className="relative bg-surface text-on-surface font-body antialiased selection:bg-primary selection:text-on-primary overflow-x-hidden">
        {/* Fluorescent Glowing Motion & Cartesian Coordinate Background */}
        <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
          <div className="cartesian-grid absolute inset-0" />
          <div className="absolute inset-x-0 top-48 h-px bg-accent/15" />
          <div className="absolute inset-y-0 left-1/2 w-px bg-accent/15" />
          <div className="glow-orb-primary absolute -top-24 left-1/4 w-96 h-96 md:w-[560px] md:h-[560px] rounded-full bg-accent/10 blur-3xl" />
          <div className="glow-orb-secondary absolute top-1/3 right-1/6 w-80 h-80 md:w-[500px] md:h-[500px] rounded-full bg-primary/10 blur-3xl" />
          <div className="glow-orb-emerald absolute bottom-12 left-1/3 w-72 h-72 md:w-[420px] md:h-[420px] rounded-full bg-success/10 blur-3xl" />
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
