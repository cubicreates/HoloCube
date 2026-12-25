# Holocube

**Official Product, Repository & CLI Identity:** `holocube`  
**Current Release Version:** `1.0.25.12.26` (Milestone `M12` — Full Native Plugin, External Mega Prompts, Local CEO Cockpit & Release Bundle)  
**Architecture Baseline:** Phase 1 Closure & Canonical Architecture Blueprint (`v1.0`, Locked Decisions `D-00`–`D-25`)  
**CEO UAT / General Availability Status:** `DEFERRED_BY_CEO / PENDING_CEO_REVIEW`

Holocube is a portable, AI-powered virtual software engineering organization designed to operate across AI coding environments (Google Antigravity, Claude Code, OpenAI Codex) while offloading discussion-heavy departments (Planning, Resourcing, Marketing, Mediation) to external AI conversations via structured Mega Prompts and handovers.

> [!IMPORTANT]
> **Engine Source Repository vs. Customer Project Workspaces:**  
> This repository is the canonical source code for the `holocube` engine itself, marked by `.holocube-engine-repo`. Opening this repository **must not** activate the customer-project virtual company router (`AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` here are contributor instructions for developing Holocube, not customer-project rules). Customer software projects store their own independent state inside `<project-repo>/.holocube/`.
>
> **Canonical Sources vs. Installed Bundles:**  
> `core/` and `skills/` in this repository are the single canonical sources. Installed copies under `<HOLOCUBE_HOME>/core/engine/` and release archives are generated from this canonical source with SHA-256 manifests and never maintained as independent forks.

## Implemented Capabilities (M0–M10)

| Component | Milestone | Status |
| :--- | :--- | :--- |
| Repository foundation, `.holocube-engine-repo` sentinel & strict JSON / path safety | M0 | **Implemented & Verified** |
| Four-zone global storage (`core/`, `company/`, `projects/`, `backups/`), Umbrella Ledger & Zone 4 backups | M1 | **Implemented & Verified** |
| SIRRP transaction journals, crash reconciliation & recovery engine (`sirrp`, `recover`) | M2 | **Implemented & Verified** |
| Structured handover envelopes, operational guard & reusable skills (`handover`, `guard`, `skill`) | M3 | **Implemented & Verified** |
| Version-aware Multiverse branching, specialist divisions & application-level `guard exec-checked` | M4 | **Implemented & Verified** |
| Staged transactional installer, updater, uninstaller & read-only diagnostics (`install`, `update`, `uninstall`, `diag`) | M5 | **Implemented & Verified** |
| Integrated pilot, Ed25519/HMAC cryptographic CEO authorization boundary & QA read-only audit window | M6 | **Implemented & Verified** |
| All 11 canonical departments operationalized under 15-point operating contracts (`dept`) | M7 | **Implemented & Verified** |
| End-to-end SDLC orchestration engine & asymmetric Ed25519 CEO signing (`workflow`) | M8 | **Implemented & Verified** |
| Deployment, Maintenance (dormant-by-default), and 10-state SecOps operations (`deploy`, `maint`, `secops`) | M9 | **Implemented & Verified** |
| Production hardening, archive install/repair, reproducible RC packaging & 24-step E2E validation (`repair`, `release`) | M10 | **Implemented & Verified** |
| Native multi-harness plugin (`.antigravity-plugin/`, `.claude-plugin/`, `.codex-plugin/`, `hooks/`), Elephant-Goldfish personas (`agents/`), Sidebar-Powered Strix QA playbooks (`resources/`), zero-dep BM25 UI/UX engine (`design`), & Beads-style task/memory CLI (`prime`, `backlog`, `remember`, `recall`) | M11 | **Implemented & Verified** |
| Rich department External Mega Prompts + `handover parse-inbound`, stack-specific Strix playbooks, optional tool probes (`agent-reach`, `agent-browser`, `docker`, `uv`), & zero-dep local CEO/QA HTML Dashboard (`dashboard`) | M12 | **Implemented & Verified** |

## Honest Platform & Security Disclosures

- **Zero External Dependencies:** The primary Holocube CLI runs on Python 3.11+ standard library only (tested on Python 3.13.5), with a Node.js 20.11+ LTS Tier-0 safety fallback (tested on Node.js 22.18.0).
- **Application-Level vs. OS-Level Security:** Holocube's `guard` and CLI authority gates provide policy-level and application-level enforcement, **not** an operating-system sandbox.
- **Platform Evidence Basis:** Google Antigravity Desktop App is locally inspected on Windows; Claude Code CLI and OpenAI Codex CLI are `documentation_verified` (not live-tested where those CLIs are not installed).
- **Hardware-Backed Signing & Power-Loss:** TPM/FIDO2 hardware signing and physical power-loss mid-NTFS rename are not live-tested on this host.

## Documentation

- [Quick-Start Guide](docs/HOLOCUBE-v1.0-QUICK-START.md)
- [v1.0 Release Notes](docs/HOLOCUBE-v1.0-RELEASE-NOTES.md)
- [Changelog](CHANGELOG.md)
- [Project Summary](docs/PROJECT-SUMMARY.md)
- [Project History](docs/PROJECT-HISTORY.md)
