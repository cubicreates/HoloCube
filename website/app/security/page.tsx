import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Enterprise & DLP Security — Holocube v1.2.27.12.26",
  description:
    "How Holocube v1.2.27.12.26 meets MNC security expectations: deterministic 5-layer DLP secret firewall, enterprise air-gap mode, zero-dependency Python stdlib core, and Strix PoC Counterevidence Judge.",
};

const DLP_PATTERNS = [
  { rule: "REDACT_PEM_PRIVATE_KEY", catches: "RSA / EC / OpenSSH private key blocks (`-----BEGIN ... PRIVATE KEY-----`)" },
  { rule: "REDACT_AWS_KEY", catches: "AWS Access Key IDs (`AKIA...`, `ASIA...`)" },
  { rule: "REDACT_GH_TOKEN", catches: "GitHub personal access tokens (`ghp_...`, `github_pat_...`)" },
  { rule: "REDACT_API_SK", catches: "OpenAI / Stripe / generic `sk-...` API keys" },
  { rule: "REDACT_GOOGLE_KEY / SLACK / JWT", catches: "Google API keys (`AIza...`), Slack tokens (`xox...`), Bearer JWTs" },
  { rule: "REDACT_URI_PASSWORD / CONFIG_KV", catches: "Database connection strings (`postgres://user:pass@host`) & secret JSON/env fields" },
];

export default function SecurityPage() {
  return (
    <section className="py-14 md:py-20 px-gutter-md md:px-page-margin">
      <div className="mx-auto max-w-5xl">
        <div className="flex flex-col gap-3 mb-12">
          <div className="flex items-center gap-2 font-mono text-mono-sm text-on-surface-variant">
            <Link href="/" className="hover:text-accent">← Overview</Link>
            <span>/</span>
            <span className="text-accent">Enterprise &amp; Security</span>
          </div>
          <h1 className="font-display text-display-lg-mobile md:text-headline-lg text-on-surface">
            Built to Pass an MNC Security Review
          </h1>
          <p className="font-body text-body-lg text-on-surface-variant max-w-3xl">
            Zero hype, zero fake crypto theater. Here is the exact security architecture—and the honest boundaries—of Holocube <code className="font-mono text-mono-sm text-accent">v1.2.27.12.26</code>.
          </p>
        </div>

        {/* 3 Core Pillars */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-10">
          <article className="p-5 rounded-md bg-surface-container border border-outline flex flex-col gap-2">
            <span className="font-mono text-mono-sm text-success">ZERO SUPPLY-CHAIN BLOAT</span>
            <h2 className="font-title text-title-lg text-on-surface">Python 3.11+ Stdlib Only</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              The entire core CLI runs on Python standard library only. Zero transitive pip/npm dependency trees, zero silent background downloads, and strict duplicate-key JSON rejection (`strict_json.py`).
            </p>
          </article>

          <article className="p-5 rounded-md bg-surface-container border border-outline flex flex-col gap-2">
            <span className="font-mono text-mono-sm text-accent">AIR-GAP COMPLIANCE</span>
            <h2 className="font-title text-title-lg text-on-surface">--mode enterprise</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Prevents accidental pasting of corporate IP into public chatbots by running Planning &amp; Resourcing inside isolated local/enterprise subagents while keeping every outbound prompt DLP-scrubbed.
            </p>
          </article>

          <article className="p-5 rounded-md bg-surface-container border border-error/40 flex flex-col gap-2">
            <span className="font-mono text-mono-sm text-error">ZERO FALSE-POSITIVE NOISE</span>
            <h2 className="font-title text-title-lg text-on-surface">Strix Counterevidence Judge</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Offensive QA attackers run strictly against `localhost` / authorized staging, and every finding must survive a fresh Counterevidence Judge with a reproducible PoC or get rejected.
            </p>
          </article>
        </div>

        {/* DLP Firewall Table */}
        <div className="mb-10">
          <h2 className="font-headline text-headline-md text-on-surface mb-3">
            Deterministic Outbound DLP Secret Firewall (`secrets_guard.py`)
          </h2>
          <p className="font-body text-body-sm text-on-surface-variant mb-4">
            Every <code className="font-mono text-mono-sm text-accent">holocube prompt generate</code> and{" "}
            <code className="font-mono text-mono-sm text-accent">holocube prompt scrub</code> call deterministically scans and redacts credentials before text ever leaves disk:
          </p>
          <div className="rounded-md bg-surface-container border border-outline overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-outline bg-surface-container-low">
                  <th className="px-4 py-3 font-mono text-mono-sm text-on-surface">Rule ID</th>
                  <th className="px-4 py-3 font-label text-label-md text-on-surface">What It Deterministically Redacts</th>
                </tr>
              </thead>
              <tbody>
                {DLP_PATTERNS.map((p) => (
                  <tr key={p.rule} className="border-b border-outline last:border-b-0">
                    <td className="px-4 py-3 font-mono text-mono-sm text-accent">{p.rule}</td>
                    <td className="px-4 py-3 font-body text-body-sm text-on-surface-variant">{p.catches}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Honest Disclosures */}
        <div className="p-6 rounded-md bg-surface-container border border-outline flex flex-col gap-3">
          <h2 className="font-title text-title-lg text-on-surface">Honest Security Boundary Disclosures</h2>
          <ul className="list-disc list-inside flex flex-col gap-2 font-body text-body-sm text-on-surface-variant">
            <li>
              <span className="text-on-surface font-medium">Policy vs. OS Sandbox:</span> Holocube enforces workflow boundaries, path-traversal checks (`paths.py`), and Git clean-tree QA proofs (`git status --porcelain`), not an OS kernel sandbox. Rely on your IDE/OS sandbox for hard process isolation.
            </li>
            <li>
              <span className="text-on-surface font-medium">Bundled Context7 MCP Privacy:</span> Only send public library names and generic API questions to `https://mcp.context7.com/mcp`—never proprietary business logic or internal URLs.
            </li>
            <li>
              <span className="text-on-surface font-medium">Authorized Targets Only:</span> Strix security playbooks are strictly restricted to `localhost`, `127.0.0.1`, or explicitly authorized staging hosts.
            </li>
          </ul>
        </div>
      </div>
    </section>
  );
}
