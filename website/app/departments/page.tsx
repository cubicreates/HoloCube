import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Departments & 14 Capabilities — Holocube v1.2.27.12.26",
  description:
    "Inside Holocube v1.2.27.12.26: all 8 MNC software departments and all 14 unified capabilities orchestrated behind one zero-dependency plugin.",
};

const CAPABILITIES = [
  { id: "ui_ux_pro_max", name: "UI UX Pro Max", dept: "Design", tier: "Built-In Stdlib", desc: "Offline BM25 design-system engine (194 industry rules, 80 styles, 194 palettes, 23 stacks) feeding Stitch." },
  { id: "stitch", name: "Google Stitch MCP", dept: "Design", tier: "MCP + Prompt Fallback", desc: "Generates real visual screens & variants via StitchMCP, or a DLP-scrubbed stitch.com Mega Prompt." },
  { id: "ruflo", name: "Ruflo Swarm", dept: "Design & Coding", tier: "CLI + Native Subagents", desc: "Queen-Bee / Worker-Bee parallel execution with disjoint file ownership and Git worktree fallback." },
  { id: "beads_task_memory", name: "Beads Task DAG & Memory", dept: "Coding", tier: "Built-In Stdlib", desc: "Single source of truth dependency graph (`prime`, `ready`, atomic `claim`, `compact`) + `remember`/`recall`." },
  { id: "elephant_goldfish_model", name: "Elephant-Goldfish Model", dept: "Design & Coding", tier: "Built-In (9 Personas)", desc: "Fresh zero-history subagents reviewing specs and `git diff` with mandatory `file:line` citations." },
  { id: "openspec", name: "OpenSpec Delta Bundles", dept: "Design & Brownfield", tier: "Built-In Convention", desc: "Compact `.holocube/changes/<slug>/` (`proposal`, `specs`, `design`, `tasks`) built for brownfield codebases." },
  { id: "graphify_knowledge_graph", name: "Graphify AST Graph", dept: "Design, Coding & QA", tier: "CLI + OpenSpec Fallback", desc: "Tree-sitter AST knowledge graph (`GRAPH_REPORT.md`, God Nodes, callers, blast radius) saving ~10x tokens." },
  { id: "context7_live_docs", name: "Context7 Live Docs", dept: "Coding & Maintenance", tier: "Bundled MCP + CLI", desc: "Zero-config bundled MCP server (`https://mcp.context7.com/mcp`) fetching exact library docs by version." },
  { id: "strix_security_qa", name: "Strix Security QA", dept: "QA", tier: "Built-In (8 Playbooks)", desc: "Sidebar-powered offensive red-teaming (IDOR, BFLA, SQLi, SSRF, XSS) + PoC Counterevidence Judge." },
  { id: "agent_browser", name: "Agent-Browser E2E", dept: "QA", tier: "CLI + Native Browser", desc: "Token-light accessibility-tree browser CLI (`snapshot -i`, `click @e1`, `console`, `a11y`)." },
  { id: "claude_video_watch", name: "Video Evidence (/watch)", dept: "QA & Planning", tier: "CLI + Native Video", desc: "Extracts timestamped frames & transcripts from bug screen recordings and competitor demo videos." },
  { id: "agent_reach", name: "Agent-Reach Research", dept: "Planning & Resourcing", tier: "CLI + Web Search", desc: "Read-only multi-platform web context (GitHub, YouTube, Reddit, X) for product & feasibility recon." },
  { id: "dlp_secrets_guard", name: "5-Layer DLP Firewall", dept: "All Outbound", tier: "Built-In Stdlib", desc: "Deterministically redacts PEM keys, AWS/GitHub/API tokens, JWTs, and URI passwords before prompts leave disk." },
  { id: "git_vcs", name: "Git Native VCS", dept: "Coding, QA & Deploy", tier: "System Tool", desc: "Isolated worktrees for parallel bees, `git status --porcelain` read-only QA proof, and annotated release tags." },
];

export default function DepartmentsPage() {
  return (
    <section className="py-14 md:py-20 px-gutter-md md:px-page-margin">
      <div className="mx-auto" style={{ maxWidth: "1360px" }}>
        <div className="flex flex-col gap-3 mb-12">
          <div className="flex items-center gap-2 font-mono text-mono-sm text-on-surface-variant">
            <Link href="/" className="hover:text-accent">← Overview</Link>
            <span>/</span>
            <span className="text-accent">Departments &amp; Capabilities</span>
          </div>
          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Inside the Virtual Engineering Company
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Every capability in Holocube `v1.2.27.12.26` is exposed through a single plugin and probed via{" "}
            <code className="font-mono text-mono-sm text-accent">holocube doctor</code>—with automatic zero-friction fallbacks so nothing ever breaks on Day 1.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-12">
          {CAPABILITIES.map((cap, idx) => (
            <article
              key={cap.id}
              className="p-5 rounded-md bg-surface-container border border-outline flex flex-col justify-between gap-3"
            >
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-mono-sm text-accent">#{String(idx + 1).padStart(2, "0")}</span>
                  <span className="px-2 py-0.5 rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                    {cap.tier}
                  </span>
                </div>
                <h2 className="font-title text-title-lg text-on-surface">{cap.name}</h2>
                <p className="font-body text-body-sm text-on-surface-variant">{cap.desc}</p>
              </div>
              <div className="pt-2 border-t border-outline flex items-center justify-between font-mono text-mono-sm">
                <span className="text-on-surface-variant">{cap.dept}</span>
                <span className="text-success">{cap.id}</span>
              </div>
            </article>
          ))}
        </div>

        <div className="p-6 rounded-md bg-surface-container border border-outline flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h2 className="font-title text-title-lg text-on-surface">Ready to see all 8 departments in action?</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Walk through the exact line-by-line flow from raw idea to shipped production release.
            </p>
          </div>
          <Link
            href="/tutorial"
            className="inline-flex items-center justify-center px-5 py-2.5 rounded bg-primary text-on-primary font-label text-label-lg font-semibold hover:bg-primary-container transition-colors shrink-0"
          >
            Open Line-by-Line Tutorial →
          </Link>
        </div>
      </div>
    </section>
  );
}
