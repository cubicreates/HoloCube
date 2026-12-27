"use client";

import { useState } from "react";

interface DeptNode {
  id: string;
  num: string;
  name: string;
  persona: string;
  surface: string;
  tools: string;
  outputs: string;
  detail: string;
}

const DEPARTMENTS: DeptNode[] = [
  {
    id: "planning",
    num: "01",
    name: "Planning",
    persona: "Open-Minded Dreamer",
    surface: "Browser Chat 1 (or Air-Gap Subagent)",
    tools: "ISO/IEEE 29148 · DLP Firewall · Agent-Reach",
    outputs: ".holocube/docs/PRD.md",
    detail: "Expands bold ideas without premature cynicism, elicits personas, FR-xx/NFR-xx, and MoSCoW scope at 0 IDE tokens.",
  },
  {
    id: "resourcing",
    num: "02",
    name: "Resourcing",
    persona: "Skeptical MNC Bargainer",
    surface: "NEW Browser Chat 2 + PRD.md",
    tools: "TELOS Feasibility · FMEA · Options A/B/C",
    outputs: "FEASIBILITY.md + SRS.md",
    detail: "Stress-tests cost, physics, APIs, and timelines. Never says lazy 'no'—bargains Options A, B (80/20 MVP), and C until locked.",
  },
  {
    id: "design",
    num: "03",
    name: "Design",
    persona: "Queen Bee + 3 Worker Bees",
    surface: "IDE Sidebar",
    tools: "UI UX Pro Max · Stitch MCP · OpenSpec · Graphify · EGM",
    outputs: ".holocube/changes/<slug>/design.md",
    detail: "Generates anti-slop tokens, real visual screens via Stitch, compact OpenSpec architecture, and fresh Goldfish spec critique.",
  },
  {
    id: "coding",
    num: "04",
    name: "Coding",
    persona: "Queen Bee + TDD + Code Goldfish",
    surface: "IDE Sidebar",
    tools: "Ruflo · Beads DAG · Context7 MCP · Graphify · Git Worktrees",
    outputs: "Verified code + git diff + closed Beads tasks",
    detail: "Fetches live version-exact docs, dispatches disjoint-file Worker Bees, enforces TDD, and gates QA with zero-history diff reviewers.",
  },
  {
    id: "qa",
    num: "05",
    name: "Paranoid QA",
    persona: "Zero-Trust + Strix Red-Team",
    surface: "IDE Sidebar (Read-Only)",
    tools: "Gate 0 Env Triage · /watch · agent-browser · Strix · Graphify",
    outputs: ".holocube/qa/QA-REPORT.md",
    detail: "Checks environment/emulator before blaming code, verifies SRS E2E, and runs Strix attackers filtered by a PoC Counterevidence Judge.",
  },
  {
    id: "deploy",
    num: "06",
    name: "Deployment",
    persona: "Calm Release Engineers",
    surface: "IDE Sidebar",
    tools: "Real Builds · DLP Scrub · Git Release Tags",
    outputs: ".holocube/docs/RELEASES.md",
    detail: "Runs real production builds, audits env/secrets, tags clean Git rollback anchors, and requires explicit human sign-off for prod.",
  },
  {
    id: "maintenance",
    num: "07",
    name: "Maintenance",
    persona: "Agile Loop Controller",
    surface: "IDE Sidebar → Loops to 01 Planning",
    tools: "QA Gate 0 · Context7 Upgrade Check · Postmortems",
    outputs: "POSTMORTEMS.md → v2 Planning",
    detail: "Routes live bugs through QA Gate 0, tracks blameless postmortems, and feeds v2 features cleanly back into Planning.",
  },
  {
    id: "override",
    num: "⚡",
    name: "Override",
    persona: "10-Min Hackathon Bypass",
    surface: "Direct Raw IDE",
    tools: "Zero SDLC Ceremony",
    outputs: "Direct Code Edits",
    detail: "Chucks all Planning, Resourcing, OpenSpec, and Beads overhead out the window for hackathons, 10-min MVPs, and urgent add-ons.",
  },
];

export function AgileLoopInteractive() {
  const [selected, setSelected] = useState(DEPARTMENTS[0].id);
  const dept = DEPARTMENTS.find((d) => d.id === selected) ?? DEPARTMENTS[0];

  return (
    <div className="flex flex-col gap-5">
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
        {DEPARTMENTS.map((d) => {
          const isSelected = d.id === dept.id;
          const isOverride = d.id === "override";
          return (
            <button
              key={d.id}
              type="button"
              onClick={() => setSelected(d.id)}
              className={`p-3 rounded text-left border transition-colors flex flex-col gap-1 ${
                isSelected
                  ? isOverride
                    ? "bg-success-container border-success text-on-surface"
                    : "bg-surface-container-high border-accent text-on-surface"
                  : "bg-surface-container border-outline text-on-surface-variant hover:border-outline-variant hover:text-on-surface"
              }`}
            >
              <span className={`font-mono text-mono-sm ${isOverride ? "text-success" : "text-accent"}`}>{d.num}</span>
              <span className="font-title text-title-md text-on-surface truncate">{d.name}</span>
            </button>
          );
        })}
      </div>

      <div className="p-5 rounded-md bg-surface-container border border-outline grid grid-cols-1 md:grid-cols-12 gap-5">
        <div className="md:col-span-7 flex flex-col gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-mono-sm text-accent">DEPT {dept.num}</span>
            <h3 className="font-headline text-headline-sm text-on-surface">{dept.name}</h3>
            <span className="px-2 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
              {dept.persona}
            </span>
          </div>
          <p className="font-body text-body-md text-on-surface-variant">{dept.detail}</p>
        </div>
        <div className="md:col-span-5 flex flex-col gap-2 font-mono text-mono-sm border-t md:border-t-0 md:border-l border-outline pt-4 md:pt-0 md:pl-5">
          <div>
            <span className="text-on-surface-variant">Surface: </span>
            <span className="text-on-surface">{dept.surface}</span>
          </div>
          <div>
            <span className="text-on-surface-variant">Powered by: </span>
            <span className="text-accent">{dept.tools}</span>
          </div>
          <div>
            <span className="text-on-surface-variant">Artifacts: </span>
            <span className="text-success">{dept.outputs}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
