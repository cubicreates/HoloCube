import Link from "next/link";
import { AgileLoopInteractive } from "@/components/AgileLoopInteractive";
import { CompanySimulator } from "@/components/CompanySimulator";
import { CopyButton } from "@/components/CopyButton";
import { InstallTabs } from "@/components/InstallTabs";
import { ReviewSection } from "@/components/ReviewSection";

const COMPARISON_ROWS = [
  {
    dimension: "Brainstorming Token Cost",
    raw: "Burns expensive IDE coding quota",
    fragmented: "Still burns IDE quota",
    holocube: "0 IDE tokens (external mode) or Air-Gap Enterprise",
  },
  {
    dimension: "Self-Review Blind Spots",
    raw: "Same chat praises its own broken code",
    fragmented: "Manual prompt copy-pasting",
    holocube: "Fresh zero-history Elephant-Goldfish reviewers",
  },
  {
    dimension: "Large Codebase Navigation",
    raw: "Blindly greps 50 files per turn",
    fragmented: "Separate install & manual wiring",
    holocube: "Graphify Tree-sitter AST graph surfaced in `prime`",
  },
  {
    dimension: "Outdated Library APIs",
    raw: "Hallucinates 2023 framework syntax",
    fragmented: "Manual MCP config per workspace",
    holocube: "Bundled Context7 MCP server out of the box",
  },
  {
    dimension: "QA & Security Verification",
    raw: "Trusts dev claims & static guesses",
    fragmented: "No fault-isolation protocol",
    holocube: "Gate 0 Env Triage + Strix PoC Counterevidence Judge",
  },
  {
    dimension: "Hackathon / 10-Min MVP",
    raw: "Fast, but no structure later",
    fragmented: "Rigid ceremony gets in the way",
    holocube: "Instant 1-sentence Emergency Override bypass",
  },
];

export default function HomePage() {
  return (
    <>
      {/* HERO SECTION */}
      <section className="pt-14 pb-16 md:pt-20 md:pb-24 px-gutter-md md:px-page-margin">
        <div className="mx-auto flex flex-col items-start" style={{ maxWidth: "1360px" }}>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-sm bg-surface-container border border-outline mb-6">
            <span className="w-2 h-2 rounded-full bg-success shrink-0" aria-hidden="true" />
            <span className="font-mono text-mono-sm text-on-surface-variant">
              v1.3.27.12.26 · Active UAT · 14 Skills · 9 Goldfish Agents · 1 Bundled MCP · Zero Core Dependencies
            </span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-on-surface max-w-4xl text-balance mb-5">
            Stop Letting Your AI Coding Agent Grade Its Own Homework.
          </h1>

          <p className="font-body text-body-lg text-on-surface-variant max-w-2xl text-pretty mb-8">
            One unified plugin that turns <span className="text-on-surface font-medium">Antigravity</span>,{" "}
            <span className="text-on-surface font-medium">Claude Code</span>, or{" "}
            <span className="text-on-surface font-medium">Codex</span> into an 8-department MNC engineering org—with a 10-minute Emergency Override whenever you just need to ship.
          </p>

          {/* 1-Line Install + Primary CTAs */}
          <div className="w-full max-w-3xl flex flex-col gap-4 mb-12">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 rounded bg-surface-container border border-outline">
              <code className="font-mono text-mono-md text-accent break-all">
                agy plugin install github:cubicreates/HoloCube
              </code>
              <CopyButton text="agy plugin install github:cubicreates/HoloCube" />
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <a
                href="#simulator"
                className="inline-flex items-center justify-center px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg font-semibold hover:bg-primary-container transition-colors"
              >
                Watch It Work ↓
              </a>
              <Link
                href="/tutorial"
                className="inline-flex items-center justify-center px-5 py-2.5 rounded bg-surface-container text-on-surface font-label text-label-lg border border-outline hover:border-outline-variant hover:bg-surface-container-high transition-colors"
              >
                Line-by-Line Tutorial →
              </Link>
              <Link
                href="/security"
                className="inline-flex items-center justify-center px-5 py-2.5 rounded bg-surface-container text-on-surface-variant font-label text-label-lg border border-outline hover:text-on-surface hover:border-outline-variant transition-colors"
              >
                Enterprise &amp; DLP Security
              </Link>
            </div>
          </div>

          {/* LIVE INTERACTIVE SIMULATOR */}
          <div id="simulator" className="w-full scroll-mt-20">
            <CompanySimulator />
          </div>
        </div>
      </section>

      {/* INTERACTIVE 8-DEPARTMENT AGILE LOOP */}
      <section className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto" style={{ maxWidth: "1360px" }}>
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
            <div>
              <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">Closed-Loop MNC SDLC</span>
              <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">
                8 Departments. One Agile Loop. One Instant Bypass.
              </h2>
            </div>
            <Link href="/departments" className="font-mono text-mono-sm text-accent hover:underline">
              Explore all 8 departments &amp; 14 capabilities →
            </Link>
          </div>
          <AgileLoopInteractive />
        </div>
      </section>

      {/* 1 PLUGIN VS 14 FRAGMENTED PLUGINS */}
      <section className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto" style={{ maxWidth: "1360px" }}>
          <div className="mb-8">
            <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">Why One Unified Plugin</span>
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">
              Raw AI Chat vs. 14 Fragmented Plugins vs. Holocube
            </h2>
          </div>

          <div className="rounded-md bg-surface-container border border-outline overflow-x-auto">
            <table className="w-full text-left border-collapse min-w-[680px]">
              <thead>
                <tr className="border-b border-outline bg-surface-container-low">
                  <th className="px-4 py-3 font-mono text-mono-sm text-on-surface-variant">Engineering Bottleneck</th>
                  <th className="px-4 py-3 font-label text-label-md text-on-surface-variant">Raw IDE Prompting</th>
                  <th className="px-4 py-3 font-label text-label-md text-on-surface-variant">14 Separate Plugins</th>
                  <th className="px-4 py-3 font-label text-label-md text-accent">Holocube v1.3.27.12.26</th>
                </tr>
              </thead>
              <tbody>
                {COMPARISON_ROWS.map((row) => (
                  <tr key={row.dimension} className="border-b border-outline last:border-b-0">
                    <td className="px-4 py-3.5 font-title text-title-md text-on-surface">{row.dimension}</td>
                    <td className="px-4 py-3.5 font-body text-body-sm text-on-surface-variant">{row.raw}</td>
                    <td className="px-4 py-3.5 font-body text-body-sm text-on-surface-variant">{row.fragmented}</td>
                    <td className="px-4 py-3.5 font-mono text-mono-sm text-success">{row.holocube}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* DUAL MODE: STUDENT / INDIE VS ENTERPRISE / MNC */}
      <section className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto" style={{ maxWidth: "1360px" }}>
          <div className="mb-8">
            <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">Built for Both Ends of the Spectrum</span>
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">
              Free for a College Student. Compliant for a Tesla Engineer.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <article className="p-6 rounded-md bg-surface-container border border-outline flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-mono-sm text-accent">--mode external</span>
                <span className="px-2 py-0.5 rounded-sm bg-success-container border border-success/40 font-mono text-mono-sm text-on-success-container">
                  Default · $0 Discovery Tokens
                </span>
              </div>
              <h3 className="font-headline text-headline-md text-on-surface">Indie &amp; Student Courier Mode</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Offloads long Planning &amp; Resourcing conversations to free ChatGPT, Gemini, Grok, or DeepSeek browser tabs via DLP-scrubbed Mega Prompts. Your paid IDE coding tokens stay 100% reserved for Design, Coding, and QA.
              </p>
            </article>

            <article className="p-6 rounded-md bg-surface-container border border-outline flex flex-col gap-4">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-mono-sm text-accent">--mode enterprise</span>
                <span className="px-2 py-0.5 rounded-sm bg-surface border border-outline-variant font-mono text-mono-sm text-on-surface">
                  Air-Gapped · Zero Exfiltration
                </span>
              </div>
              <h3 className="font-headline text-headline-md text-on-surface">Enterprise &amp; MNC Mode</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Runs the exact same ISO 29148 Planning &amp; TELOS Resourcing personas inside isolated local/enterprise subagents so proprietary IP never touches public consumer chatbots—backed by a deterministic 5-layer DLP secret firewall.
              </p>
            </article>
          </div>
        </div>
      </section>

      {/* INSTALL SECTION */}
      <section id="install" className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline scroll-mt-16">
        <div className="mx-auto max-w-5xl">
          <div className="mb-10">
            <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">30-Second Setup</span>
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">
              Install Once Across Antigravity, Claude Code &amp; Codex
            </h2>
          </div>
          <InstallTabs />
        </div>
      </section>

      {/* REVIEWS & REMARKS SECTION */}
      <section id="reviews" className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline scroll-mt-16">
        <div className="mx-auto" style={{ maxWidth: "1360px" }}>
          <div className="mb-10">
            <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">Community Telemetry</span>
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mt-1">
              Reviews &amp; Engineering Remarks
            </h2>
            <p className="font-body text-body-md text-on-surface-variant max-w-2xl mt-2">
              Post as a Guest or with your real email. Your email is never exposed publicly, and when the Next.js SMTP backend is connected, all notifications route server-side with zero maintainer email leaks.
            </p>
          </div>
          <ReviewSection />
        </div>
      </section>
    </>
  );
}
