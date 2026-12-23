# Holocube M0 — Architecture-to-Implementation Traceability Matrix

## 1. Provenance Audit of `D-14` and `D-15`
During Phase 1 review compression in Batches 1–4, items #14 and #15 from the Phase 1 Authorization baseline (`Section 3`) were grouped under the `D-00–D-13` summary row. In the final Phase 1 Closure Register, both were restored as explicit standalone locked decisions:
- **`D-14` (Backup Hygiene):** Traces directly to Phase 1 Authorization §3 item #14 (*"Backup exclusions, secret redaction and integrity verification are mandatory"*) and Blueprint §11 / `D-17` / `D-20`. Enforced in M0 via `cli-contract.json` (`backup` command specification) and `test-evidence-record.schema.json`, with full engine implementation scheduled in **M1**.
- **`D-15` (Complexity-Scaled Rigor):** Traces directly to Phase 1 Authorization §3 item #15 (*"Mini, Medium and Mega projects receive appropriately scaled documentation without removing accountability requirements"*) and Blueprint §3.2 / §6 / `D-18` / `D-19`. Enforced in M0 via `handover-envelope.schema.json` (`project_classification` conditional rules) and `accountability-contract.schema.json` (mandatory 7-point contract for all tiers), with full department skill templates scheduled in **M3**.

## 2. Complete `D-00`–`D-25` & M0 Deliverable Traceability

| Decision / Scope | Blueprint Ref | M0 Implementation Status | Canonical File / Schema Path | Conformance Test ID(s) | Required Verification Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D-00** (Identity `holocube`) | §2, §1 | `IMPLEMENTED_IN_M0` | `.holocube-engine-repo`, `core/version.json`, `README.md` | `M0-REPO-01`, `M0-CLI-01` | Version command & sentinel JSON match `holocube` |
| **D-01** (2-tier SRS changes) | §3.1 | `DEFERRED_TO_M3` | `core/schemas/handover-envelope.schema.json` *(repair/reconciliation support)* | `M0-SCHEMA-01..06` | Handover schema validates reconciliation envelopes |
| **D-02** (Brownfield joint audit) | §3.2 | `DEFERRED_TO_M4` | `docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md` | `N/A (M4)` | Deferred to M4 |
| **D-03** (Multiverse & Ledger) | §3.3, §4.2 | `DEFERRED_TO_M1_M4` | `core/schemas/cli-contract.json` (`ledger`, `version`) | `M0-CLI-05` | CLI honestly exits `30` (`MILESTONE_NOT_YET_IMPLEMENTED`) |
| **D-04** (Autonomous Handoff) | §3.4, §4.3 | `DEFERRED_TO_M3` | `core/schemas/accountability-contract.schema.json` | `M0-SCHEMA-09..10` | Contract schema validates recipient & gate criteria |
| **D-05** (`.holocube/` & backups) | §3.5, §4.2 | `DEFERRED_TO_M1` | `core/schemas/cli-contract.json` (`project`, `backup`) | `M0-CLI-05` | CLI honestly exits `30` (`MILESTONE_NOT_YET_IMPLEMENTED`) |
| **D-06** (`core/` vs `company/`) | §3.6, §4.2 | `DEFERRED_TO_M5` | `core/schemas/cli-contract.json` (`install`, `update`, `uninstall`) | `M0-CLI-05` | CLI honestly exits `30` (`MILESTONE_NOT_YET_IMPLEMENTED`) |
| **D-07** (External AI envelopes) | §3.7, §4.3 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/handover-envelope.schema.json` | `M0-SCHEMA-01..06` | Conditional outbound/inbound/repair schema vectors |
| **D-08** (QA/SecOps isolation) | §3.8, §4.3 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/accountability-contract.schema.json`, `core/schemas/platform-evidence-register.schema.json` | `M0-SCHEMA-09..12` | Schema requires forbidden actions & isolation evidence |
| **D-09** (Python + Node Tier-0) | §3.9, §4.4 | `IMPLEMENTED_IN_M0` | `core/tools/holocube_cli/`, `core/tools/fallback_node/`, `core/tools/wrappers/` | `M0-RT-01..04`, `M0-CLI-06` | Python & Node runtimes probed; Node `exit 78` on non-Tier-0 |
| **D-10** (Maintained runtime manifest) | §3.10, §4.4 | `IMPLEMENTED_IN_M0` | `core/schemas/runtime-compatibility.json`, `runtime_detect.py` | `M0-RT-01..04` | Probed Python 3.13.5 & Node 22.18.0 against manifest |
| **D-11** (Progressive disclosure) | §3.11, §4.3 | `DEFERRED_TO_M3` | `docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md` | `N/A (M3)` | Deferred to M3 |
| **D-12** (Host sandbox honesty) | §3.12, §4.5 | `IMPLEMENTED_IN_M0` | `core/tools/holocube_cli/paths.py`, `errors.py` | `M0-PATH-06..10` | Real host symlink `WinError 1314` reported as `BLOCKED` |
| **D-13** (SIRRP mandate) | §3.13, §4.4 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/sirrp-journal.schema.json` | `M0-SCHEMA-07..08` | Journal schema enforces states & verification evidence |
| **D-14** (Backup hygiene) | §3.14, §4.2 | `DEFERRED_TO_M1` | `core/schemas/cli-contract.json` (`backup`) | `M0-CLI-05` | Contract defines backup hygiene; engine in M1 |
| **D-15** (Complexity-scaled rigor) | §3.15, §4.3 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/handover-envelope.schema.json` | `M0-SCHEMA-03..04` | Enforces `Mini\|Medium\|Mega` after Planning |
| **D-16** (Polyglot single repo + sentinel) | §4.A, §4.1 | `IMPLEMENTED_IN_M0` | `.holocube-engine-repo`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `CONTRIBUTING.md` | `M0-REPO-01..03`, `M0-PATH-05` | Sentinel valid; `forbid_engine_repo` blocks customer init |
| **D-17** (4-zone storage & ledger) | §4.2 | `DEFERRED_TO_M1` | `core/schemas/cli-contract.json` | `M0-CLI-05` | Deferred to M1 |
| **D-18** (Dept contracts & precedence) | §4.3 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/accountability-contract.schema.json` | `M0-SCHEMA-09..10` | 7-point contract schema validated |
| **D-19** (Strict JSON & envelope) | §4.D, §4.E | `IMPLEMENTED_IN_M0` | `strict_json.py`, `strict_json.mjs`, `handover-envelope.schema.json` | `M0-JSON-01..12`, `M0-SCHEMA-01..06` | Python & Node reject identical duplicate-key vectors |
| **D-20** (CLI contract & 3-axis output) | §4.C | `IMPLEMENTED_IN_M0` | `cli-contract.json`, `cli-output.schema.json`, `output.py`, `output.mjs` | `M0-CLI-01..06`, `M0-SCHEMA-13..14` | All CLI responses validate against `cli-output.schema.json` |
| **D-21** (SIRRP state schema) | §4.D | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/sirrp-journal.schema.json` | `M0-SCHEMA-07..08` | Quarantined & compensated states schema-validated |
| **D-22** (Platform evidence schema) | §4.5 | `SCHEMA_DEFINED_M0_ENGINE_DEFERRED` | `core/schemas/platform-evidence-register.schema.json` | `M0-SCHEMA-11..12` | Surface-specific evidence schema validated |
| **D-23** (Stitch integration) | §4.6 | `DEFERRED_TO_M4` | `docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md` | `N/A (M4)` | Deferred to M4 |
| **D-24** (Installer/Updater/Uninstaller) | §4.7 | `DEFERRED_TO_M5` | `core/schemas/cli-contract.json` (`install`, `update`, `uninstall`) | `M0-CLI-05` | Deferred to M5 |
| **D-25** (11-field evidence & 10 gates) | §4.G, §5 | `IMPLEMENTED_IN_M0` | `test-evidence-record.schema.json`, `TEN-GATE-WAIVER-MATRIX.md`, `tests/run_conformance.py` | `M0-SCHEMA-11`, `tests/evidence/m0-conformance-evidence.json` | Evidence bundle self-validates against 11-field schema |
| **M0 Scope 4.F** (TOCTOU Path Safety) | §4.F | `IMPLEMENTED_IN_M0` | `core/tools/holocube_cli/paths.py` | `M0-PATH-01..10` | Spaces, Unicode, traversal, UNC, case, hardlink, junction, symlink, TOCTOU |
