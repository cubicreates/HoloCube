import Link from "next/link";
import { CopyButton } from "@/components/CopyButton";
import { InstallTabs } from "@/components/InstallTabs";

const PROMPTS = [
  {
    num: "01",
    title: "Planning (Dreamer)",
    accent: "text-accent",
    text: "I have a project idea: [describe it]. Initialize Holocube and give me the Planning Mega Prompt.",
  },
  {
    num: "02",
    title: "Resourcing (Skeptic)",
    accent: "text-accent",
    text: "Here is the Planning Handover from my browser chat. Save PRD.md and give me the Resourcing Mega Prompt.",
  },
  {
    num: "03",
    title: "Queen-Bee Design",
    accent: "text-accent",
    text: "Here is the negotiated SRS from Resourcing. Save it, run UI UX Pro Max + Stitch, and review with fresh Goldfish eyes.",
  },
  {
    num: "04",
    title: "Queen-Bee Coding",
    accent: "text-accent",
    text: "Dispatch Coding Worker Bees on the ready Beads tasks with TDD, then run a fresh Code Goldfish diff review.",
  },
  {
    num: "05",
    title: "Paranoid QA + Strix",
    accent: "text-error",
    text: "Run zero-trust QA (check environment first, then functional E2E) and Strix security red-teaming on my local app.",
  },
  {
    num: "06",
    title: "10-Min Override",
    accent: "text-success",
    text: "Emergency override: skip all SDLC ceremony and build this quick prototype right now.",
  },
];

export default function HomePage() {
  return (
    <>
      {/* HERO SECTION */}
      <section className="py-16 md:py-section px-gutter-md md:px-page-margin">
        <div className="mx-auto flex flex-col items-center text-center" style={{ maxWidth: "1440px" }}>
          <div
            role="status"
            className="inline-flex items-center gap-gutter-sm px-3.5 py-1.5 rounded-full bg-surface-container border border-outline mb-gutter-lg"
          >
            <span className="w-2 h-2 rounded-full bg-success shrink-0" aria-hidden="true" />
            <span className="font-mono text-mono-sm text-on-surface-variant">
              v1.1.27.12.26 · Zero Dependencies · Antigravity, Claude Code &amp; Codex
            </span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-on-surface max-w-4xl text-balance mb-gutter-lg">
            One Unified MNC-Grade AI Software Company Plugin.
          </h1>

          <p className="font-body text-body-lg text-on-surface-variant max-w-2xl text-pretty mb-gutter-xl">
            Browser chatbots ideate &amp; negotiate feasibility (0 IDE tokens burned, DLP-scrubbed). Your IDE sidebar runs Queen-Bee Design (UI UX Pro Max + Stitch), Coding (Ruflo + Beads + Elephant-Goldfish), Paranoid Environment-First QA + Strix Security, Deployment, and a 10-Minute Emergency Override.
          </p>

          <div className="flex flex-col sm:flex-row flex-wrap items-center justify-center gap-gutter-md w-full sm:w-auto mb-12 md:mb-16">
            <a
              href="#install"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded bg-primary text-on-primary font-label text-label-lg border border-primary hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
            >
              Install Holocube ↓
            </a>
            <Link
              href="/tutorial"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded bg-surface-container text-accent font-label text-label-lg border border-accent/40 hover:border-accent hover:bg-surface-container-high focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
            >
              Line-by-Line Tutorial →
            </Link>
            <Link
              href="/api-reference"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded bg-surface-container text-on-surface font-label text-label-lg border border-outline hover:border-outline-variant hover:bg-surface-container-high focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
            >
              API &amp; CLI Reference
            </Link>
          </div>

          {/* Hero Visual Card ("The MNC Dual-Window Flow") */}
          <div className="w-full max-w-5xl text-left rounded-md bg-surface-container border border-outline overflow-hidden">
            <div className="px-gutter-lg py-3 border-b border-outline bg-surface-container-low flex items-center justify-between gap-gutter-md">
              <div className="flex items-center gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">MNC Hybrid SDLC Flow</span>
              </div>
              <span className="font-mono text-mono-sm text-on-surface-variant">External Mode or Enterprise Air-Gap</span>
            </div>

            <div className="p-gutter-lg md:p-gutter-xl grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
              <div className="lg:col-span-5 flex flex-col justify-between gap-gutter-md p-gutter-lg rounded bg-surface border border-outline">
                <div className="flex flex-col gap-gutter-sm">
                  <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
                    <span className="font-mono text-mono-sm text-accent">WINDOW 1</span>
                    <span
                      role="status"
                      className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-success-container border border-success/40 font-mono text-mono-sm text-on-success-container whitespace-nowrap shrink-0"
                    >
                      <span className="w-1.5 h-1.5 rounded-full bg-success" aria-hidden="true" />
                      0 IDE Tokens + DLP Scrubbed
                    </span>
                  </div>
                  <h2 className="font-title text-title-lg text-on-surface">
                    Browser Chat — ChatGPT / Gemini / Grok / DeepSeek
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Two separate chats: open-minded Planning dreams big (ISO 29148), then skeptical Resourcing bargains feasibility (TELOS + FMEA) before writing SRS.md.
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-gutter-sm pt-gutter-sm">
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-label text-label-md text-on-surface">
                    1. Planning (Dreamer)
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-label text-label-md text-on-surface">
                    2. Resourcing (Skeptic)
                  </div>
                </div>
              </div>

              <div className="lg:col-span-2 flex lg:flex-col items-center justify-center gap-gutter-md py-gutter-sm">
                <div className="px-3 py-1.5 rounded-sm bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-accent text-center whitespace-nowrap">
                  Mega Prompt →
                </div>
                <div className="px-3 py-1.5 rounded-sm bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-on-surface-variant text-center whitespace-nowrap">
                  ← Paste Markdown
                </div>
              </div>

              <div className="lg:col-span-5 flex flex-col justify-between gap-gutter-md p-gutter-lg rounded bg-surface border border-outline">
                <div className="flex flex-col gap-gutter-sm">
                  <span className="font-mono text-mono-sm text-accent">WINDOW 2</span>
                  <h2 className="font-title text-title-lg text-on-surface">
                    IDE Sidebar — Antigravity / Claude Code / Codex
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Queen-Bee multi-agent execution with disjoint file ownership, fresh Goldfish reviews, zero-trust QA, and a 10-min Emergency Override.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm pt-gutter-sm">
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-mono text-mono-sm text-on-surface">
                    3. UI UX Pro Max + Stitch
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-mono text-mono-sm text-on-surface">
                    4. Ruflo + Code Goldfish
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-error/40 font-mono text-mono-sm text-on-surface">
                    5. Env-First QA + Strix
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-success/40 font-mono text-mono-sm text-on-surface">
                    6. Deploy + 10m Override
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* TABBED INSTALLATION SECTION */}
      <section id="install" className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto max-w-5xl">
          <div className="text-center mb-12">
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mb-gutter-sm">
              Install in 30 Seconds — One Plugin, Zero Bloat
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant">
              Works with Desktop Apps, IDE sidebars, or CLI.
            </p>
          </div>
          <InstallTabs />
        </div>
      </section>

      {/* HOW TO START SECTION */}
      <section id="start" className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto max-w-5xl">
          <div className="text-center mb-12">
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mb-gutter-sm">
              Zero Jargon. Just 6 Plain-English Sentences.
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant max-w-2xl mx-auto">
              Want the complete click-by-click, line-by-line walkthrough?{" "}
              <Link href="/tutorial" className="text-accent hover:underline font-medium">
                Read the full Tutorial →
              </Link>
            </p>
          </div>

          <div className="flex flex-col gap-gutter-md">
            {PROMPTS.map((p) => (
              <article
                key={p.num}
                className="flex flex-col lg:flex-row lg:items-center justify-between gap-gutter-md p-gutter-md rounded-md bg-surface-container border border-outline"
              >
                <div className="flex items-center gap-gutter-sm lg:w-64 shrink-0">
                  <span className={`font-mono text-mono-sm ${p.accent}`}>{p.num}</span>
                  <h3 className="font-title text-title-lg text-on-surface">{p.title}</h3>
                </div>
                <div className="flex-1 min-w-0 bg-surface border border-outline rounded-sm px-3.5 py-2.5">
                  <p className="font-mono text-mono-sm sm:text-mono-md text-on-surface-variant break-words">&quot;{p.text}&quot;</p>
                </div>
                <CopyButton text={p.text} />
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* FEATURES BENTO GRID */}
      <section id="features" className="py-16 md:py-section px-gutter-md md:px-page-margin border-t border-outline">
        <div className="mx-auto" style={{ maxWidth: "1440px" }}>
          <div className="text-center mb-12">
            <h2 className="font-headline text-headline-lg-mobile md:text-headline-lg text-on-surface mb-gutter-sm">
              Engineered to MNC Standards
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant max-w-2xl mx-auto">
              14 integrated capabilities (including Graphify AST knowledge graph &amp; bundled Context7 MCP) unified behind one Python 3.11+ stdlib core with automatic zero-friction fallbacks.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter-lg items-stretch">
            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Dreamer Planning + Skeptic Resourcing</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                ISO/IEC/IEEE 29148 Planning followed by TELOS + FMEA Resourcing that bargains Options A/B/C. Built-in DLP secret firewall +{" "}
                <code className="font-mono text-mono-sm text-on-surface bg-surface px-1.5 py-0.5 rounded-sm border border-outline">
                  enterprise
                </code>{" "}
                air-gap mode.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Queen-Bee Design (UI UX Pro Max + Stitch)</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Offline BM25 design tokens feed directly into Stitch MCP (or stitch.com prompt fallback), paired with OpenSpec delta specs and fresh Goldfish critique.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Queen-Bee Coding (Ruflo + Beads + Goldfish)</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Single Beads task DAG dispatched via Ruflo or native subagent Git worktrees under Red/Green TDD, gated by zero-history Code Goldfish diff reviewers.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-error/50">
              <h3 className="font-title text-title-lg text-on-surface">Paranoid Environment-First QA + Strix</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Trusts nobody—audits OS/emulator/hardware/video frames before blaming code, runs agent-browser E2E, and executes Strix red-teaming with a PoC Counterevidence Judge.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Unified Capability Broker</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Run{" "}
                <code className="font-mono text-mono-sm text-on-surface bg-surface px-1.5 py-0.5 rounded-sm border border-outline">
                  holocube doctor
                </code>{" "}
                to verify all 14 capabilities (including Graphify &amp; Context7 MCP)—with seamless automatic fallbacks so Holocube works immediately as one plugin.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-success/40">
              <h3 className="font-title text-title-lg text-on-surface">Agile Maintenance + 10-Min Override</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Calm Git-tagged releases and Maintenance looping v2 back to Planning—plus an instant Emergency Override that drops all SDLC ceremony for hackathons and 10-min MVPs.
              </p>
            </article>
          </div>
        </div>
      </section>
    </>
  );
}
