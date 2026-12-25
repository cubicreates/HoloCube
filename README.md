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

**[New here? Read the 5-Minute Zero-Tech Guide →](docs/START-HERE.md)**

<br/>

[The Mission](#-the-mission) &ensp;·&ensp;
[Install Links](#-quick-install-links) &ensp;·&ensp;
[Visual Install Guide](#-visual-installation-guide-step-by-step) &ensp;·&ensp;
[How It Works](#-how-holocube-works) &ensp;·&ensp;
[What's Inside](#-whats-inside) &ensp;·&ensp;
[Docs](#-documentation)

</div>

---

## Introduction

**Holocube** turns your AI coding app (**Google Antigravity 2.0**, **Claude Code**, or **OpenAI Codex**) into a complete, disciplined virtual software company — with **zero external dependencies** and **zero terminal commands required for beginners**.

Whether you are a seasoned engineer or a first-time vibe coder who just wants your app to look, test, and defend itself like a senior engineering team built it, you simply talk to your AI in plain English and Holocube orchestrates Design, Coding, Fresh-Eye Reviews, Security Red-Teaming, and Safe Backups behind the scenes.

---

## The Mission

Most AI coding tools fail solo builders for four reasons:
1. **Wasted IDE tokens:** Burning expensive coding-sidebar quotas on long brainstorming, planning, and marketing chats.
2. **Self-review blind spots:** The same AI chat that drafted a spec or wrote code reviews its own work and misses its own bugs.
3. **Generic "AI slop" & hackable apps:** Repetitive UI templates, skipped tests, and vibe-coded apps full of IDOR, auth, and injection holes.
4. **Zero safety net:** No crash recovery, no cross-session memory, and no secret-sanitized backups.

**Holocube's mission is simple:** give every builder a **portable, token-disciplined, crash-safe AI engineering company** — where free external chatbots do the talking (`0` IDE tokens burned) and your IDE sidebar executes like a disciplined senior team.

---

## Quick Install Links

Pick your app below (works **without a CLI** on Desktop Apps/IDEs, or via **1-line CLI**):

| Platform / Surface | No-CLI / GUI Method | CLI Method | Jump to Picture Guide |
| :--- | :--- | :--- | :--- |
| **Google Antigravity 2.0 (App & IDE)** | Type `/plugin` in chat → paste `https://github.com/cubicreates/HoloCube` | `agy plugin install https://github.com/cubicreates/HoloCube` | [See Picture Guide ↓](#1-google-antigravity-20-desktop-app--ide--cli) |
| **Claude Code** | In chat: `/plugin marketplace add cubicreates/HoloCube` then `/plugin install holocube@holocube-marketplace` | `claude plugin marketplace add cubicreates/HoloCube` | [See Picture Guide ↓](#2-claude-code-in-chat-or-cli) |
| **OpenAI Codex (App & CLI)** | Sidebar **Plugins** → **Add Plugin** → `https://github.com/cubicreates/HoloCube` | `/plugins` → add `cubicreates/HoloCube` | [See Picture Guide ↓](#3-openai-codex-desktop-app--cli) |
| **No Git / Direct ZIP Download** | Click **Code → Download ZIP** → extract → **Plugins → Install from local folder** | `py -3 -m core.tools.holocube_cli install --source-dir dist/holocube-1.0.25.12.26.zip` | [See Direct ZIP Guide ↓](#4-no-git--direct-zip-install-any-ide-or-standalone) |

---

## Visual Installation Guide (Step-by-Step)

### 1. Google Antigravity 2.0 (Desktop App · IDE · CLI)

![Install Holocube in Google Antigravity 2.0](docs/assets/install-antigravity.svg)

- **Desktop App / IDE (No Terminal):** Type `/plugin` in chat (or open the **Plugins** panel) → paste `https://github.com/cubicreates/HoloCube` → open any project folder and click the **`"I'm new to Holocube — walk me through my first project step by step"`** starter button.
- **Antigravity CLI:**
  ```bash
  agy plugin install https://github.com/cubicreates/HoloCube
  ```
- **Or let Antigravity install it for you** — paste this into chat:
  ```text
  Install the Holocube plugin from https://github.com/cubicreates/HoloCube and walk me through my first project.
  ```

---

### 2. Claude Code (In-Chat or CLI)

![Install Holocube in Claude Code](docs/assets/install-claude-code.svg)

- **In-Chat (No separate terminal):**
  ```text
  /plugin marketplace add cubicreates/HoloCube
  /plugin install holocube@holocube-marketplace
  ```
- **Terminal CLI:**
  ```bash
  claude plugin marketplace add cubicreates/HoloCube
  claude plugin install holocube@holocube-marketplace
  ```
- Start a new session — Holocube's zero-fork `SessionStart` hook auto-activates and stands down automatically inside `.holocube-engine-repo`.

---

### 3. OpenAI Codex (Desktop App & CLI)

![Install Holocube in OpenAI Codex](docs/assets/install-codex.svg)

- **Codex Desktop App:** Click **Plugins** in the sidebar → **Add Plugin** → `https://github.com/cubicreates/HoloCube` (auto-reads `.codex-plugin/plugin.json` and `./skills/`).
- **Codex CLI:** Run `/plugins` and add `cubicreates/HoloCube`.
- Start a fresh chat and say: `"I'm new to Holocube — walk me through my first project step by step."`

---

### 4. No Git / Direct ZIP Install (Any IDE or Standalone)

- **No-CLI GUI:** Click GitHub's green **Code → Download ZIP** button (or grab `holocube-1.0.25.12.26.zip` from Releases), unzip it, and point your IDE's **Plugins → Install from local folder** at the unzipped folder.
- **Standalone Python CLI (Python 3.11+ stdlib only, zero external packages):**
  ```powershell
  py -3 -m core.tools.holocube_cli release verify --archive dist/holocube-1.0.25.12.26.zip --manifest dist/release-manifest.json --sums dist/SHA256SUMS.txt
  py -3 -m core.tools.holocube_cli install --source-dir dist/holocube-1.0.25.12.26.zip
  py -3 -m core.tools.holocube_cli diag
  ```
  *(On macOS/Linux, substitute `python3` for `py -3`.)*

---

## How Holocube Works

![How Holocube Works — The 2-Chat Trick](docs/assets/how-holocube-works.svg)

### Never Used Git or a Terminal? Just Copy-Paste These 5 Sentences
You do **not** need to memorize commands — your AI runs Holocube behind the scenes. Full beginner walkthrough in **[docs/START-HERE.md](docs/START-HERE.md)**:
1. **Start an idea:** `"Set up Holocube in this folder and give me a Planning Mega Prompt for my idea: [describe your idea]."`
2. **Design & Anti-Slop UI:** `"Here is the plan from my external chat. Import it, generate a custom anti-slop UI design system, and review the design with fresh Goldfish eyes."`
3. **Build like a senior engineer:** `"Start building the next ready task using TDD, then review your own code with a fresh Code Goldfish."`
4. **QA & Hack before launch:** `"Run independent QA and Sidebar-Powered Strix security testing on my local app."`
5. **Visual overview:** `"Open my Holocube CEO Dashboard."`

---

## What's Inside

| Pillar | What You Get Out of the Box |
| :--- | :--- |
| **Built-In Beginner Tutor** | `skills/holocube-tutorial/SKILL.md` guides first-time users live in plain English — zero terminal commands, 1 question at a time. |
| **Token-Protected Hybrid SDLC (`D-07`)** | Offloads **Planning, Resourcing, Marketing, and Mediation** to external web chatbots via rich persona-driven **External Mega Prompts** (`handover mega-prompt`) and auto-ingests replies via `handover parse-inbound`. |
| **Elephant-Goldfish Design & Coding** | Spawns **fresh subagents with zero conversation history** (`agents/*.md`) for 5-stage spec reviews and **Code Goldfish** diff reviews with mandatory `file:line` citations and strict anti-sycophancy. |
| **Anti-Slop UI/UX Design Engine** | Bundled **pure-Python stdlib BM25 reasoning engine** (`design system`) with **194 industry rules**, **80 UI styles**, **194 palettes**, **74 font pairings**, and **23 framework stacks** (`nextjs`, `react`, `shadcn`, `flutter`, `swiftui`, etc.) running offline in `<0.1s`. |
| **Token-Light Task DAG & Memory** | Beads-inspired native Python `prime`, `backlog` (collision-free hash IDs, cycle detection, atomic subagent claiming, compaction), `remember`/`recall`, and compact **OpenSpec** delta bundles (`.holocube/changes/`). |
| **Sidebar-Powered Strix Security QA** | Attacks your local app like a real red-teamer using bundled **OWASP + stack-specific playbooks** (`Next.js`, `FastAPI/Django`, `Supabase/Firebase`, `LLM/Agentic`) + a **Counterevidence Judge** demanding working PoCs — **powered by your IDE's own sidebar AI (zero extra `LLM_API_KEY`)**. |
| **Local Zero-Dep CEO & QA Cockpit** | Offline HTML or loopback-only (`127.0.0.1`) dashboard (`dashboard export` / `serve`) with **1-Click Beginner Prompts** and **1-Click Copy** Mega Prompts. |
| **Crash-Safe Governance Kernel (`M0–M10`)** | Four-zone storage (`core/`, `company/`, `projects/`, `backups/`), hash-chained Umbrella Ledger, SIRRP crash-recovery journals, 5-layer secret-sanitized backups, Multiverse branching, and Ed25519 CEO authorization. |

---

## 60-Second CLI Workflow (For Power Users)

```powershell
py -3 -m core.tools.holocube_cli project init --project-dir . --name "MyApp" --classification Medium
py -3 -m core.tools.holocube_cli prime --project-dir .
py -3 -m core.tools.holocube_cli design system "fintech SaaS dashboard" --stack nextjs
py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Build auth middleware" --priority 0
py -3 -m core.tools.holocube_cli backlog ready --project-dir .
py -3 -m core.tools.holocube_cli dashboard serve --project-dir . --port 8765
```

---

## Honest Disclosures

- **Zero External Core Dependencies:** Primary CLI runs on Python 3.11+ stdlib only; optional tools (`agent-reach`, `agent-browser`, Docker) are detected read-only via `holocube env` and never forced into core.
- **Application-Level vs. OS-Level Security:** `holocube guard` and read-only QA windows enforce policy-level boundaries, **not** an OS kernel sandbox. See [SECURITY.md](SECURITY.md).
- **Platform Verification Basis:** Windows 11 + Python 3.13 + Node 22 + Antigravity are live-tested; Claude Code CLI, OpenAI Codex CLI, macOS, and Linux adapters are structured to official plugin specs (`documentation_verified`).
- **Engine Repo Guard:** This repository contains `.holocube-engine-repo`, so opening it in your IDE stands down customer-project routing and activates contributor mode ([CONTRIBUTING.md](CONTRIBUTING.md)).

---

## Documentation

- **[Start Here — 5-Minute Zero-Tech Guide](docs/START-HERE.md)** — For first-time users & vibe coders (zero CLI!)
- **[Getting Started Guide](docs/GETTING-STARTED.md)** — End-to-end walkthrough from install to CEO Cockpit
- **[Supported Harnesses & Adapters](docs/HARNESSES.md)** — Antigravity, Claude Code, Codex, and Standalone CLI matrix
- **[CLI Reference](docs/CLI-REFERENCE.md)** — Complete command reference (`M0–M12`)
- **[Canonical Architecture Blueprint (`D-00`–`D-25`)](docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md)**
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [License (MIT)](LICENSE)
