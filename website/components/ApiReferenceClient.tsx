"use client";

import { useMemo, useState } from "react";
import { CopyButton } from "./CopyButton";

interface CommandDoc {
  command: string;
  milestone: string;
  category: string;
  mutates: boolean;
  description: string;
  example: string;
}

const CATEGORIES = [
  "All",
  "Daily Coding & Design",
  "External Handovers & SDLC",
  "Lifecycle & Release",
  "Safety, Recovery & Backups",
];

const COMMANDS: CommandDoc[] = [
  {
    command: "prime",
    milestone: "M11",
    category: "Daily Coding & Design",
    mutates: false,
    description: "Returns a compact session-boot snapshot: project identity, active workflows, OpenSpec changes, ready/claimed backlog tasks, and durable memories.",
    example: "py -3 -m core.tools.holocube_cli --json prime --project-dir .",
  },
  {
    command: "design system",
    milestone: "M11",
    category: "Daily Coding & Design",
    mutates: false,
    description: "Offline pure-Python BM25 anti-slop UI/UX design system generator (194 industry rules, 80 styles, 194 palettes, 74 font pairings, 23 stacks).",
    example: 'py -3 -m core.tools.holocube_cli design system "fintech SaaS dashboard" --stack nextjs',
  },
  {
    command: "design stacks",
    milestone: "M11",
    category: "Daily Coding & Design",
    mutates: false,
    description: "Lists all 23 supported UI framework stacks bundled in the zero-dependency engine.",
    example: "py -3 -m core.tools.holocube_cli --json design stacks",
  },
  {
    command: "backlog",
    milestone: "M11",
    category: "Daily Coding & Design",
    mutates: true,
    description: "Dependency-aware project task DAG with collision-free hash IDs, cycle detection, atomic claiming, and closed-task compaction (create | dep | ready | claim | close | list | compact).",
    example: 'py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Build auth middleware" --priority 0',
  },
  {
    command: "remember / recall",
    milestone: "M11",
    category: "Daily Coding & Design",
    mutates: true,
    description: "Stores and retrieves durable technical facts across coding sessions, automatically injected into `holocube prime`.",
    example: 'py -3 -m core.tools.holocube_cli remember --project-dir . --key auth-cookie --note "Always set HttpOnly and SameSite=Lax"',
  },
  {
    command: "dashboard",
    milestone: "M12",
    category: "Daily Coding & Design",
    mutates: false,
    description: "Zero-dependency, XSS-safe local CEO & QA HTML cockpit (`export` standalone HTML or `serve` strictly on loopback 127.0.0.1).",
    example: "py -3 -m core.tools.holocube_cli dashboard serve --project-dir . --port 8765",
  },
  {
    command: "handover mega-prompt",
    milestone: "M3/M12",
    category: "External Handovers & SDLC",
    mutates: true,
    description: "Generates a self-contained External Chatbot Mega Prompt with department questioning rubric and canonical `holocube_envelope_v1` return template.",
    example: "py -3 -m core.tools.holocube_cli handover mega-prompt --project-dir . --handover-id HO-PLAN-001",
  },
  {
    command: "handover parse-inbound",
    milestone: "M12",
    category: "External Handovers & SDLC",
    mutates: true,
    description: "Extracts and strictly validates a fenced `holocube-envelope` JSON block from a pasted external chatbot reply (blocks cross-project envelopes fail-closed).",
    example: "py -3 -m core.tools.holocube_cli handover parse-inbound --project-dir . --reply-file reply.md",
  },
  {
    command: "workflow",
    milestone: "M8",
    category: "External Handovers & SDLC",
    mutates: true,
    description: "12-state SDLC orchestration engine across all 11 departments (create | route | submit-handover | qa-result | ceo-decision | overview | pause | resume | recover | cancel).",
    example: "py -3 -m core.tools.holocube_cli --json workflow overview --project-dir .",
  },
  {
    command: "dept",
    milestone: "M7",
    category: "External Handovers & SDLC",
    mutates: false,
    description: "Inspect and operate all 11 canonical departments governed by 15-point machine-validated operating contracts (list | inspect | activate | submit-output | status).",
    example: "py -3 -m core.tools.holocube_cli --json dept list",
  },
  {
    command: "env",
    milestone: "M0/M12",
    category: "Lifecycle & Release",
    mutates: false,
    description: "Read-only host probe of Python, Node, Git, PowerShell/POSIX shells, and optional plugins (`agent-reach`, `agent-browser`, `docker`, `uv`).",
    example: "py -3 -m core.tools.holocube_cli --json env",
  },
  {
    command: "install / update / repair / uninstall",
    milestone: "M5/M10",
    category: "Lifecycle & Release",
    mutates: true,
    description: "Staged SHA-256 verified lifecycle manager with automatic rollback and customization quarantine. Default uninstall preserves `company/`, `projects/`, and `backups/`.",
    example: "py -3 -m core.tools.holocube_cli install --source-dir dist/holocube-1.0.25.12.26.zip",
  },
  {
    command: "diag",
    milestone: "M5",
    category: "Lifecycle & Release",
    mutates: false,
    description: "Strictly read-only SHA-256 integrity diagnostic across all four Holocube global zones.",
    example: "py -3 -m core.tools.holocube_cli --json diag",
  },
  {
    command: "release build / verify",
    milestone: "M10",
    category: "Lifecycle & Release",
    mutates: true,
    description: "Builds deterministic ZIP archives + SHA256SUMS and enforces Zip Slip, symlink, secret, and personal-path leak scanning fail-closed.",
    example: "py -3 -m core.tools.holocube_cli --json release build --output-dir dist",
  },
  {
    command: "guard",
    milestone: "M3/M4",
    category: "Safety, Recovery & Backups",
    mutates: false,
    description: "Policy authority gate and read-only QA tree integrity verification (`snapshot-tree`, `verify-tree-unchanged`, `exec-checked`, `check`, `approve`).",
    example: "py -3 -m core.tools.holocube_cli guard verify-tree-unchanged --project-dir .",
  },
  {
    command: "sirrp / recover",
    milestone: "M2",
    category: "Safety, Recovery & Backups",
    mutates: true,
    description: "Crash-safe transactional operation journals (`begin`, `step`, `end`, `reconcile`) and honest workspace recovery (`inspect`, `rollback`, `forward`, `restore`).",
    example: "py -3 -m core.tools.holocube_cli --json sirrp status --project-dir .",
  },
  {
    command: "backup / ledger",
    milestone: "M1",
    category: "Safety, Recovery & Backups",
    mutates: true,
    description: "5-layer secret-sanitized Zone 4 backups with Level 3 restore testing and hash-chained Zone 3 Umbrella Project Ledger.",
    example: "py -3 -m core.tools.holocube_cli backup create --project-dir . --trigger manual",
  },
  {
    command: "deploy / maint / secops",
    milestone: "M9",
    category: "Safety, Recovery & Backups",
    mutates: true,
    description: "Ed25519 CEO-authorized production releases, dormant-by-default Maintenance logbooks, and 10-state defensive SecOps incident governance.",
    example: "py -3 -m core.tools.holocube_cli --json secops status --project-dir .",
  },
];

const EXIT_CODES = [
  { code: "0", name: "SUCCESS", meaning: "Command completed and passed verification." },
  { code: "10", name: "EXIT_VALIDATION_FAILED", meaning: "Schema validation failed, duplicate JSON key, or invalid argument." },
  { code: "20", name: "EXIT_CONFLICT_OR_DIVERGENCE", meaning: "Dependency cycle, already-claimed task, checksum mismatch, or cross-project conflict." },
  { code: "30", name: "EXIT_PRECONDITION_BLOCKED", meaning: "Missing prerequisite, blocked dependency, or unimplemented gate." },
  { code: "40", name: "EXIT_SANDBOX_OR_PERMISSION_BLOCKED", meaning: "Policy guard block, Zip Slip / symlink rejection, secret leak, or non-loopback bind denied." },
  { code: "90", name: "EXIT_INTERNAL_IO_ERROR", meaning: "Unexpected internal I/O failure (fails closed without silent corruption)." },
];

export function ApiReferenceClient() {
  const [category, setCategory] = useState("All");
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return COMMANDS.filter((item) => {
      const catOk = category === "All" || item.category === category;
      if (!catOk) return false;
      if (!q) return true;
      return (
        item.command.toLowerCase().includes(q) ||
        item.description.toLowerCase().includes(q) ||
        item.example.toLowerCase().includes(q) ||
        item.milestone.toLowerCase().includes(q)
      );
    });
  }, [category, query]);

  return (
    <div className="flex flex-col gap-12">
      {/* Search & Category Filter */}
      <div className="flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-gutter-md">
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter commands (e.g. prime, design, backlog, handover, dashboard, secops)..."
            aria-label="Filter CLI commands"
            className="w-full md:max-w-md px-3.5 py-2.5 rounded-sm bg-surface border border-outline text-on-surface placeholder:text-on-surface-variant font-mono text-mono-md focus:outline-none focus:border-accent"
          />
          <span className="font-mono text-mono-sm text-on-surface-variant">
            Showing {filtered.length} of {COMMANDS.length} command groups · Always supports <code className="text-accent">--json</code>
          </span>
        </div>

        <div className="flex flex-wrap gap-gutter-xs">
          {CATEGORIES.map((cat) => {
            const active = category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`px-3 py-1.5 rounded-sm font-label text-label-md border transition-colors duration-state-change ease-state-change ${
                  active
                    ? "bg-surface-container-high text-on-surface border-outline-variant"
                    : "bg-surface text-on-surface-variant border-outline hover:text-on-surface"
                }`}
              >
                {cat}
              </button>
            );
          })}
        </div>
      </div>

      {/* Command Cards */}
      <div className="flex flex-col gap-gutter-md">
        {filtered.map((item) => (
          <article
            key={item.command}
            className="flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline"
          >
            <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
              <div className="flex items-center gap-gutter-sm">
                <code className="font-mono text-title-lg text-accent">{item.command}</code>
                <span className="px-2 py-0.5 rounded-full bg-surface border border-outline font-mono text-mono-sm text-on-surface-variant">
                  {item.milestone}
                </span>
                <span
                  className={`px-2 py-0.5 rounded-full font-mono text-mono-sm border ${
                    item.mutates
                      ? "bg-primary-container/40 border-primary/50 text-on-primary-container"
                      : "bg-success-container/60 border-success/40 text-on-success-container"
                  }`}
                >
                  {item.mutates ? "Mutates State" : "Read-Only"}
                </span>
              </div>
              <span className="font-mono text-mono-sm text-on-surface-variant">{item.category}</span>
            </div>

            <p className="font-body text-body-md text-on-surface-variant">{item.description}</p>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-gutter-sm px-3.5 py-2.5 rounded-sm bg-surface border border-outline min-w-0">
              <code className="font-mono text-mono-sm sm:text-mono-md text-on-surface overflow-x-auto whitespace-nowrap min-w-0">
                {item.example}
              </code>
              <CopyButton text={item.example} compact />
            </div>
          </article>
        ))}
      </div>

      {/* Canonical JSON Envelope & Exit Codes */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
        <section className="flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
          <h2 className="font-headline text-headline-md text-on-surface">
            Canonical JSON Output Envelope (<code className="font-mono text-accent text-title-lg">--json</code>)
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Every command conforms strictly to <code className="font-mono text-on-surface">core/schemas/cli-output.schema.json</code> with 3-axis outcome reporting and strict duplicate-key rejection.
          </p>
          <pre className="p-gutter-md rounded-sm bg-surface border border-outline font-mono text-mono-sm text-on-surface overflow-x-auto leading-relaxed">
{`{
  "cli_output_schema": "1.0",
  "command": "prime",
  "ok": true,
  "exit_code": 0,
  "runtime_used": "python-3.13.5",
  "timestamp_utc": "2026-12-25T14:26:11Z",
  "outcome": {
    "execution_outcome": "COMPLETED",
    "verification_level": "STRUCTURALLY_VERIFIED",
    "certification_status": "NOT_APPLICABLE"
  },
  "data": { "...": "..." },
  "error": null
}`}
          </pre>
        </section>

        <section className="flex flex-col gap-gutter-md p-gutter-lg rounded-md bg-surface-container border border-outline">
          <h2 className="font-headline text-headline-md text-on-surface">Deterministic Exit Codes</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            Fail-closed exit codes shared across Python primary CLI and Node.js Tier-0 safety fallback.
          </p>
          <div className="flex flex-col gap-gutter-sm">
            {EXIT_CODES.map((ec) => (
              <div
                key={ec.code}
                className="flex items-start gap-gutter-md p-3 rounded-sm bg-surface border border-outline"
              >
                <span
                  className={`font-mono text-mono-sm px-2 py-0.5 rounded-sm shrink-0 ${
                    ec.code === "0"
                      ? "bg-success-container text-on-success-container"
                      : ec.code === "40" || ec.code === "90"
                      ? "bg-error-container text-on-error-container"
                      : "bg-surface-container-high text-accent"
                  }`}
                >
                  {ec.code}
                </span>
                <div className="flex flex-col gap-0.5 min-w-0">
                  <code className="font-mono text-mono-sm text-on-surface break-all">{ec.name}</code>
                  <span className="font-body text-body-sm text-on-surface-variant">{ec.meaning}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}
