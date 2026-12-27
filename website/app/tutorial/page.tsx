import type { Metadata } from "next";
import Link from "next/link";
import { CopyButton } from "@/components/CopyButton";

export const metadata: Metadata = {
  title: "Line-by-Line Tutorial — Holocube v1.1.27.12.26",
  description:
    "Step-by-step, line-by-line walkthrough of the entire Holocube v1.1.27.12.26 MNC virtual software company workflow: Planning, Resourcing, Queen-Bee Design & Coding, Paranoid QA + Strix, Deploy, Maintenance, and 10-Min Emergency Override.",
};

interface TutorialStep {
  step: string;
  department: string;
  surface: string;
  accent: string;
  summary: string;
  whatYouDo: string[];
  youType?: string;
  cliCommand?: string;
  outputFiles: string[];
}

const STEPS: TutorialStep[] = [
  {
    step: "01",
    department: "Initialize & Capability Check",
    surface: "IDE Sidebar / Terminal",
    accent: "text-accent",
    summary:
      "Boot your workspace in `external` mode (0 IDE tokens for Planning/Resourcing via browser chats) or `enterprise` mode (air-gapped local subagents), then verify all 14 capabilities with one command.",
    whatYouDo: [
      "Open your project folder in Antigravity, Claude Code, or Codex.",
      "Initialize `.holocube/` (creates `docs/`, `prompts/`, `changes/`, `tasks/`, `memory/`, `qa/`).",
      "Run `doctor` to inspect Stitch MCP, Ruflo, UI UX Pro Max, Beads, EGM, Strix, agent-browser, `/watch`, Agent-Reach, Graphify, bundled Context7 MCP, DLP Firewall, and Git.",
    ],
    cliCommand:
      'py -3 -m core.tools.holocube_cli init --project-dir . --name "MyMusicPlayer" --mode external && py -3 -m core.tools.holocube_cli doctor --project-dir .',
    outputFiles: [".holocube/project.json"],
  },
  {
    step: "02",
    department: "Planning Department (Open-Minded Dreamer)",
    surface: "IDE → Browser Chat → IDE",
    accent: "text-accent",
    summary:
      "Planning is open-minded like an MNC product strategy team—if you want to build an artificial sun, it helps you structure the full vision using ISO/IEC/IEEE 29148 without burning IDE tokens.",
    whatYouDo: [
      "Tell your IDE sidebar your raw idea. Holocube stops you from wasting IDE tokens, scans for secrets via the DLP firewall, and writes `.holocube/prompts/planning-mega-prompt.md`.",
      "Open ChatGPT (`chatgpt.com`), Gemini (`gemini.com`), Grok (`grok.ai`), or DeepSeek (`deepseek.com`) in a browser and paste the Planning Mega Prompt.",
      "Ideate back-and-forth in 3–5 question clusters (Vision, Personas, User Journeys, `FR-xx`, `NFR-xx`, MoSCoW).",
      "Type `FINALIZE HANDOVER` in the browser chat. Copy the `# HOLOCUBE PLANNING HANDOVER — PRD` Markdown block and paste it back into your IDE sidebar.",
    ],
    youType: "I have a project idea: an offline hi-fi music player for desktop and mobile. Start Planning and give me my Planning Mega Prompt.",
    cliCommand:
      'py -3 -m core.tools.holocube_cli prompt generate --project-dir . --dept planning --idea "Offline hi-fi music player"',
    outputFiles: [".holocube/prompts/planning-mega-prompt.md", ".holocube/docs/PRD.md"],
  },
  {
    step: "03",
    department: "Resourcing Department (Skeptical MNC Bargainer)",
    surface: "IDE → NEW Browser Chat + PRD.md → IDE",
    accent: "text-accent",
    summary:
      "Resourcing is the skeptical counterpoint. It opens in a BRAND NEW chat so it stays unbiased, audits TELOS Feasibility + FMEA risks, and bargains with Options A (Full Vision), B (80/20 MVP), and C (Alternative Stack).",
    whatYouDo: [
      "Right after saving `PRD.md`, Holocube generates `.holocube/prompts/resourcing-mega-prompt.md` and automatically lists `.holocube/docs/PRD.md` as the required attachment.",
      "Open a BRAND NEW chat in ChatGPT/Gemini/Grok/DeepSeek, attach `.holocube/docs/PRD.md`, and paste the Resourcing Mega Prompt.",
      "Negotiate scope, API/cloud costs, tech stack, and complexity tier (`Mini` | `Medium` | `Mega`) until you agree.",
      "Type `FINALIZE HANDOVER`, copy the `# HOLOCUBE RESOURCING HANDOVER — FEASIBILITY & SRS` block, and paste it back into your IDE sidebar.",
    ],
    youType: "Here is the Planning Handover. Save PRD.md and generate my Resourcing Mega Prompt.",
    cliCommand: "py -3 -m core.tools.holocube_cli prompt generate --project-dir . --dept resourcing",
    outputFiles: [
      ".holocube/prompts/resourcing-mega-prompt.md",
      ".holocube/docs/FEASIBILITY.md",
      ".holocube/docs/SRS.md",
    ],
  },
  {
    step: "04",
    department: "Design Department (Queen Bee + UI UX Pro Max + Stitch + EGM)",
    surface: "IDE Sidebar (Multi-Agent)",
    accent: "text-accent",
    summary:
      "The Design Head (Queen Bee) orchestrates 3 parallel Worker Bees so you get bespoke anti-slop UI screens, clean OpenSpec architecture, and fresh-eye critique before any code is written.",
    whatYouDo: [
      "Worker Bee 1 (UI/UX): Runs offline `ui-ux-pro-max` BM25 tokens → feeds them directly into `StitchMCP` (or generates `.holocube/prompts/stitch-mega-prompt.md` for `stitch.com` if MCP is offline).",
      "Worker Bee 2 (Architecture): Writes `.holocube/changes/<slug>/` (`proposal.md`, `specs/`, `design.md`, `tasks.md`).",
      "Worker Bee 3 (Adversarial Critic): Spawns fresh zero-history Elephant-Goldfish subagents (`comprehension`, `design_critic`, `implementation_readiness`) to flag Blockers/Majors with exact citations.",
      "You review/tweak the Stitch UI screens and approve the design.",
    ],
    cliCommand:
      'py -3 -m core.tools.holocube_cli design system "minimalist dark audio studio player" --stack flutter',
    outputFiles: [".holocube/changes/<slug>/design.md", ".holocube/changes/<slug>/tasks.md"],
  },
  {
    step: "05",
    department: "Coding Department (Queen Bee + Ruflo + Beads + Code Goldfish)",
    surface: "IDE Sidebar (Multi-Agent)",
    accent: "text-accent",
    summary:
      "Coding uses ONE task graph (Beads), dispatches disjoint-file Worker Bees via Ruflo (or native subagents + Git worktrees), enforces Red/Green TDD, and blocks QA handover until fresh Code Goldfish passes the diff.",
    whatYouDo: [
      "Run `prime` and `backlog ready` to load only unblocked tasks and durable memories (zero context bloat).",
      "Coding Head (Queen Bee) claims tasks and dispatches parallel Worker Bees via Ruflo (or native subagents in isolated Git worktrees) with strictly disjoint file ownership.",
      "Every feature/fix follows strict Red → Green → Refactor TDD with real test execution.",
      "Before QA sees anything, fresh zero-history Code Goldfish reviewers inspect `design.md` + `git diff` and enforce `file:line` citations.",
    ],
    cliCommand:
      'py -3 -m core.tools.holocube_cli prime --project-dir . && py -3 -m core.tools.holocube_cli backlog ready --project-dir .',
    outputFiles: [".holocube/tasks/graph.json", ".holocube/memory/facts.json"],
  },
  {
    step: "06",
    department: "Paranoid QA & Strix Security (Trust Nobody)",
    surface: "IDE Sidebar (Read-Only Isolated)",
    accent: "text-error",
    summary:
      "QA trusts nobody—not Dev, not you, not the emulator. It runs Environment-First Fault Isolation before blaming code, then executes Functional E2E and Sidebar-Powered Strix red-teaming.",
    whatYouDo: [
      "Gate 0 (Environment & Fault Isolation): Suppose your music player has no sound in an emulator. QA checks runtime logs, OS audio routing, and asks where it is running (or inspects your screen recording via `/watch`) BEFORE letting Dev rewrite working code.",
      "Gate 1 (Functional E2E): Runs real unit/integration suites + `agent-browser` (or native browser subagent) traced against `SRS.md` acceptance criteria.",
      "Gate 2 (Strix Security): Parallel attackers probe Auth/IDOR, Injection/SSRF, and Business Logic, filtered by a Counterevidence Judge (no working PoC = rejected).",
      "Gate 3 (Immutability): `git status --porcelain` proves QA never modified `src/`.",
    ],
    youType: "Run zero-trust QA (Gate 0 environment triage, functional E2E, and Strix security red-teaming) on my local app.",
    outputFiles: [".holocube/qa/QA-REPORT.md"],
  },
  {
    step: "07",
    department: "Deployment Department (Chill, Practical Release Engineers)",
    surface: "IDE Sidebar / Terminal",
    accent: "text-accent",
    summary:
      "No bureaucratic JSON stamping—just calm, repeatable releases with real builds, secret checks, annotated Git rollback tags, staging verification, and explicit human sign-off for production.",
    whatYouDo: [
      "Verifies `.holocube/qa/QA-REPORT.md` is `PASS` and executes the real production build command.",
      "Checks env vars and scans configs with `holocube prompt scrub` to ensure zero leaked secrets.",
      "Tags a clean Git rollback point (`git tag -a v1.0.0`), verifies staging, gets your explicit go-ahead for production, and runs a post-deploy smoke test.",
    ],
    cliCommand: "py -3 -m core.tools.holocube_cli prompt scrub --file .env.example",
    outputFiles: [".holocube/docs/RELEASES.md"],
  },
  {
    step: "08",
    department: "Maintenance Department → Agile Loop Back to Planning",
    surface: "IDE Sidebar",
    accent: "text-accent",
    summary:
      "Keeps production healthy and closes the Agile loop: production bugs go through QA Gate 0 first, incidents get blameless postmortems, and new v2 features loop cleanly back to Step 02 (Planning).",
    whatYouDo: [
      "Bug reports are triaged via QA Gate 0 (Environment vs. Code) before creating a targeted Beads task.",
      "Major incidents append a concise Timeline / Root Cause / Prevention entry to `.holocube/docs/POSTMORTEMS.md`.",
      "New feature requests or v2 roadmaps route straight back to `holocube-planning-handover` to start the next Agile cycle.",
    ],
    outputFiles: [".holocube/docs/POSTMORTEMS.md"],
  },
  {
    step: "09",
    department: "Emergency Override (10-Minute Hackathon / MVP Bypass)",
    surface: "IDE Sidebar (Raw Speed)",
    accent: "text-success",
    summary:
      "Got 10 minutes left in a hackathon or need an urgent last-minute add-on? Emergency Override chucks ALL SDLC ceremony out the window and acts like a pure, zero-overhead coding IDE.",
    whatYouDo: [
      "Say 'emergency override', 'hackathon mode', or 'skip SDLC' in chat.",
      "Zero Planning Mega Prompts, zero Resourcing, zero Stitch/OpenSpec ceremony, zero Beads ticket overhead.",
      "Direct senior-engineer coding, quick sanity build check, shipped in 1–2 turns.",
    ],
    youType: "Emergency override: skip all SDLC and add a keyboard shortcut for play/pause right now.",
    outputFiles: ["Direct edits to your codebase — zero Holocube overhead"],
  },
];

export default function TutorialPage() {
  return (
    <section className="py-16 md:py-section px-gutter-md md:px-page-margin">
      <div className="mx-auto max-w-5xl">
        {/* Header */}
        <div className="flex flex-col gap-gutter-md mb-12">
          <div className="flex flex-wrap items-center gap-gutter-sm">
            <Link
              href="/"
              className="font-mono text-mono-sm text-on-surface-variant hover:text-accent transition-colors"
            >
              ← Back to Holocube
            </Link>
            <span className="text-outline-variant">/</span>
            <span className="font-mono text-mono-sm text-accent">Line-by-Line Tutorial</span>
          </div>

          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Line-by-Line: How Holocube v1.1.27.12.26 Actually Works
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Every exact step from raw idea to shipped production app—what you type, what runs under the hood, what files get written, and how each department hands off to the next (plus the 10-minute Emergency Override).
          </p>
        </div>

        {/* Steps Timeline */}
        <div className="flex flex-col gap-gutter-lg">
          {STEPS.map((s) => (
            <article
              key={s.step}
              className="rounded-md bg-surface-container border border-outline overflow-hidden"
            >
              <div className="px-gutter-lg py-3.5 border-b border-outline bg-surface-container-low flex flex-wrap items-center justify-between gap-gutter-sm">
                <div className="flex items-center gap-gutter-sm">
                  <span className={`font-mono text-mono-md font-semibold ${s.accent}`}>STEP {s.step}</span>
                  <h2 className="font-title text-title-lg text-on-surface">{s.department}</h2>
                </div>
                <span className="px-2.5 py-0.5 rounded-full bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                  {s.surface}
                </span>
              </div>

              <div className="p-gutter-lg flex flex-col gap-gutter-md">
                <p className="font-body text-body-md text-on-surface">{s.summary}</p>

                <ol className="list-decimal list-inside flex flex-col gap-2 font-body text-body-sm text-on-surface-variant">
                  {s.whatYouDo.map((line, i) => (
                    <li key={i} className="leading-relaxed">
                      {line}
                    </li>
                  ))}
                </ol>

                {s.youType && (
                  <div className="flex flex-col gap-1.5">
                    <span className="font-mono text-mono-sm text-on-surface-variant uppercase tracking-wider">
                      What You Type in IDE Chat
                    </span>
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm p-3 rounded-sm bg-surface border border-outline">
                      <p className="font-mono text-mono-sm text-on-surface break-words">&quot;{s.youType}&quot;</p>
                      <CopyButton text={s.youType} />
                    </div>
                  </div>
                )}

                {s.cliCommand && (
                  <div className="flex flex-col gap-1.5">
                    <span className="font-mono text-mono-sm text-on-surface-variant uppercase tracking-wider">
                      CLI Command Under the Hood
                    </span>
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm p-3 rounded-sm bg-surface border border-outline">
                      <code className="font-mono text-mono-sm text-accent break-all">{s.cliCommand}</code>
                      <CopyButton text={s.cliCommand} />
                    </div>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <span className="font-mono text-mono-sm text-on-surface-variant">Artifacts:</span>
                  {s.outputFiles.map((f) => (
                    <code
                      key={f}
                      className="px-2 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface"
                    >
                      {f}
                    </code>
                  ))}
                </div>
              </div>
            </article>
          ))}
        </div>

        {/* Bottom CTA */}
        <div className="mt-12 p-gutter-lg rounded-md bg-surface-container border border-outline flex flex-col sm:flex-row items-start sm:items-center justify-between gap-gutter-md">
          <div>
            <h2 className="font-title text-title-lg text-on-surface mb-1">Need exact CLI flags &amp; JSON schemas?</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Inspect every v1.1.27.12.26 command, JSON output envelope, and deterministic exit code.
            </p>
          </div>
          <Link
            href="/api-reference"
            className="inline-flex items-center justify-center px-gutter-lg py-2.5 rounded bg-primary text-on-primary font-label text-label-lg border border-primary hover:bg-primary-container transition-colors shrink-0"
          >
            Open API &amp; CLI Reference →
          </Link>
        </div>
      </div>
    </section>
  );
}
