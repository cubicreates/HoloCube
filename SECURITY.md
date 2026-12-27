# Security Policy — Holocube

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.3.27.12.26` (`main`) | Yes |
| `< 1.3.27.12.26` | No |

## Honest Security Architecture & Boundaries

Holocube is designed with **defense-in-depth at the application and workflow layer**, and discloses its boundaries honestly:

1. **Deterministic 5-Layer Outbound DLP Secret Firewall (`secrets_guard.py`):**
   - Every `holocube prompt generate` and `holocube prompt scrub` invocation deterministically detects and redacts PEM private key blocks, AWS Access Keys (`AKIA`/`ASIA`), GitHub tokens (`ghp_`/`github_pat_`), API keys (`sk-`), Google API keys (`AIza`), Slack tokens (`xox`), Bearer JWTs, URI passwords (`proto://user:pass@host`), and sensitive JSON/env key-value pairs before text leaves disk.
2. **Enterprise Air-Gap Mode (`--mode enterprise`):**
   - Prevents accidental pasting of proprietary corporate IP into public consumer chatbots (`chatgpt.com`, `gemini.com`, `grok.ai`, `deepseek.com`) by routing Planning & Resourcing inside isolated local/enterprise subagents.
3. **Zero Third-Party Core Supply Chain:**
   - The core CLI (`core/tools/holocube_cli/`) runs strictly on **Python 3.11+ standard library only** — zero external pip/npm runtime dependencies, strict duplicate-key JSON rejection (`strict_json.py`), and path-traversal protection (`paths.py`).
4. **Sidebar-Powered Strix Security QA & Counterevidence Judge:**
   - Offensive playbooks (`resources/security-playbooks/`) are strictly restricted to **`localhost`, `127.0.0.1`, or explicitly authorized staging targets**. Never run dynamic attack tests against third-party or unauthorized production infrastructure.
   - Every candidate vulnerability must survive the fresh Counterevidence Judge (`agents/qa_counterevidence_judge.md`) with a reproducible PoC or be rejected.
5. **Bundled Context7 MCP Privacy:**
   - `mcp_config.json` connects to `https://mcp.context7.com/mcp` for public library documentation only. Never send proprietary business logic, internal URLs, or credentials in library-doc queries.
6. **Safe Self-Update (`updater.py`) — Zero Silent Execution:**
   - `holocube update --check` (and `holocube prime`) performs a read-only version lookup against `core/version.json` on GitHub (cached 24h, 2.5s timeout) and prints a `pip`-style `[notice]` on mismatch — **automatically skipped in `--mode enterprise` air-gap workspaces**.
   - Updates are **never** silently downloaded or executed in the background; applying an update requires explicit user invocation (`holocube update --apply`).
7. **Application-Level vs. OS-Level Enforcement:**
   - Holocube enforces workflow boundaries, read-only QA verification (`git status --porcelain`), and path checks at the **application/policy layer**, **not** an OS kernel sandbox. Host IDE tool-approval prompts, containerization, and OS permissions remain the primary OS-level boundary.

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Instead:
1. Use GitHub's **Private Vulnerability Reporting** ("Security" → "Advisories" → "Report a vulnerability") on `cubicreates/HoloCube`.
2. Include a clear description, affected file paths or CLI commands, reproduction steps (or PoC), and potential impact.
3. We aim to acknowledge reports within **72 hours** and provide a remediation plan or fix verification promptly.
