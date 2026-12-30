import type { Metadata } from "next";
import Link from "next/link";
import { CopyButton } from "@/components/CopyButton";

export const metadata: Metadata = {
  title: "Line-by-Line Tutorial — Holocube v1.3.27.12.26",
  description:
    "Step-by-step, line-by-line engineering walkthrough of Holocube v1.3.27.12.26: Init, Dreamer Planning, Skeptic Resourcing, Queen-Bee Design & Coding, Paranoid QA + Strix, Deploy, Maintenance, and 10-Min Override.",
};

interface TutorialStep {
  id: string;
  step: string;
  shortTitle: string;
  department: string;
  surface: string;
  summary: string;
  whatYouDo: string[];
  youType?: string;
  cliCommand?: string;
  expectedOutput: string;
  outputFiles: string[];
}

const STEPS: TutorialStep[] = [
  {
    id: "step-01",
    step: "01",
    shortTitle: "Init & Doctor",
    department: "Initialize & Capability Broker Check",
    surface: "IDE Sidebar / Terminal",
    summary:
      "Boot `.holocube/` (OS-hidden internals) + visible `holocube/` (auto-.gitignored deliverables) in `external` or `enterprise` mode, and inspect all 14 capabilities.",
    whatYouDo: [
      "Open your target project folder (outside the Holocube source repo) in Antigravity, Claude Code, or Codex.",
      "Initialize the clean two-folder layout and run `doctor` to confirm all 14 capabilities (including Graphify & bundled Context7 MCP).",
    ],
    cliCommand:
      'holocube init --project-dir . --name "MyMusicPlayer" --mode external && holocube doctor --project-dir .',
    expectedOutput: 'doctor: ok · capabilities=14 (ui_ux_pro_max=READY, context7=READY_VIA_BUNDLED_MCP, dlp=READY)',
    outputFiles: [".holocube/project.json (hidden)", "holocube/ (visible, .gitignored)"],
  },
  {
    id: "step-02",
    step: "02",
    shortTitle: "Planning (Dreamer)",
    department: "Planning Department — Open-Minded MNC Ideation",
    surface: "IDE → Browser Chat 1 → IDE",
    summary:
      "Planning expands your boldest vision using ISO/IEC/IEEE 29148 without burning IDE tokens or shooting down ideas prematurely.",
    whatYouDo: [
      "Tell your IDE sidebar your idea. Holocube runs the DLP secret firewall and writes `.holocube/prompts/planning-mega-prompt.md`.",
      "Paste it into ChatGPT, Gemini, Grok, or DeepSeek and ideate in focused 3–5 question clusters.",
      "Type `FINALIZE HANDOVER` → copy the `# HOLOCUBE PLANNING HANDOVER — PRD` Markdown block → paste back into your IDE sidebar.",
    ],
    youType: "I have a project idea: an offline hi-fi music player. Start Planning and give me my Planning Mega Prompt.",
    cliCommand: 'holocube prompt generate --project-dir . --dept planning --idea "Offline hi-fi music player"',
    expectedOutput: 'prompt generate: ok · copied_to_clipboard=true · dlp_clean=true',
    outputFiles: [".holocube/prompts/planning-mega-prompt.md", "holocube/PRD.md"],
  },
  {
    id: "step-03",
    step: "03",
    shortTitle: "Resourcing (Skeptic)",
    department: "Resourcing Department — Skeptical MNC Bargainer",
    surface: "IDE → NEW Browser Chat 2 + PRD.md → IDE",
    summary:
      "Opens in a BRAND NEW unbiased chat, auto-attaches `PRD.md`, runs TELOS + FMEA feasibility, and bargains Options A (Full Vision), B (80/20 MVP), and C (Alternative Stack).",
    whatYouDo: [
      "Holocube auto-generates `.holocube/prompts/resourcing-mega-prompt.md` with `.holocube/docs/PRD.md` listed as attachment.",
      "Open a NEW browser chat, attach `PRD.md`, paste the prompt, and negotiate until you lock v1 scope and complexity (`Mini` | `Medium` | `Mega`).",
      "Type `FINALIZE HANDOVER` → paste the `# HOLOCUBE RESOURCING HANDOVER — FEASIBILITY & SRS` block back into your IDE.",
    ],
    youType: "Here is the Planning Handover. Save PRD.md and generate my Resourcing Mega Prompt.",
    cliCommand: "holocube prompt generate --project-dir . --dept resourcing",
    expectedOutput: 'prompt generate: ok · copied_to_clipboard=true · attachments=["holocube/PRD.md"]',
    outputFiles: [".holocube/prompts/resourcing-mega-prompt.md", "holocube/FEASIBILITY.md", "holocube/SRS.md"],
  },
  {
    id: "step-04",
    step: "04",
    shortTitle: "Queen-Bee Design",
    department: "Design Department — UI UX Pro Max + Stitch + OpenSpec + EGM",
    surface: "IDE Sidebar (Multi-Agent)",
    summary:
      "Design Head (Queen Bee) dispatches 3 parallel Worker Bees: anti-slop UI tokens + Stitch visual screens, OpenSpec architecture (+ Graphify God Nodes), and fresh Goldfish spec critique.",
    whatYouDo: [
      "Bee 1 runs offline BM25 `design system` → feeds tokens directly into `StitchMCP` (or generates `stitch-mega-prompt.md` for `stitch.com`).",
      "Bee 2 writes `.holocube/changes/<slug>/` (`proposal.md`, `specs/`, `design.md`, `tasks.md`).",
      "Bee 3 spawns fresh zero-history Goldfish reviewers to flag Blockers/Majors with citations before coding starts.",
    ],
    cliCommand: 'holocube design system "minimalist dark audio studio player" --stack flutter',
    expectedOutput: "design system: ok · 194 rules queried · palette + typography + Flutter guidelines emitted (<0.1s)",
    outputFiles: [".holocube/changes/<slug>/design.md", ".holocube/changes/<slug>/tasks.md"],
  },
  {
    id: "step-05",
    step: "05",
    shortTitle: "Queen-Bee Coding",
    department: "Coding Department — Ruflo + Beads + Context7 + Graphify + Code Goldfish",
    surface: "IDE Sidebar (Multi-Agent)",
    summary:
      "Boots lean with `prime`, fetches live library docs via bundled Context7 MCP, carves disjoint Worker-Bee slices via Graphify + Beads, enforces TDD, and gates QA with fresh Code Goldfish.",
    whatYouDo: [
      "Run `prime` (surfaces ready Beads tasks + `GRAPH_REPORT.md` if present).",
      "Fetch exact framework APIs via bundled `context7` MCP (`resolve-library-id` → `query-docs`).",
      "Dispatch disjoint-file Worker Bees via Ruflo (or native subagents in Git worktrees) under Red/Green TDD.",
      "Spawn fresh zero-history Code Goldfish reviewers on `git diff` + `design.md` before handing off to QA.",
    ],
    cliCommand: "holocube prime --project-dir . && holocube backlog ready --project-dir .",
    expectedOutput: "prime: ok · graph_available=true · ready_tasks=3 · durable_memories=2",
    outputFiles: [".holocube/tasks/graph.json", ".holocube/memory/facts.json"],
  },
  {
    id: "step-06",
    step: "06",
    shortTitle: "Paranoid QA + Strix",
    department: "QA Department — Zero-Trust Environment-First + Strix Security",
    surface: "IDE Sidebar (Read-Only)",
    summary:
      "Trusts nobody—runs Gate 0 Environment & Fault Isolation before blaming code, Functional E2E (`agent-browser`), and Strix red-teaming with a PoC Counterevidence Judge.",
    whatYouDo: [
      "Gate 0: Checks runtime target, OS/emulator audio/network/permissions, logs, and `/watch` video frames BEFORE touching working code.",
      "Gate 1: Executes real unit/integration suites + `agent-browser` traced to `SRS.md`.",
      "Gate 2: Parallel Strix attackers + Counterevidence Judge (no working PoC = rejected) + `graphify path` attack tracing.",
      "Gate 3: `git status --porcelain` proves QA never modified `src/`.",
    ],
    youType: "Run zero-trust QA (Gate 0 environment triage, functional E2E, and Strix security red-teaming) on my local app.",
    expectedOutput: "QA-REPORT.md: Gate0=PASS · E2E=PASS · Strix=0 Confirmed Critical/High · src/=UNCHANGED",
    outputFiles: [".holocube/qa/QA-REPORT.md"],
  },
  {
    id: "step-07",
    step: "07",
    shortTitle: "Deployment",
    department: "Deployment Department — Calm, Practical Release Engineering",
    surface: "IDE Sidebar / Terminal",
    summary:
      "Runs the real production build, verifies env/secrets with `prompt scrub`, tags a clean Git rollback point, tests staging, and requires explicit human sign-off for production.",
    whatYouDo: [
      "Verify `.holocube/qa/QA-REPORT.md` is `PASS` and run the real build command.",
      "Scrub config templates, create annotated Git release tag (`git tag -a v1.0.0`), verify live smoke check.",
    ],
    cliCommand: "holocube prompt scrub --file .env.example",
    expectedOutput: "prompt scrub: ok · clean=true · rules_triggered=[]",
    outputFiles: [".holocube/docs/RELEASES.md"],
  },
  {
    id: "step-08",
    step: "08",
    shortTitle: "Maintenance ↺",
    department: "Maintenance Department — Operations & Agile Loop Back to Planning",
    surface: "IDE Sidebar → Loops to Step 02",
    summary:
      "Triages post-launch bugs via QA Gate 0, verifies dependency upgrades via Context7 MCP, logs blameless postmortems, and routes v2 features cleanly back into Planning.",
    whatYouDo: [
      "Route every live bug through QA Gate 0 first, then fix via Beads + TDD.",
      "Route new v2 feature requests straight back to `holocube-planning-handover` to start the next Agile sprint.",
    ],
    expectedOutput: "POSTMORTEMS.md updated · v2 scope routed to Planning Department",
    outputFiles: [".holocube/docs/POSTMORTEMS.md"],
  },
  {
    id: "step-09",
    step: "09",
    shortTitle: "⚡ 10-Min Override",
    department: "Emergency Override — Zero-Ceremony Hackathon / MVP Bypass",
    surface: "Direct Raw IDE Speed",
    summary:
      "10 minutes left in a hackathon or urgent last-minute add-on? Say 'emergency override' to chuck ALL SDLC ceremony out the window and code directly.",
    whatYouDo: [
      "Zero Planning Mega Prompts, zero Resourcing, zero Stitch/OpenSpec ceremony, zero Beads ticket overhead.",
      "Direct senior-engineer edits + quick sanity build check in 1–2 turns.",
    ],
    youType: "Emergency override: skip all SDLC and add a keyboard shortcut for play/pause right now.",
    expectedOutput: "Override active · direct edit applied · build exit 0",
    outputFiles: ["Direct codebase edits — zero Holocube overhead"],
  },
];

export default function TutorialPage() {
  return (
    <section className="py-14 md:py-20 px-gutter-md md:px-page-margin">
      <div className="mx-auto" style={{ maxWidth: "1360px" }}>
        <div className="flex flex-col gap-3 mb-10">
          <div className="flex items-center gap-2 font-mono text-mono-sm text-on-surface-variant">
            <Link href="/" className="hover:text-accent">← Overview</Link>
            <span>/</span>
            <span className="text-accent">Line-by-Line Tutorial</span>
          </div>
          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Line-by-Line: How Holocube v1.3.27.12.26 Works
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Every exact step from raw idea to shipped production release—what you type, what runs under the hood, expected output, and artifacts written at each handoff.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Sticky Left Navigation */}
          <aside className="hidden lg:block lg:col-span-3 sticky top-20 p-4 rounded-md bg-surface-container border border-outline">
            <span className="font-mono text-mono-sm text-on-surface-variant uppercase tracking-wider block mb-3">
              9-Step Pipeline
            </span>
            <nav aria-label="Tutorial steps" className="flex flex-col gap-1">
              {STEPS.map((s) => (
                <a
                  key={s.id}
                  href={`#${s.id}`}
                  className="px-2.5 py-1.5 rounded-sm font-mono text-mono-sm text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high transition-colors flex items-center gap-2"
                >
                  <span className="text-accent">{s.step}</span>
                  <span className="truncate">{s.shortTitle}</span>
                </a>
              ))}
            </nav>
          </aside>

          {/* Main 3-Panel Step Cards */}
          <div className="lg:col-span-9 flex flex-col gap-6">
            {STEPS.map((s) => (
              <article
                key={s.id}
                id={s.id}
                className="scroll-mt-20 rounded-md bg-surface-container border border-outline overflow-hidden"
              >
                <div className="px-5 py-3.5 border-b border-outline bg-surface-container-low flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <span className="font-mono text-mono-md font-semibold text-accent">STEP {s.step}</span>
                    <h2 className="font-title text-title-lg text-on-surface">{s.department}</h2>
                  </div>
                  <span className="px-2.5 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                    {s.surface}
                  </span>
                </div>

                <div className="p-5 flex flex-col gap-4">
                  <p className="font-body text-body-md text-on-surface">{s.summary}</p>

                  <ol className="list-decimal list-inside flex flex-col gap-1.5 font-body text-body-sm text-on-surface-variant">
                    {s.whatYouDo.map((line, i) => (
                      <li key={i} className="leading-relaxed">{line}</li>
                    ))}
                  </ol>

                  {s.youType && (
                    <div className="flex flex-col gap-1">
                      <span className="font-mono text-mono-sm text-on-surface-variant uppercase tracking-wider">
                        1. What You Type in Chat
                      </span>
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-sm bg-surface border border-outline">
                        <p className="font-mono text-mono-sm text-on-surface break-words">&quot;{s.youType}&quot;</p>
                        <CopyButton text={s.youType} />
                      </div>
                    </div>
                  )}

                  {s.cliCommand && (
                    <div className="flex flex-col gap-1">
                      <span className="font-mono text-mono-sm text-on-surface-variant uppercase tracking-wider">
                        2. CLI Command Under the Hood
                      </span>
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-sm bg-surface border border-outline">
                        <code className="font-mono text-mono-sm text-accent break-all">{s.cliCommand}</code>
                        <CopyButton text={s.cliCommand} />
                      </div>
                    </div>
                  )}

                  <div className="p-3 rounded-sm bg-surface-container-low border border-outline flex flex-col gap-1">
                    <span className="font-mono text-mono-sm text-success">Expected Output</span>
                    <code className="font-mono text-mono-sm text-on-surface-variant break-all">{s.expectedOutput}</code>
                  </div>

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
        </div>
      </div>
    </section>
  );
}
