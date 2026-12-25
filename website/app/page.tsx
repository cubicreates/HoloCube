import Link from "next/link";
import { CopyButton } from "@/components/CopyButton";
import { InstallTabs } from "@/components/InstallTabs";

const PROMPTS = [
  {
    num: "01",
    title: "Start an idea",
    accent: "text-accent",
    text: "Set up Holocube in this folder and give me a Planning Mega Prompt for my idea: [describe your idea].",
  },
  {
    num: "02",
    title: "Design & Anti-Slop UI",
    accent: "text-accent",
    text: "Import my plan, generate a custom anti-slop UI design system, and review it with fresh Goldfish eyes.",
  },
  {
    num: "03",
    title: "Build like a senior dev",
    accent: "text-accent",
    text: "Build the next ready task using TDD, then review your own code with a fresh Code Goldfish.",
  },
  {
    num: "04",
    title: "QA & Hack before launch",
    accent: "text-error",
    text: "Run independent QA and Sidebar-Powered Strix security testing on my local app.",
  },
  {
    num: "05",
    title: "Visual overview",
    accent: "text-accent",
    text: "Open my Holocube CEO Dashboard.",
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
              v1.0.25.12.26 · Zero Dependencies · Antigravity 2.0, Claude Code &amp; Codex
            </span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-display-lg text-on-surface max-w-4xl text-balance mb-gutter-lg">
            Turn Your AI Coding App Into a Full Engineering Company.
          </h1>

          <p className="font-body text-body-lg text-on-surface-variant max-w-2xl text-pretty mb-gutter-xl">
            Free web chatbots do the talking (0 IDE tokens burned). Your IDE sidebar designs anti-slop UI, codes with TDD, reviews with fresh eyes, and red-teams your app before launch.
          </p>

          <div className="flex flex-col sm:flex-row flex-wrap items-center justify-center gap-gutter-md w-full sm:w-auto mb-12 md:mb-16">
            <a
              href="#install"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded bg-primary text-on-primary font-label text-label-lg border border-primary hover:bg-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
            >
              Install Holocube ↓
            </a>
            <Link
              href="/api-reference"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-gutter-sm px-gutter-lg py-3 rounded bg-surface-container text-on-surface font-label text-label-lg border border-outline hover:border-outline-variant hover:bg-surface-container-high focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent transition-colors duration-state-change ease-state-change"
            >
              Developer API Reference
            </Link>
          </div>

          {/* Hero Visual Card ("The 2-Chat Trick") */}
          <div className="w-full max-w-5xl text-left rounded-md bg-surface-container border border-outline overflow-hidden">
            <div className="px-gutter-lg py-3 border-b border-outline bg-surface-container-low flex items-center justify-between gap-gutter-md">
              <div className="flex items-center gap-gutter-sm">
                <span className="font-mono text-mono-sm text-accent uppercase tracking-wider">The 2-Chat Trick</span>
              </div>
              <span className="font-mono text-mono-sm text-on-surface-variant">Architecture Overview</span>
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
                      0 IDE Tokens Burned
                    </span>
                  </div>
                  <h2 className="font-title text-title-lg text-on-surface">
                    Free Web Chatbot — ChatGPT / Claude / Gemini Web
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Handles open-ended ideation and heavy back-and-forth outside your coding budget.
                  </p>
                </div>
                <div className="grid grid-cols-2 gap-gutter-sm pt-gutter-sm">
                  {["Planning", "Resourcing", "Marketing", "Mediator"].map((dept) => (
                    <div
                      key={dept}
                      className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-label text-label-md text-on-surface"
                    >
                      {dept}
                    </div>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-2 flex lg:flex-col items-center justify-center gap-gutter-md py-gutter-sm">
                <div className="px-3 py-1.5 rounded-sm bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-accent text-center whitespace-nowrap">
                  Mega Prompt →
                </div>
                <div className="px-3 py-1.5 rounded-sm bg-surface-container-high border border-outline-variant font-mono text-mono-sm text-on-surface-variant text-center whitespace-nowrap">
                  ← Paste Reply
                </div>
              </div>

              <div className="lg:col-span-5 flex flex-col justify-between gap-gutter-md p-gutter-lg rounded bg-surface border border-outline">
                <div className="flex flex-col gap-gutter-sm">
                  <span className="font-mono text-mono-sm text-accent">WINDOW 2</span>
                  <h2 className="font-title text-title-lg text-on-surface">
                    Your Coding App — Antigravity 2.0 / Claude Code / Codex
                  </h2>
                  <p className="font-body text-body-sm text-on-surface-variant">
                    Executes structured engineering pipelines with isolated subagents and zero memory bloat.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm pt-gutter-sm">
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-mono text-mono-sm text-on-surface">
                    1. Anti-Slop Design
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-mono text-mono-sm text-on-surface">
                    2. TDD + Code Goldfish
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-error/40 font-mono text-mono-sm text-on-surface">
                    3. Browser + Strix Security QA
                  </div>
                  <div className="px-3 py-2 rounded-sm bg-surface-container border border-outline font-mono text-mono-sm text-on-surface">
                    4. Local CEO Cockpit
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
              Install in 30 Seconds — No Terminal Required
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
              Zero Jargon. Just 5 Plain-English Sentences.
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant max-w-2xl mx-auto">
              You never have to memorize terminal commands. Copy-paste plain English into your AI chat and Holocube runs behind the scenes.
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
              Engineered for Zero-Slop Shipping
            </h2>
            <p className="font-body text-body-lg text-on-surface-variant max-w-2xl mx-auto">
              Six self-contained subsystems running on Python 3.11+ with zero external dependencies.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-gutter-lg items-stretch">
            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Sidebar Token Protection</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Offloads long Planning &amp; Marketing chats to external chatbots via structured Mega Prompts.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Elephant-Goldfish Reviews</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Spawns fresh subagents with zero chat memory to catch spec &amp; code bugs with exact file:line citations.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Anti-Slop UI/UX Engine</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                Offline Python BM25 engine with 194 industry rules, 80 UI styles, 194 palettes &amp; 23 framework stacks.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Beads-Style Task Memory</h3>
              <p className="font-body text-body-md text-on-surface-variant">
                <code className="font-mono text-mono-sm text-on-surface bg-surface px-1.5 py-0.5 rounded-sm border border-outline">
                  holocube prime
                </code>
                , dependency-aware backlog DAG, and durable memories across sessions.
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-error/50">
              <h3 className="font-title text-title-lg text-on-surface">Sidebar-Powered Strix QA</h3>
              <p className="font-body text-body-md text-on-surface-variant text-balance">
                OWASP + Next.js/FastAPI/Supabase red-team playbooks + PoC Counterevidence Judge using your sidebar AI ($0 extra API key).
              </p>
            </article>

            <article className="h-full flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
              <h3 className="font-title text-title-lg text-on-surface">Local CEO Cockpit &amp; Safety Net</h3>
              <p className="font-body text-body-md text-on-surface-variant text-balance">
                Loopback-only HTML dashboard, SIRRP crash recovery, sanitized backups &amp; Ed25519 CEO auth.
              </p>
            </article>
          </div>
        </div>
      </section>
    </>
  );
}
