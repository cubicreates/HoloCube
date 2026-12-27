"use client";

import { useMemo, useState } from "react";
import { CopyButton } from "./CopyButton";

interface CommandDoc {
  command: string;
  department: string;
  category: string;
  mutates: boolean;
  description: string;
  example: string;
}

const CATEGORIES = [
  "All",
  "Workspace & Diagnostics",
  "Mega Prompts & DLP",
  "UI/UX Design Engine",
  "Beads Task DAG & Memory",
];

const COMMANDS: CommandDoc[] = [
  {
    command: "init",
    department: "Core",
    category: "Workspace & Diagnostics",
    mutates: true,
    description:
      "Initializes `.holocube/` workspace metadata (`project.json`) and standard SDLC subdirectories (`docs/`, `prompts/`, `changes/`, `tasks/`, `memory/`, `qa/`). Supports `--mode external` (0-IDE-token browser chats) or `--mode enterprise` (air-gapped local subagents).",
    example: 'py -3 -m core.tools.holocube_cli init --project-dir . --name "MyApp" --mode external',
  },
  {
    command: "prime",
    department: "All",
    category: "Workspace & Diagnostics",
    mutates: false,
    description:
      "Returns a compact session-start snapshot (project identity, privacy mode, ready tasks, durable memories, and `.holocube/docs/*.md` inventory) to protect IDE context windows.",
    example: "py -3 -m core.tools.holocube_cli --json prime --project-dir .",
  },
  {
    command: "doctor",
    department: "Capability Broker",
    category: "Workspace & Diagnostics",
    mutates: false,
    description:
      "Unified One-Plugin Capability Broker. Probes all 14 integrated capabilities (`ui_ux_pro_max`, `stitch`, `ruflo`, `beads_task_memory`, `elephant_goldfish_model`, `openspec`, `strix_security_qa`, `agent_browser`, `claude_video_watch`, `agent_reach`, `graphify_knowledge_graph`, `context7_live_docs`, `dlp_secrets_guard`, `git_vcs`) and reports active primary + automatic fallback paths.",
    example: "py -3 -m core.tools.holocube_cli --json doctor --project-dir .",
  },
  {
    command: "update",
    department: "Core",
    category: "Workspace & Diagnostics",
    mutates: true,
    description:
      "Checks GitHub for newer Holocube releases (`--check`, 24h local cache, skipped in `--mode enterprise` air-gap mode) and applies updates in 1 command (`--apply`) via `agy plugin install github:cubicreates/HoloCube` or `git pull --ff-only`.",
    example: "py -3 -m core.tools.holocube_cli --json update --check",
  },
  {
    command: "prompt generate",
    department: "Planning / Resourcing / Design",
    category: "Mega Prompts & DLP",
    mutates: true,
    description:
      "Generates a DLP-scrubbed outbound Mega Prompt (`--dept planning | resourcing | stitch`) saved to `.holocube/prompts/<dept>-mega-prompt.md`. Auto-attaches `.holocube/docs/PRD.md` for Resourcing and injects enterprise air-gap notices when `--mode enterprise` is active.",
    example:
      'py -3 -m core.tools.holocube_cli prompt generate --project-dir . --dept planning --idea "Offline hi-fi music player"',
  },
  {
    command: "prompt scrub",
    department: "DLP Firewall",
    category: "Mega Prompts & DLP",
    mutates: false,
    description:
      "Runs Holocube's deterministic 5-layer secret firewall (`secrets_guard.py`) over any file to detect PEM private keys, AWS/GitHub/Google/Slack/OpenAI tokens, JWTs, URI passwords, and secret key-value fields.",
    example: "py -3 -m core.tools.holocube_cli --json prompt scrub --file .env.example",
  },
  {
    command: "design system",
    department: "Design",
    category: "UI/UX Design Engine",
    mutates: false,
    description:
      "Offline pure-Python BM25 anti-slop UI/UX design-system generator (194 industry rules, 80 UI styles, 194 palettes, 74 typography pairings, 23 framework stacks). Feeds structured design tokens directly into Stitch MCP or `stitch.com`.",
    example: 'py -3 -m core.tools.holocube_cli design system "minimalist dark audio studio" --stack nextjs',
  },
  {
    command: "design stacks",
    department: "Design",
    category: "UI/UX Design Engine",
    mutates: false,
    description: "Lists all 23 supported UI framework stacks bundled in the offline BM25 design engine.",
    example: "py -3 -m core.tools.holocube_cli --json design stacks",
  },
  {
    command: "backlog create",
    department: "Coding",
    category: "Beads Task DAG & Memory",
    mutates: true,
    description:
      "Creates a Beads-style task with a collision-free hash ID (`hc-xxxx`), priority (`0`–`3`), optional `--parent`, and `--depends-on` edges with automatic cycle detection.",
    example:
      'py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Build audio engine" --priority 0',
  },
  {
    command: "backlog ready / claim / close",
    department: "Coding",
    category: "Beads Task DAG & Memory",
    mutates: true,
    description:
      "Lists only unblocked tasks (`ready`), atomically claims a task for a Ruflo/subagent Worker Bee (`claim`), and closes completed work (`close`) to unblock downstream tasks automatically.",
    example:
      "py -3 -m core.tools.holocube_cli backlog claim --project-dir . --task-id hc-a1b2 --owner ruflo-bee-1",
  },
  {
    command: "backlog list / compact",
    department: "Coding",
    category: "Beads Task DAG & Memory",
    mutates: true,
    description:
      "Inspects active/closed tasks (`list --include-closed`) and semantically compacts closed tasks into a lightweight archive (`compact`) to keep `prime` context razor-thin.",
    example: "py -3 -m core.tools.holocube_cli backlog compact --project-dir .",
  },
  {
    command: "remember / recall",
    department: "Coding & Design",
    category: "Beads Task DAG & Memory",
    mutates: true,
    description:
      "Stores (`remember`) and retrieves (`recall`) durable technical facts across sessions, automatically surfaced during `holocube prime`.",
    example:
      'py -3 -m core.tools.holocube_cli remember --project-dir . --key audio-backend --note "Use WASAPI on Windows"',
  },
];

const EXIT_CODES = [
  { code: "0", name: "EXIT_OK", meaning: "Command completed and passed runtime verification." },
  { code: "10", name: "EXIT_VALIDATION_FAILED", meaning: "Invalid argument, duplicate JSON key, or missing required field." },
  { code: "20", name: "EXIT_CONFLICT_OR_DIVERGENCE", meaning: "Dependency cycle or already-claimed task conflict." },
  { code: "30", name: "EXIT_PRECONDITION_BLOCKED", meaning: "Workspace not initialized, missing template, or blocked dependency." },
  { code: "40", name: "EXIT_SANDBOX_OR_PERMISSION_BLOCKED", meaning: "Path-traversal attempt outside workspace boundary." },
  { code: "50", name: "EXIT_LOCK_CONTENTION_OR_UNCERTAIN", meaning: "Concurrent file-lock contention." },
  { code: "90", name: "EXIT_INTERNAL_IO_ERROR", meaning: "Unexpected internal I/O failure (fails closed)." },
];

const JSON_ENVELOPE_SAMPLE = `{
  "cli_output_schema": "1.0",
  "command": "doctor",
  "ok": true,
  "exit_code": 0,
  "runtime_used": "python-3.13.5",
  "timestamp_utc": "2026-12-27T00:15:00Z",
  "outcome": {
    "execution_outcome": "COMPLETED",
    "verification_level": "VERIFIED_RUNTIME",
    "certification_status": "NOT_APPLICABLE"
  },
  "data": { "capabilities": ["..."] },
  "error": null
}`;

export function ApiReferenceClient() {
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return COMMANDS.filter((c) => {
      if (category !== "All" && c.category !== category) return false;
      if (!q) return true;
      return (
        c.command.toLowerCase().includes(q) ||
        c.description.toLowerCase().includes(q) ||
        c.department.toLowerCase().includes(q)
      );
    });
  }, [category, query]);

  return (
    <div className="flex flex-col gap-12">
      {/* Filter Controls */}
      <div className="flex flex-col gap-gutter-md">
        <div className="flex flex-wrap gap-gutter-sm">
          {CATEGORIES.map((cat) => {
            const active = cat === category;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`px-3.5 py-2 rounded-sm font-label text-label-md border transition-colors ${
                  active
                    ? "bg-primary text-on-primary border-primary"
                    : "bg-surface-container text-on-surface-variant border-outline hover:text-on-surface hover:border-outline-variant"
                }`}
              >
                {cat}
              </button>
            );
          })}
        </div>

        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter commands (e.g. doctor, prompt, design, backlog, scrub)..."
          aria-label="Filter CLI commands"
          className="w-full px-4 py-2.5 rounded bg-surface-container border border-outline text-on-surface placeholder:text-on-surface-variant font-mono text-mono-sm focus:outline-none focus:ring-2 focus:ring-accent"
        />
      </div>

      {/* Command Cards */}
      <div className="flex flex-col gap-gutter-md">
        {filtered.map((c) => (
          <article
            key={c.command}
            className="p-gutter-lg rounded-md bg-surface-container border border-outline flex flex-col gap-gutter-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
              <div className="flex flex-wrap items-center gap-gutter-sm">
                <code className="font-mono text-title-md text-accent font-semibold">holocube {c.command}</code>
                <span className="px-2 py-0.5 rounded-full bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                  {c.department}
                </span>
              </div>
              <span
                className={`px-2.5 py-0.5 rounded-full font-mono text-mono-sm border ${
                  c.mutates
                    ? "bg-surface border-outline-variant text-on-surface-variant"
                    : "bg-success-container border-success/40 text-on-success-container"
                }`}
              >
                {c.mutates ? "Mutates Workspace" : "Read-Only"}
              </span>
            </div>

            <p className="font-body text-body-md text-on-surface-variant">{c.description}</p>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm p-3 rounded-sm bg-surface border border-outline mt-1">
              <code className="font-mono text-mono-sm text-on-surface break-all">{c.example}</code>
              <CopyButton text={c.example} />
            </div>
          </article>
        ))}

        {filtered.length === 0 && (
          <div className="p-gutter-lg rounded-md bg-surface-container border border-outline text-center font-body text-body-md text-on-surface-variant">
            No commands match &quot;{query}&quot;.
          </div>
        )}
      </div>

      {/* JSON Output Envelope */}
      <div className="flex flex-col gap-gutter-md">
        <h2 className="font-headline text-headline-sm text-on-surface">Deterministic JSON Envelope (`--json`)</h2>
        <div className="p-gutter-lg rounded-md bg-surface-container border border-outline overflow-x-auto">
          <pre className="font-mono text-mono-sm text-on-surface-variant leading-relaxed">{JSON_ENVELOPE_SAMPLE}</pre>
        </div>
      </div>

      {/* Exit Codes */}
      <div className="flex flex-col gap-gutter-md">
        <h2 className="font-headline text-headline-sm text-on-surface">Deterministic Exit Codes</h2>
        <div className="rounded-md bg-surface-container border border-outline overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-outline bg-surface-container-low">
                <th className="px-4 py-3 font-mono text-mono-sm text-on-surface">Code</th>
                <th className="px-4 py-3 font-mono text-mono-sm text-on-surface">Constant</th>
                <th className="px-4 py-3 font-label text-label-md text-on-surface">Meaning</th>
              </tr>
            </thead>
            <tbody>
              {EXIT_CODES.map((ec) => (
                <tr key={ec.code} className="border-b border-outline last:border-b-0">
                  <td className="px-4 py-3 font-mono text-mono-sm text-accent">{ec.code}</td>
                  <td className="px-4 py-3 font-mono text-mono-sm text-on-surface">{ec.name}</td>
                  <td className="px-4 py-3 font-body text-body-sm text-on-surface-variant">{ec.meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
