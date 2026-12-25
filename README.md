<div align="center">

# Holocube

### Your Portable, Zero-Dependency AI Virtual Software Engineering Organization

**External chatbots think & plan. Your IDE sidebar designs, codes, reviews, and red-teams.**

[![Version](https://img.shields.io/badge/version-1.0.25.12.26-2563eb?style=for-the-badge)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981?style=for-the-badge)](LICENSE)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20Zero--Dep-f59e0b?style=for-the-badge&logo=python&logoColor=white)](core/schemas/runtime-compatibility.json)
[![Platforms](https://img.shields.io/badge/Harnesses-Antigravity%20%7C%20Claude%20Code%20%7C%20Codex-7c3aed?style=for-the-badge)](docs/HARNESSES.md)
[![Tests](https://img.shields.io/badge/Conformance-M0--M12%20Verified-16a34a?style=for-the-badge)](tests/run_m12_conformance.py)

<br/>

[Install (No CLI / GUI)](#-install-no-cli--desktop-app) &ensp;·&ensp;
[Install (CLI)](#-install-via-cli) &ensp;·&ensp;
[60-Second Workflow](#-60-second-workflow) &ensp;·&ensp;
[How It Works](#-how-holocube-works) &ensp;·&ensp;
[Features](#-whats-inside) &ensp;·&ensp;
[Docs](#-documentation)

</div>

---

## Install (No CLI / Desktop App)

Don't use a terminal or CLI? Pick your app below — **no command-line experience required**:

### 1. Google Antigravity Desktop App / IDE Extension
- Type `/plugin` in chat (or open the **Plugins** panel) and add:
  ```text
  https://github.com/cubicreates/HoloCube
  ```
- **Or let your AI install it for you** — paste this single sentence into chat:
  ```text
  Install the Holocube plugin from https://github.com/cubicreates/HoloCube and follow docs/GETTING-STARTED.md to verify the setup.
  ```

### 2. Claude Code (In-Chat Slash Commands)
Inside any Claude Code chat session (no separate terminal needed):
```text
/plugin marketplace add cubicreates/HoloCube
/plugin install holocube@holocube-marketplace
```

### 3. OpenAI Codex App (GUI)
- Open **Plugins** in the Codex App sidebar → select **Add Plugin** → point to `https://github.com/cubicreates/HoloCube` (uses `.codex-plugin/plugin.json` automatically).

### 4. Direct GitHub ZIP Download (No Git Required)
1. Click **Code → Download ZIP** (or download `holocube-1.0.25.12.26.zip` from **Releases**).
2. Extract the folder anywhere on your computer.
3. Point your AI IDE's **Plugins → Install from local folder** directly at the extracted `HoloCube` directory.

---

## Install via CLI

### Google Antigravity CLI
```bash
agy plugin install https://github.com/cubicreates/HoloCube
```

### Claude Code CLI
```bash
claude plugin marketplace add cubicreates/HoloCube
claude plugin install holocube@holocube-marketplace
```

### Standalone Engine Install (Zero External Dependencies — Python 3.11+ Only)
```powershell
# 1. Verify release archive integrity & secret cleanliness
py -3 -m core.tools.holocube_cli release verify --archive dist/holocube-1.0.25.12.26.zip --manifest dist/release-manifest.json --sums dist/SHA256SUMS.txt

# 2. Install into HOLOCUBE_HOME (defaults to %LOCALAPPDATA%\holocube or ~/.holocube)
py -3 -m core.tools.holocube_cli install --source-dir dist/holocube-1.0.25.12.26.zip

# 3. Verify installation health (strictly read-only)
py -3 -m core.tools.holocube_cli diag
```
*(On macOS/Linux, substitute `python3` for `py -3`.)*

---

## Why Holocube?

Most AI coding setups fail for the same four reasons:
1. **Sidebar token burn** — wasting expensive IDE coding tokens on long brainstorming, planning, and marketing chats.
2. **Echo-chamber AI** — the same agent that wrote the spec or code reviews its own work and misses its own blind spots.
3. **Generic "AI slop" & fragile apps** — repetitive UI layouts, skipped tests, and vibe-coded apps full of IDOR/auth/injection holes.
4. **Zero safety net** — no crash recovery, no audit trail, no secret-sanitized backups, and no cross-session memory.

**Holocube solves all four in one portable, zero-dependency plugin** across **Google Antigravity**, **Claude Code**, **OpenAI Codex**, and standalone CLI.

---

## How Holocube Works

```mermaid
flowchart LR
    CEO["CEO (You)"] -->|"Idea / Strategy"| EXT["External Chatbot<br/>(ChatGPT / Claude / Gemini Web)<br/>Planning · Resourcing · Marketing · Mediator<br/>0 IDE Sidebar Tokens"]
    EXT -->|"Fenced holocube-envelope"| IN["holocube handover parse-inbound"]
    IN --> IDE["IDE Sidebar AI<br/>(Antigravity · Claude Code · Codex)"]
    IDE --> DES["Design Dept<br/>BM25 UI/UX + 5-Stage Goldfish Review"]
    DES --> DEV["Development Dept<br/>prime · backlog · TDD · SIRRP · Code Goldfish"]
    DEV --> QA["QA & SecOps<br/>Read-Only Guard · Browser QA · Sidebar-Strix"]
    QA --> DEP["Deployment & Local CEO Cockpit<br/>Ed25519 CEO Auth · Zone 4 Backups"]
```

---

## What's Inside

| Pillar | What You Get Out of the Box |
| :--- | :--- |
| **Token-Protected Hybrid SDLC (`D-07`)** | Offloads **Planning, Resourcing, Marketing, and Mediation** to external web chatbots via rich persona-driven **External Mega Prompts** (`holocube handover mega-prompt`) and auto-ingests replies via `holocube handover parse-inbound`. |
| **Elephant-Goldfish Design & Coding** | Spawns **fresh subagents with zero conversation history** (`agents/*.md`) for 5-stage spec reviews and **Code Goldfish** diff reviews with mandatory `file:line` citations and strict anti-sycophancy. |
| **Anti-Slop UI/UX Design Engine** | Bundled **pure-Python stdlib BM25 reasoning engine** (`holocube design system`) with **194 industry rules**, **80 UI styles**, **194 palettes**, **74 font pairings**, and **23 framework stacks** (`nextjs`, `react`, `shadcn`, `flutter`, `swiftui`, etc.) running offline in `<0.1s`. |
| **Token-Light Task DAG & Memory** | Beads-inspired native Python `holocube prime`, `holocube backlog` (collision-free hash IDs, cycle detection, atomic subagent claiming, compaction), `holocube remember`/`recall`, and compact **OpenSpec** delta bundles (`.holocube/changes/`). |
| **Sidebar-Powered Strix Security QA** | Attacks your local app like a real red-teamer using bundled **OWASP + stack-specific playbooks** (`Next.js`, `FastAPI/Django`, `Supabase/Firebase`, `LLM/Agentic`) + a **Counterevidence Judge** demanding working PoCs — **powered by your IDE's own sidebar AI (zero extra `LLM_API_KEY`)**. |
| **Local Zero-Dep CEO & QA Cockpit** | Instant offline HTML or loopback-only (`127.0.0.1`) dashboard (`holocube dashboard export` / `serve`) showing backlog tasks, workflows, OpenSpec changes, memories, SecOps posture, and **1-Click Copy** Mega Prompts. |
| **Crash-Safe Governance Kernel (`M0–M10`)** | Four-zone storage (`core/`, `company/`, `projects/`, `backups/`), hash-chained Umbrella Ledger, SIRRP crash-recovery journals, 5-layer secret-sanitized backups, Multiverse version branching, and Ed25519 CEO authorization. |

---

## 60-Second Workflow

```powershell
# Initialize Holocube inside your software project
py -3 -m core.tools.holocube_cli project init --project-dir . --name "MyApp" --classification Medium

# Boot any new IDE sidebar session with compact state & memory (saves tokens)
py -3 -m core.tools.holocube_cli prime --project-dir .

# Generate an offline anti-slop UI/UX design system before coding frontend
py -3 -m core.tools.holocube_cli design system "fintech SaaS dashboard" --stack nextjs

# Track unblocked work across parallel subagents
py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Build auth middleware" --priority 0
py -3 -m core.tools.holocube_cli backlog ready --project-dir .

# Open your local loopback-only CEO & QA Cockpit
py -3 -m core.tools.holocube_cli dashboard serve --project-dir . --port 8765
```

---

## Honest Disclosures

- **Zero External Core Dependencies:** Primary CLI runs on Python 3.11+ stdlib only; optional ecosystem tools (`agent-reach`, `agent-browser`, Docker) are detected read-only via `holocube env` and never forced into core.
- **Application-Level vs. OS-Level Security:** `holocube guard` and read-only QA windows enforce policy-level boundaries, **not** an OS kernel sandbox. See [SECURITY.md](SECURITY.md).
- **Platform Verification Basis:** Windows 11 + Python 3.13 + Node 22 + Antigravity are live-tested; Claude Code CLI, OpenAI Codex CLI, macOS, and Linux adapters are structured to official plugin specs (`documentation_verified`).
- **Engine Repo Guard:** This repository contains `.holocube-engine-repo`, so opening it in your IDE stands down customer-project routing and activates contributor mode ([CONTRIBUTING.md](CONTRIBUTING.md)).

---

## Documentation

- [Getting Started Guide](docs/GETTING-STARTED.md) — End-to-end walkthrough from install to CEO Cockpit
- [Supported Harnesses & Adapters](docs/HARNESSES.md) — Antigravity, Claude Code, Codex, and Standalone CLI matrix
- [CLI Reference](docs/CLI-REFERENCE.md) — Complete command reference (`M0–M12`)
- [Canonical Architecture Blueprint (`D-00`–`D-25`)](docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [License (MIT)](LICENSE)
