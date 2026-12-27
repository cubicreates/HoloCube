<div align="center">

# Holocube v1.2.27.12.26

### One Unified MNC-Grade AI Virtual Software Company Plugin

**External chatbots ideate & bargain (0 IDE tokens). Your IDE sidebar designs, codes, red-teams, and ships.**

[![Version](https://img.shields.io/badge/version-1.2.27.12.26-f59e0b?style=for-the-badge)](core/version.json)
[![License: MIT](https://img.shields.io/badge/License-MIT-10b981?style=for-the-badge)](LICENSE)
[![Python 3.11+ Stdlib](https://img.shields.io/badge/Python-3.11%2B%20Zero--Dep-f59e0b?style=for-the-badge&logo=python&logoColor=white)](core/tools/holocube_cli/cli.py)
[![Platforms](https://img.shields.io/badge/Harnesses-Antigravity%20%7C%20Claude%20Code%20%7C%20Codex-7c3aed?style=for-the-badge)](docs/HARNESSES.md)

</div>

---

## How the Virtual Company Works

Holocube turns **Google Antigravity**, **Claude Code**, or **OpenAI Codex** into a disciplined, zero-bloat MNC software engineering organization — with **dual privacy modes** (`external` for 0-IDE-token browser discovery, or `enterprise` air-gap mode for corporate teams):

1. **Planning Department (`holocube-planning-handover`) — Open-Minded MNC Ideation:**
   - Generates a **DLP-scrubbed** ISO/IEC/IEEE 29148 Planning Mega Prompt (`holocube prompt generate --dept planning`).
   - Paste it into **ChatGPT, Gemini, Grok, or DeepSeek** (or run in an isolated local subagent in `enterprise` mode). Planning stays open to ambitious ideation, structures your vision into `FR-xx`/`NFR-xx`/MoSCoW, and outputs a clean Markdown `PRD` handover to paste back into your IDE sidebar (saved to `.holocube/docs/PRD.md`).
2. **Resourcing Department (`holocube-resourcing`) — Skeptical MNC Bargainer:**
   - Generates a **Resourcing Mega Prompt** that auto-attaches `.holocube/docs/PRD.md` for a **brand-new chat**.
   - Runs **TELOS Feasibility** (*Technical, Economic, Legal, Operational, Schedule*) + **FMEA Risk Register**, bargains interactively with **Options A (Full Vision) / B (80/20 Smart MVP) / C (Alternative Architecture)**, and outputs `.holocube/docs/FEASIBILITY.md` & `SRS.md`.
3. **Design Department (`holocube-design-spec`) — Queen Bee + Worker Bees:**
   - **Worker Bee 1 (UI/UX):** Offline **UI UX Pro Max** BM25 engine (`holocube design system`) feeds structured tokens into **Stitch MCP** (or generates a `stitch.com` prompt fallback).
   - **Worker Bee 2 (Architecture):** Compact **OpenSpec** delta bundle (`.holocube/changes/<slug>/`).
   - **Worker Bee 3 (Adversarial Critic):** Fresh zero-history **Google Elephant-Goldfish** spec reviewer.
4. **Coding Department (`holocube-dev-implement`) — Queen Bee + Ruflo + Elephant-Goldfish:**
   - Single **Beads** task DAG (`prime` → `ready` → atomic `claim` → `close`) + durable memory (`remember`/`recall`).
   - Dispatches parallel Worker Bees via **Ruflo** (or native IDE subagents + Git worktrees fallback) under strict **Red/Green TDD** & Systematic Debugging.
   - Mandatory fresh **Code Goldfish** diff review (`design.md` + `git diff`) before QA ever touches it.
5. **QA Department (`holocube-qa-verify`) — Paranoid Zero-Trust + Strix Security:**
   - **Gate 0 (Environment-First Fault Isolation):** Trusts nobody—checks OS, emulator vs. physical device, audio/network/permissions, logs, and `/watch` video frames *before* blaming code.
   - **Gate 1 (Functional E2E):** Real test suites + `agent-browser` / native browser subagent traced to `SRS.md`.
   - **Gate 2 (Strix Security Red-Team):** Parallel offensive attackers (Auth/IDOR, Injection/SSRF, Business Logic) + **Counterevidence Judge** (no working PoC = rejected).
   - **Gate 3 (Immutability):** Verified read-only via `git status --porcelain`.
6. **Deployment (`holocube-deploy`) & Maintenance (`holocube-maintenance`) — Agile Loop:**
   - Calm, practical release engineering (real build, secret check, staging → prod sign-off, Git release tag rollback).
   - Post-launch bug triage (via QA Gate 0) and clean Agile re-entry into **Planning** for v2 features.
7. **Emergency Override (`holocube-override`) — 10-Minute Hackathon / MVP Bypass:**
   - Say *"override / hackathon / skip SDLC"* to chuck all ceremony out the window and code at raw IDE speed.

---

## Quick Install

| Platform | Install Method |
| :--- | :--- |
| **Google Antigravity** | `/plugin` in chat → `https://github.com/cubicreates/HoloCube` (or `agy plugin install https://github.com/cubicreates/HoloCube`) |
| **Claude Code** | `/plugin marketplace add cubicreates/HoloCube` then `/plugin install holocube@holocube-marketplace` |
| **OpenAI Codex** | Sidebar **Plugins** → **Add Plugin** → `https://github.com/cubicreates/HoloCube` |

---

## Lean CLI Quick Reference (Python 3.11+ Stdlib Only)

```powershell
# Initialize workspace (external browser mode or enterprise air-gap mode)
py -3 -m core.tools.holocube_cli init --project-dir . --name "MyApp" --mode external

# Check all 14 integrated capabilities (incl. Graphify + bundled Context7 MCP) & automatic fallbacks
py -3 -m core.tools.holocube_cli doctor --project-dir .

# Generate DLP-scrubbed Mega Prompts (planning | resourcing | stitch)
py -3 -m core.tools.holocube_cli prompt generate --project-dir . --dept planning --idea "Build a local-first music player"
py -3 -m core.tools.holocube_cli prompt generate --project-dir . --dept resourcing

# Offline anti-slop UI/UX design system (feeds Stitch)
py -3 -m core.tools.holocube_cli design system "minimalist dark audio studio" --stack nextjs

# Single Beads task DAG & durable memory
py -3 -m core.tools.holocube_cli prime --project-dir .
py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Implement audio engine" --priority 1
py -3 -m core.tools.holocube_cli backlog ready --project-dir .
py -3 -m core.tools.holocube_cli remember --project-dir . --key audio-backend --note "Use WASAPI on Windows"
```

*(On macOS/Linux, substitute `python3` for `py -3`.)*

---

## Verification

Run the black-box conformance suite:
```powershell
py -3 tests/run_conformance.py
```

See [docs/CLI-REFERENCE.md](docs/CLI-REFERENCE.md) for full CLI flags and [CONTRIBUTING.md](CONTRIBUTING.md) for engine development guidelines.
