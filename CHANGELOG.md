# Changelog — Holocube

All notable engineering milestones for **Holocube (`holocube`)** are documented in this file.

## [1.3.27.12.26] — Active UAT: Two-Folder Layout, Auto-Clipboard, Persistent Resume State, Safe Self-Update & Human-First Prompts
- **Clean Two-Folder Layout:** Split hidden `.holocube/` (OS-hidden like `.git` + `.git/info/exclude` for internal engine state `project.json`, `AGENTS.md`, `prompts/`, `tasks/`, `memory/`) from visible `holocube/` (visible in Explorer & browser file pickers, auto-added to `.gitignore` for `PRD.md`, `FEASIBILITY.md`, `SRS.md`, `QA-REPORT.md`, `RELEASES.md`, `POSTMORTEMS.md`, `changes/`).
- **Auto-Clipboard + `"Hey, where were we?"` Resume State:** `holocube prompt generate` auto-copies prompts to the OS clipboard with clickable `file:///` fallback links (`holocube prompt copy`), and `holocube prime` tracks prompt history so reopening a terminal never loses context.
- **Human-First Bargaining & Zero Nested Fence Breaks:** Overhauled `planning.md` (enthusiastic `"Yes, AND..."` voice) and `resourcing.md` (human MNC VP bargaining in Phase A → full engineering rigor at `FINALIZE HANDOVER`), replacing inner triple backticks with safe `=== START HANDOVER ===` markers and `~~~~markdown` wrappers.
- **Safe Self-Update (`holocube update --check` / `--apply`) & `pip`-style `[notice]`:** Added zero-dependency Python stdlib `updater.py` with 24-hour cached GitHub version check surfaced non-blockingly in `holocube prime` (automatically skipped in `--mode enterprise` air-gap mode) and 1-command updates via `agy plugin install github:cubicreates/HoloCube` or `git pull --ff-only`.
- **Front-Foot Priority Across Multi-Plugin Setups:** Bundled native `rules/AGENTS.md` (`✔ rules: 1`) with mandatory Turn-1 bare-greeting (`"hi"`/`"hello"`) trigger ahead of `using-superpowers`, plus `.holocube/AGENTS.md` workspace pinning on `holocube init`.
- **Website Polish:** Matched primary/accent palette to cube logo blue (`#38BDF8`), dimmed ambient telemetry glow, added direct `Reviews` nav link, and added Guest/Real-Email Review UI (SMTP-ready).

## [1.2.27.12.26] — MNC-Grade Core Rebuild, Graphify AST, Bundled Context7 MCP & 5-Page Website
- **86% Core Bloat Cut:** Stripped legacy M0–M10 JSON bureaucracy stampers, duplicate task trackers, and 100+ milestone reports; consolidated onto a lean Python 3.11+ stdlib core (`init`, `prime`, `backlog`, `remember`/`recall`, `design`, `prompt`, `doctor`) with deterministic 5-layer DLP secret firewall (`secrets_guard.py`) and dual privacy modes (`external` | `enterprise`).
- **Real MNC SDLC Mega Prompts:** Rebuilt `planning.md` (Open-Minded Dreamer, ISO/IEC/IEEE 29148), `resourcing.md` (Skeptical Bargainer, TELOS + FMEA + Options A/B/C + SRS), and `stitch.md` (Anti-Slop fallback).
- **Complete 14-Skill Department Suite + Bundled MCP:** Added `holocube-resourcing`, `holocube-deploy`, `holocube-maintenance`, `holocube-override` (10-min hackathon bypass), `holocube-graph` (Graphify Tree-sitter AST), `holocube-docs` (bundled `mcp_config.json` for Context7 MCP), plus Paranoid QA Gate 0 Environment Triage.
- **Native Antigravity Packaging:** Added native `hooks.json`, `mcp_config.json`, `assets/logo.svg`, and Windows `cygpath -m` path resolution in `hooks/session-start` (verified with `agy plugin validate .` and external-repo E2E tests).
- **5-Page Website Revamp:** Shipped `/` (interactive 4-tab simulator, 8-department Agile loop, 1-vs-14 matrix, Guest/Email Review UI), `/departments`, `/tutorial`, `/security`, and `/api-reference` in `#38BDF8` cube-logo blue.

## [1.0.25.12.26 / M13] — Queen-Bee Hive Coordinator, 3-Tier Router, 4-Step Memory Distillation & Video Vision
- Implemented native zero-dependency Queen-Bee Hierarchical Hive coordinator (`core/tools/holocube_cli/hive_ops.py`: `holocube hive route|plan|assign|complete-slice|status`) with automatic Fast Lane vs. Hive Mode classification, disjoint `owned_paths` collision blocking, and strict worker edit boundary enforcement.
- Added 4-step memory distillation (`holocube distill`: `RETRIEVE -> JUDGE -> DISTILL -> CONSOLIDATE`) promoting durable close-notes from closed backlog tasks into `.holocube/memory/` and compacting closed tasks.
- Authored `skills/holocube-hive/SKILL.md` and `skills/holocube-watch/SKILL.md` (token-disciplined video & screen-recording vision with untrusted-evidence guardrails), plus read-only `ffmpeg` and `yt-dlp` probes in `runtime_detect.py`.
- Upgraded local CEO Cockpit (`dashboard_ops.py`) with the **Queen-Bee Hives & Mission Control** autonomy dial and 1-click "Take Back Control" prompt.
- Added M13 conformance suite (`tests/run_m13_conformance.py`).

## [1.0.25.12.26] — M12: Rich External Mega Prompts, Stack Strix Playbooks, Optional Tool Probes & Local CEO Cockpit
- Upgraded `handover mega-prompt` with department-specific External Chatbot questioning rubrics (`core/templates/mega-prompts/{planning,resourcing,marketing,mediator}.md`) and mandatory return-envelope instructions.
- Added `holocube handover parse-inbound --reply-file <md>` to extract and strictly validate fenced `holocube_envelope_v1` JSON blocks from pasted external chatbot replies (rejecting cross-project envelopes and malformed JSON fail-closed).
- Added 4 stack-specific Sidebar-Powered Strix security playbooks (`resources/security-playbooks/stacks/{nextjs_react,fastapi_django,supabase_firebase,llm_agentic}.md`) and read-only optional tool probes (`agent-reach`, `agent-browser`, `docker`, `uv`) in `runtime_detect.py`.
- Built zero-dependency, XSS-safe, loopback-only local CEO & QA HTML Cockpit (`holocube dashboard export` and `holocube dashboard serve`) with 1-click External Mega Prompt copy buttons.
- Stamped version `1.0.25.12.26` across `core/version.json` and all multi-harness plugin manifests (`.antigravity-plugin/`, `.claude-plugin/`, `.codex-plugin/`) and added M12 conformance suite (`tests/run_m12_conformance.py`).

## [1.0.0-rc.2 / M11] — Native Multi-Harness Plugin, Elephant-Goldfish Brains, Anti-Slop UI/UX Engine & Token-Safe Coding Memory
- Added native multi-harness plugin packaging (`.antigravity-plugin/plugin.json`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json`) and zero-fork cross-platform `SessionStart` hooks (`hooks/hooks.json`, `hooks/run-hook.cmd`, `hooks/session-start`) honoring `.holocube-engine-repo`.
- Authored Tier-0 auto-router (`skills/using-holocube/SKILL.md`) enforcing `D-07` sidebar token protection (External Chatbots own Planning/Resourcing/Marketing/Mediation; IDE sidebar owns repo-touching execution) and department `SKILL.md` playbooks (`holocube-design-spec`, `holocube-dev-implement`, `holocube-qa-verify`, `holocube-openspec`, `holocube-planning-handover`).
- Created 9 Elephant-Goldfish fresh-subagent reviewer personas under `agents/` (including `code_goldfish_reviewer.md` and `qa_counterevidence_judge.md`), 3 review rubrics under `resources/standards/`, and 4 Sidebar-Powered Strix offensive security playbooks under `resources/security-playbooks/` (zero extra `LLM_API_KEY`).
- Integrated pure Python stdlib BM25 UI/UX Design System Engine (`core/tools/holocube_cli/design_ops.py` + `ui_design_engine/`, `holocube design system` & `holocube design stacks`).
- Implemented Beads-inspired zero-dependency task DAG & durable project memory engine (`core/tools/holocube_cli/task_memory.py`: `holocube prime`, `holocube backlog`, `holocube remember`, `holocube recall`).
- Extended `lifecycle.py` and `release_ops.py` to package and SHA-256 verify the complete plugin bundle (`core/`, `skills/`, `agents/`, `resources/`, `hooks/`, `.antigravity-plugin/`, `.claude-plugin/`, `.codex-plugin/`).
- Added M11 conformance suite (`tests/run_m11_conformance.py`).

## [1.0.0-rc.1] — M10: Production Hardening & Release Readiness
- Added reproducible Release Candidate builder and supply-chain verifier (`holocube release build`, `holocube release verify`) with deterministic ZIP timestamps, Zip Slip / symlink rejection, SHA-256 manifest verification, and secret/personal-path leak scanning.
- Added safe `.zip` release-archive installation/updating and `holocube repair` (quarantining modified managed files while preserving `company/`, `projects/`, and `backups/` and cleaning stale `.staging-*` directories).
- Removed 593 lines of unreachable duplicate command dispatch code in `cli.py`.
- Added M10 conformance suite covering security hardening, archive traversal attacks, concurrency, performance thresholds, and the full 24-step end-to-end disposable user journey.
- Added `HOLOCUBE-v1.0-QUICK-START.md`, `HOLOCUBE-v1.0-RELEASE-NOTES.md`, `PROJECT-SUMMARY.md`, `PROJECT-HISTORY.md`, and complete M10 audit, threat-model, compatibility, and release-gate reports.
- **Status:** Verified v1.0 Release Candidate (`CEO_UAT = DEFERRED_BY_CEO / PENDING_CEO_REVIEW`).

## [0.9.0-m9] — M9: Deployment, Maintenance & SecOps Operational Completion
- Implemented `deploy` (`env-register`, `readiness`, `execute`, `handover-maintenance`), `maint` (`status`, `open`, `log`, `handover-planning`, `close`), and `secops` (`create`, `transition`, `status`).
- Enforced Maintenance dormancy across all lifecycle transitions, exact 5-member Emergency Security Committee, DEFCON1→DEFCON3 10-state SecOps lifecycle, explicit CEO Todd invocation, Development-owned remediation, dual QA+SecOps verification, and honest monitoring posture.

## [0.8.0-m8] — M8: End-to-End SDLC Orchestration & Ed25519 CEO Auth
- Implemented `workflow` orchestration engine connecting all 11 departments with pause/resume/interrupt/recover/cancel lifecycle and asymmetric Ed25519 CEO authorization verification via native OpenSSH `ssh-keygen`.

## [0.7.0-m7] — M7: Department Operationalization
- Operationalized all 11 canonical departments under 15-point machine-validated operating contracts (`dept`).

## [0.6.0-m6] — M6: Integrated Pilot & Targeted Security Remediation
- Completed integrated disposable pilot, fixed `M6-SEC-01` (cryptographic single-use CEO authorization boundary replacing plain CLI flags) and `M6-INT-01` (read-only QA audit window).

## [0.5.0-m5] — M5: Installation, Updates, Uninstallation & Diagnostics
- Implemented staged transactional `install`, `update` (4-way customization quarantine + verified rollback), `uninstall` (default preserves user data), and strictly read-only `diag`.

## [0.4.0-m4] — M4: Version Branching, Specialist Divisions & Guard Hardening
- Implemented `version-branch`, `specialist`, `task`, and application-level `guard exec-checked`.

## [0.3.0-m3] — M3: Handover System, Operational Guard & Reusable Skills
- Implemented structured handover envelopes, external Mega Prompt generation, `guard`, and `skill` engine.

## [0.2.0-m2] — M2: SIRRP & Recovery Engine
- Implemented persistent SIRRP transaction journals, crash reconciliation, and `recover` operations.

## [0.1.0-m1] — M1: Four-Zone Storage, Umbrella Ledger & Hardened Backups
- Implemented four-zone global storage (`core/`, `company/`, `projects/`, `backups/`), hash-chained Zone 3 Umbrella Ledger, and 5-layer sanitized Zone 4 backups with Level 3 `test-restore`, `restore`, and staged `prune`.

## [0.0.1-m0] — M0: Foundation, Schemas & Conformance Harness
- Established repository layout, `.holocube-engine-repo` sentinel, strict duplicate-key JSON parsers (Python + Node), runtime compatibility manifest, and TOCTOU-hardened path safety.
