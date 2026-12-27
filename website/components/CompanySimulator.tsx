"use client";

import { useState } from "react";

interface SimLine {
  role: string;
  badge: string;
  tone: "user" | "system" | "dept" | "warn" | "pass";
  text: string;
}

interface Scenario {
  id: string;
  tab: string;
  subtitle: string;
  metric: string;
  lines: SimLine[];
}

const SCENARIOS: Scenario[] = [
  {
    id: "dreamer-bargainer",
    tab: "01. Dreamer vs. Bargainer",
    subtitle: "Planning expands your vision in Browser Chat 1. Resourcing bargains feasibility in Browser Chat 2.",
    metric: "0 IDE Tokens Burned · DLP Scrubbed",
    lines: [
      { role: "YOU", badge: "IDE SIDEBAR", tone: "user", text: "I want to build an artificial sun for clean city power." },
      { role: "HOLOCUBE", badge: "DLP FIREWALL", tone: "system", text: "0 secrets leaked. Generated .holocube/prompts/planning-mega-prompt.md → Paste into ChatGPT / Gemini / Grok / DeepSeek." },
      { role: "PLANNING", badge: "OPEN-MINDED DREAMER", tone: "dept", text: "Let's architect the full ISO/IEEE 29148 vision—target output, safety containment, operator UX, FR-01..FR-12, and MoSCoW scope." },
      { role: "RESOURCING", badge: "SKEPTICAL BARGAINER (NEW CHAT + PRD.md)", tone: "warn", text: "TELOS Audit: Fusion reactor = $10B+ & 15 yrs. Counter-offer → Option A: Full Fusion ($10B) | Option B (80/20 MVP): Solar-concentrator microgrid ($40k) | Option C: Physics simulator first. Pick one to lock SRS.md." },
    ],
  },
  {
    id: "paranoid-qa",
    tab: "02. Paranoid QA Gate 0",
    subtitle: "QA trusts nobody—not Dev, not you, not the emulator. Checks the environment BEFORE blaming code.",
    metric: "Environment Fault Caught in 12s",
    lines: [
      { role: "YOU", badge: "BUG REPORT", tone: "user", text: "My music player has no sound! Fix the audio engine code." },
      { role: "QA GATE 0", badge: "FAULT ISOLATION", tone: "warn", text: "HOLD. Unit tests pass (exit 0) and PCM buffer is streaming. Where are you running the app? Android Emulator audio sink is disconnected." },
      { role: "QA GATE 0", badge: "CROSS-ENV CHECK", tone: "system", text: "Tested on physical device + verified /watch screen recording frames → Audio plays cleanly. Verdict: ENVIRONMENT_FAULT (0 lines of working code broken)." },
      { role: "STRIX QA", badge: "COUNTEREVIDENCE JUDGE", tone: "pass", text: "Security red-team: 2 theoretical static alerts REJECTED (no PoC). 1 real path-traversal PoC CONFIRMED → sent to Dev." },
    ],
  },
  {
    id: "graph-docs-goldfish",
    tab: "03. Graphify + Context7 + Goldfish",
    subtitle: "Zero blind grepping, zero 2023 API hallucinations, zero self-grading bias.",
    metric: "~10x Fewer Context Tokens",
    lines: [
      { role: "PRIME", badge: "SESSION BOOT", tone: "system", text: "graph_available=true (graphify-out/GRAPH_REPORT.md) · 3 ready Beads tasks · bundled context7 MCP ready." },
      { role: "CODING BEE", badge: "CONTEXT7 MCP", tone: "dept", text: "resolve-library-id('next.js') → query-docs('/vercel/next.js', version='15.5') → exact App Router signature fetched before writing line 1." },
      { role: "QUEEN BEE", badge: "RUFLO / WORKTREES", tone: "dept", text: "Graphify callers verified → 3 disjoint file-ownership slices dispatched in parallel under Red/Green TDD." },
      { role: "CODE GOLDFISH", badge: "ZERO CHAT HISTORY", tone: "pass", text: "Fresh reviewer audited git diff + design.md only: caught 1 edge-case race condition at src/audio/queue.ts:84 before QA." },
    ],
  },
  {
    id: "override",
    tab: "04. 10-Min Emergency Override",
    subtitle: "Hackathon deadline or urgent last-minute add-on? Drop all SDLC ceremony instantly.",
    metric: "Zero Ceremony · Raw IDE Speed",
    lines: [
      { role: "YOU", badge: "URGENT", tone: "user", text: "Emergency override: 10 minutes left in the hackathon, add a keyboard shortcut for play/pause right now." },
      { role: "OVERRIDE", badge: "CEREMONY DISABLED", tone: "pass", text: "Skipping Planning, Resourcing, Stitch, OpenSpec, and Beads backlog. Switching to direct raw IDE execution." },
      { role: "OVERRIDE", badge: "SHIPPED", tone: "pass", text: "Patched src/components/PlayerBar.tsx (+14 lines), verified build exit 0. Done in 1 turn." },
    ],
  },
];

const TONE_STYLES: Record<SimLine["tone"], string> = {
  user: "border-outline-variant bg-surface-container-high text-on-surface",
  system: "border-outline bg-surface text-on-surface-variant",
  dept: "border-accent/40 bg-surface text-on-surface",
  warn: "border-error/40 bg-error-container/30 text-on-surface",
  pass: "border-success/40 bg-success-container/30 text-on-surface",
};

const BADGE_STYLES: Record<SimLine["tone"], string> = {
  user: "text-on-surface",
  system: "text-on-surface-variant",
  dept: "text-accent",
  warn: "text-error",
  pass: "text-success",
};

export function CompanySimulator() {
  const [activeId, setActiveId] = useState(SCENARIOS[0].id);
  const active = SCENARIOS.find((s) => s.id === activeId) ?? SCENARIOS[0];

  return (
    <div className="w-full rounded-md bg-surface-container border border-outline overflow-hidden">
      {/* Top Bar */}
      <div className="px-4 py-3 border-b border-outline bg-surface-container-low flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {SCENARIOS.map((s) => {
            const isSelected = s.id === active.id;
            return (
              <button
                key={s.id}
                type="button"
                onClick={() => setActiveId(s.id)}
                className={`px-3 py-1.5 rounded-sm font-mono text-mono-sm border transition-colors ${
                  isSelected
                    ? "bg-primary text-on-primary border-primary font-semibold"
                    : "bg-surface text-on-surface-variant border-outline hover:text-on-surface hover:border-outline-variant"
                }`}
              >
                {s.tab}
              </button>
            );
          })}
        </div>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-sm bg-success-container border border-success/40 font-mono text-mono-sm text-on-success-container">
          <span className="w-1.5 h-1.5 rounded-full bg-success" aria-hidden="true" />
          {active.metric}
        </span>
      </div>

      {/* Body */}
      <div className="p-5 md:p-6 flex flex-col gap-4">
        <p className="font-body text-body-sm text-on-surface-variant">{active.subtitle}</p>
        <div className="flex flex-col gap-2.5">
          {active.lines.map((line, idx) => (
            <div key={idx} className={`p-3.5 rounded border ${TONE_STYLES[line.tone]} flex flex-col gap-1.5`}>
              <div className="flex flex-wrap items-center gap-2 font-mono text-mono-sm">
                <span className="font-semibold text-on-surface">{line.role}</span>
                <span className="text-outline-variant">/</span>
                <span className={BADGE_STYLES[line.tone]}>{line.badge}</span>
              </div>
              <p className="font-mono text-mono-sm leading-relaxed text-on-surface/90">{line.text}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
