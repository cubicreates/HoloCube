# Holocube — Phase 1 Canonical Architecture Blueprint (v1.0)

**Status:** LOCKED (`D-00` through `D-25`)  
**Product, Repository & CLI Identity:** `holocube`  
**Implementation Roadmap:** `M0` (Foundation, Schemas & Conformance Harness) → `M1` (Storage, Ledger, Backups & Secret Guard) → `M2` (SIRRP Engine) → `M3` (Handover Engine, Router & Core SDLC Skills) → `M4` (Specialist Divisions, Stitch, Multiverse & Brownfield) → `M5` (Platform Adapters & Transactional Installer) → `M6` (Pilot, Live Surface Verification & CEO UAT).

## 1. Locked Decision Summary (`D-00`–`D-25`)
- **`D-00` Identity:** `holocube` everywhere (`RocketSingh` is legacy workspace directory naming only).
- **`D-01` SRS Reconciliation:** Non-material technical adjustments in-IDE with CEO approval + `SRS-AMENDMENTS.md`; material scope/cost/feasibility/security changes return to external Planning/Resourcing or Mediation.
- **`D-02` Brownfield Onboarding:** Joint non-destructive audit by Development Head + isolated QA baseline check before routing.
- **`D-03` Multiverse Records:** Version-specific docs live in `<repo>/.holocube/` per version; one canonical branch-independent **Umbrella Project Ledger** lives in `<HOLOCUBE_HOME>/projects/<slug>--<project_id>/ledger/` with read-only portable branch snapshots.
- **`D-04` Autonomous Handoff:** Automates in-IDE loops between external courier handovers, MVP feedback, UAT acceptance, and production release sign-off.
- **`D-05` Project Docs & Backups:** `<repo>/.holocube/` for project records; independent verified backups in `<HOLOCUBE_HOME>/backups/`.
- **`D-06` Global Separation:** Updater-managed `core/` separated from CEO-owned `company/`, live `projects/`, and `backups/`.
- **`D-07` External-First Departments:** Planning, Resourcing, Marketing, and Mediation remain external-first across `Mini`, `Medium`, and `Mega` projects.
- **`D-08` Verification Independence:** QA (read-only default) and SecOps (incident-scoped least privilege) require context isolation, permission isolation, and protected-file integrity verification.
- **`D-09` & `D-10` Helper Runtimes:** Python 3.11+ stdlib primary engine + Node.js active LTS Tier-0 safety fallback + OS wrappers, governed by `runtime-compatibility.json`; zero silent installs.
- **`D-11` Progressive Disclosure:** Lean Tier 0 Router + Tier 1 on-demand `SKILL.md` + Tier 2 lazy templates/policies.
- **`D-12` Host Permission Ceiling:** OS/platform sandboxes are respected and probed non-destructively; limitations are disclosed honestly.
- **`D-13` SIRRP Mandate:** Pre-op dirty-worktree stash + `fsync`ed journal, 4-phase step markers, honest exact/compensated/forward recovery, distinct rollback vs. recovery quarantine, and 5-step crash-safe archival.
- **`D-14` Backup Hygiene:** Reproducible dependency exclusions (`node_modules`, `.venv`, caches), 5-layer secret defense (denylist, allowlist, content scan, structured redaction, fail-closed quarantine), and SHA-256 hash-chained manifests.
- **`D-15` Complexity-Scaled Rigor:** `Mini`, `Medium`, and `Mega` scale documentation granularity without dropping accountability, verification, or history.
- **`D-16`–`D-25` Technical Architecture:** Polyglot single repo with `.holocube-engine-repo` guard (`D-16`), 4-zone storage & Level 3 restore testing (`D-17`), 6-class policy precedence `A`–`F` & 7-point Accountability Contract (`D-18`), Fenced Strict JSON `holocube_envelope_v1` + 2-stage validation (`D-19`), manifest-driven CLI & 3-axis outcome reporting (`D-20`), full SIRRP state machine (`D-21`), surface-specific platform adapters (`D-22`), optional per-payload-consented Stitch integration (`D-23`), ownership-aware surgical installer/updater/uninstaller (`D-24`), and 16-domain test strategy + 10 auditable release gates (`D-25`).

## 2. Repository Directory Responsibilities
- `core/schemas/` — Canonical JSON schemas & declarative manifests (`runtime-compatibility.json`, `cli-contract.json`). *(Implemented in M0)*
- `core/tools/holocube_cli/` — Python 3 stdlib primary CLI. *(M0 foundation implemented; M1–M5 subcommands added in M1–M5)*
- `core/tools/fallback_node/` — Node.js LTS Tier-0 safety fallback (`strict_json.mjs` + subset CLI). *(M0 foundation implemented)*
- `core/tools/wrappers/` — OS wrappers (`holocube.cmd`, `holocube`, `holocube.ps1`). *(M0 implemented)*
- `docs/architecture/` — Canonical blueprint, traceability, and 10-gate waiver governance. *(Implemented in M0)*
- `tests/` — Black-box conformance harness, shared vectors, and 11-field evidence output. *(M0 implemented)*
- `skills/`, `agents/`, `core/departments/`, `core/workflows/`, `core/templates/`, `core/platform-adapters/` — Reserved for `M3`–`M5` implementation.
