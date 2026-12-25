# Holocube v1.0 Release Notes (`1.0.0-rc.1`)

**Product:** Holocube (`holocube`)  
**Release Candidate Version:** `1.0.0-rc.1`  
**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Decision Status:** Verified v1.0 Release Candidate — General Availability requires separate explicit CEO authorization (`CEO_UAT = DEFERRED_BY_CEO / PENDING_CEO_REVIEW`).

---

## 1. Highlights

Holocube `1.0.0-rc.1` consolidates Milestones M0 through M10 into a single, zero-dependency, deterministic virtual software engineering organization engine:

- **Four-Zone Storage & Umbrella Ledger:** Strict separation of `core/`, `company/`, `projects/`, and `backups/`, with hash-chained `events.jsonl`, cross-host locks, torn-tail recovery, and Multiverse version isolation.
- **Hardened Backups & SIRRP Recovery:** Five-layer secret guard, external anchors, Level 3 `test-restore`, staged `prune`, persistent SIRRP journals, and crash reconciliation.
- **11 Operational Departments & SDLC Orchestrator:** Machine-validated 15-point department contracts (`Planning`, `Resourcing`, `Design`, `Development`, `QA`, `Deployment`, `Maintenance`, `Marketing`, `SecOps`, `Todd`, `Mediation`), external Mega Prompt courier handovers, and end-to-end `workflow` orchestration.
- **Deployment, Dormant Maintenance & 10-State SecOps:** Environment separation, reference-only secrets, reversible migration + backup gates, SIRRP-protected non-prod rollback, dormant-by-default Maintenance, exact 5-member Emergency Security Committee, DEFCON1→DEFCON3 progression, and dual QA+SecOps verification.
- **Cryptographic CEO Authorization:** Asymmetric Ed25519 public-key verification (via native OpenSSH `ssh-keygen`) plus interactive TTY challenge fallback; single-use, time-limited, target- and operation-bound tokens with replay and revocation enforcement.
- **Transactional Lifecycle & Reproducible Release Packaging:** Staged `install`, `update` (with 4-way customization quarantine and verified rollback), `repair`, safe `uninstall`, strictly read-only `diag`, and deterministic `release build` / `release verify` with Zip Slip and secret-leak protection.

---

## 2. Known Limitations (Honest Disclosure)

1. **Application-Level vs. OS-Level Security:** Holocube's `guard` and CLI authority controls are application-level policies, not an operating-system sandbox.
2. **Platform Live-Testing Scope:** Google Antigravity Desktop App is locally inspected on Windows; Claude Code CLI and OpenAI Codex CLI are `documentation_verified` (not installed on the Windows verification host).
3. **Hardware-Backed Signing:** TPM/FIDO2 hardware signing is not live-tested on this host.
4. **Physical Power-Loss Mid-NTFS Rename:** Controlled process interruption and rollback are live-tested; physical power-loss / kernel crash mid-NTFS rename remains untested.
5. **External Cloud & 24/7 Telemetry:** Live cloud deployments and 24/7 SIEM telemetry are external-infrastructure-dependent and not claimed by Holocube.
6. **CEO UAT:** Remains `DEFERRED_BY_CEO / PENDING_CEO_REVIEW`.
