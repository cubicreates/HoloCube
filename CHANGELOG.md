# Changelog — Holocube

All notable engineering milestones for **Holocube (`holocube`)** are documented in this file.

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
