# Holocube

**Official Product, Repository & CLI Identity:** `holocube`  
**Current Milestone:** `M3` — Handover System, Guard System & Reusable Skills (`0.4.0-m3`)  
**Architecture Baseline:** Phase 1 Closure & Canonical Architecture Blueprint (`v1.0`, Locked Decisions `D-00`–`D-25`)

Holocube is a portable, AI-powered virtual software engineering organization designed to run across AI coding environments (Google Antigravity, Claude Code, OpenAI Codex) while offloading discussion-heavy departments (Planning, Resourcing, Marketing, Mediation) to external AI conversations via structured Mega Prompts and handovers.

> [!IMPORTANT]
> **Engine Source Repository vs. Customer Project Workspaces:**  
> This repository is the canonical source code for the `holocube` engine itself, marked by `.holocube-engine-repo`. Opening this repository **must not** activate the customer-project virtual company router (`AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` here are contributor instructions for developing Holocube, not customer-project rules). Customer software projects store their own independent state inside `<project-repo>/.holocube/`.
>
> **Canonical Sources vs. Generated Bundles:**  
> `core/` and `skills/` in this repository are the single canonical sources. Installed copies under `<HOLOCUBE_HOME>/core/` and per-platform adapter bundles (to be built in M5) are generated from this canonical source and never maintained as independent forks.

## Current Implementation Status (Honest Capability Disclosure)

| Component | Milestone | Status |
| :--- | :--- | :--- |
| Repository foundation & `.holocube-engine-repo` sentinel | M0 | **Implemented** |
| Runtime compatibility manifest, CLI contract & 3-axis output | M0 | **Implemented** |
| Core M0 JSON Schemas & strict duplicate-key JSON parsers (Python + Node) | M0 | **Implemented** |
| TOCTOU-hardened path safety foundation (`paths.py`) | M0 | **Implemented** |
| Four-zone global storage (`core/`, `company/`, `projects/`, `backups/`) | M1 | **Implemented** |
| Project-local `.holocube/` & independent Multiverse major versions | M1 | **Implemented** |
| Canonical Zone 3 Umbrella Ledger (cross-host lock, torn-tail recovery, views, snapshots) | M1 | **Implemented** |
| Hardened Zone 4 backups (5-layer secret guard, anchors, Level 3 `test-restore`, `restore`, `prune`) | M1 | **Implemented** |
| Node.js Tier-0 M1 safety subset (`project`, `ledger`, `backup` Tier-0 ops + `exit 78` guards) | M1 | **Implemented** |
| SIRRP transaction & crash-recovery engine (`sirrp`, `recover` + Node Tier-0 subset) | M2 | **Implemented** |
| Handover envelopes, Guard enforcement & Reusable Skills (`handover`, `guard`, `skill`) | M3 | **Implemented** |
| Specialist divisions (Todd, SecOps, Maintenance, Marketing, Stitch, Multiverse branch CLI) | M4 | **Not Implemented** (`exit 30`) |
| Platform adapters & transactional installer/updater/uninstaller | M5 | **Not Implemented** (`exit 30`) |
| End-to-end pilot, live surface tests & CEO UAT | M6 | **Not Implemented** |
