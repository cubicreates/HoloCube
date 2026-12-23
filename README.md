# Holocube

**Official Product, Repository & CLI Identity:** `holocube`  
**Current Milestone:** `M0` — Foundation, Schemas & Conformance Harness (`0.1.0-m0`)  
**Architecture Baseline:** Phase 1 Closure & Canonical Architecture Blueprint (`v1.0`, Locked Decisions `D-00`–`D-25`)

Holocube is a portable, AI-powered virtual software engineering organization designed to run across AI coding environments (Google Antigravity, Claude Code, OpenAI Codex) while offloading discussion-heavy departments (Planning, Resourcing, Marketing, Mediation) to external AI conversations via structured Mega Prompts and handovers.

> [!IMPORTANT]
> **Engine Source Repository vs. Customer Project Workspaces:**  
> This repository is the canonical source code for the `holocube` engine itself, marked by `.holocube-engine-repo`. Opening this repository **must not** activate the customer-project virtual company router (`AGENTS.md`, `CLAUDE.md`, and `GEMINI.md` here are contributor instructions for developing Holocube, not customer-project rules). Customer software projects store their own independent state inside `<project-repo>/.holocube/`.
>
> **Canonical Sources vs. Generated Bundles:**  
> `core/` and `skills/` in this repository are the single canonical sources. Installed copies under `<HOLOCUBE_HOME>/core/` and per-platform adapter bundles (to be built in M5) are generated from this canonical source and never maintained as independent forks.

## Current M0 Implementation Status (Honest Capability Disclosure)

| Component | Milestone | Status |
| :--- | :--- | :--- |
| Repository foundation & `.holocube-engine-repo` sentinel | M0 | **Implemented** |
| Architecture reconciliation (`D-00`–`D-25`, `D-14`/`D-15`, 10-gate waiver matrix) | M0 | **Implemented** |
| Runtime compatibility manifest & detection (`runtime-compatibility.json`) | M0 | **Implemented** |
| Canonical CLI contract & 3-axis output (`cli-contract.json`, `cli-output.schema.json`) | M0 | **Implemented** |
| Core M0 JSON Schemas (handover, SIRRP, accountability, evidence, platform register) | M0 | **Implemented** |
| Strict duplicate-key JSON parsers (Python stdlib + Node.js `strict_json.mjs`) | M0 | **Implemented** |
| TOCTOU-hardened path safety foundation (`paths.py`) | M0 | **Implemented** |
| Black-box conformance harness & 11-field evidence output (`tests/run_conformance.py`) | M0 | **Implemented** |
| Four-zone storage, Zone 3 Umbrella Ledger & Zone 4 backups | M1 | **Not Implemented** (`exit 30`) |
| SIRRP transaction & crash-recovery engine | M2 | **Not Implemented** (`exit 30`) |
| Handover validation CLI, Tier 0 Router & Core SDLC skills | M3 | **Not Implemented** (`exit 30`) |
| Specialist divisions (Todd, SecOps, Maintenance, Marketing, Stitch, Multiverse) | M4 | **Not Implemented** (`exit 30`) |
| Platform adapters & transactional installer/updater/uninstaller | M5 | **Not Implemented** (`exit 30`) |
| End-to-end pilot, live surface tests & CEO UAT | M6 | **Not Implemented** |
