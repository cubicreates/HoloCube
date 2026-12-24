# Holocube M1 — Architecture-to-Implementation Traceability Matrix

**Milestone:** `M1` (`0.2.0-m1`) — Four-Zone Storage, Umbrella Ledger & Hardened Backups  
**Authoritative Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`D-00`–`D-25`)

| Decision / Scope | Blueprint Ref | M1 Status | Canonical File / Schema Path | Conformance Test ID(s) | Verification Evidence Summary |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D-00** (`holocube` identity) | §2, §1 | `IMPLEMENTED_IN_M0_PRESERVED_M1` | `.holocube-engine-repo`, `core/version.json`, `storage.py` | `M0-REPO-01`, `M1-ZONE-02` | `%LOCALAPPDATA%\holocube` / `~/.holocube` & CLI `holocube` |
| **D-03** (Umbrella Ledger + Version records) | §3.3, §4.2 | `IMPLEMENTED_IN_M1` *(branch CLI in M4)* | `ledger.py`, `storage.py`, `ledger-event.schema.json`, `project-identity.schema.json` | `M1-VER-01..02`, `M1-LEDGER-01..06` | Hash-chained `events.jsonl`, cross-host lock, torn-tail recovery, independent major versions |
| **D-05** (`.holocube/` & Zone 4 backups) | §3.5, §4.2 | `IMPLEMENTED_IN_M1` | `storage.py`, `backup.py`, `backup-manifest.schema.json` | `M1-PROJ-01..04`, `M1-BACKUP-01..06` | Project-local `.holocube/` + isolated Zone 4 snapshots & restore |
| **D-06** (`core/` vs `company/` isolation) | §3.6, §4.2 | `IMPLEMENTED_IN_M1` | `storage.py` (`ensure_global_zones`) | `M1-ZONE-01`, `M1-ZONE-03` | 4-zone separation; CEO files in `company/` never overwritten |
| **D-09 / D-10** (Python + Node Tier-0 parity) | §3.9, §3.10 | `EXTENDED_IN_M1` | `cli-contract.json`, `fallback_node/m1_tier0.mjs`, `fallback_node/cli.mjs` | `M1-PARITY-01..02` | Node<->Python M1 Tier-0 parity + honest `exit 78` on Python-only ops |
| **D-13 / D-21** (SIRRP checkpoints for risky M1 ops) | §3.13, §4.4 | `M1_INTERNAL_HELPERS` *(public `sirrp` CLI in M2)* | `op_journal.py`, `backup.py` (`restore`, `prune`), `storage.py` (`migrate`) | `M1-PROJ-04`, `M1-BACKUP-05..06` | Schema-valid SIRRP v1.1 journals + Class `S1` dirty-worktree stash |
| **D-14** (5-layer backup hygiene & chains) | §3.14, §4.2 | `IMPLEMENTED_IN_M1` | `secrets_guard.py`, `backup.py`, `backup-manifest.schema.json` | `M1-BACKUP-01..03` | Denylist, cache exclusions, redaction, fail-closed quarantine, SHA-256 chains |
| **D-16** (Engine repo guard preserved) | §4.A, §4.1 | `IMPLEMENTED_IN_M0_EXTENDED_M1` | `paths.py`, `storage.py`, `m1_tier0.mjs` | `M0-PATH-05`, `M1-ZONE-04` | `project init` blocked inside `D:\Github\RocketSingh` (`exit 30`) |
| **D-17** (4-zone storage, anchors, Level 3, prune) | §4.2 | `IMPLEMENTED_IN_M1` | `storage.py`, `ledger.py`, `backup.py` | `M1-ZONE-01..04`, `M1-BACKUP-03..06` | External anchors, Level 3 `test-restore`, `LAST_KNOWN_GOOD_PROTECTED` prune |
| **D-19 / D-20** (Strict JSON & 3-axis CLI) | §4.C, §4.E | `IMPLEMENTED_IN_M0_EXTENDED_M1` | `strict_json.py`, `cli.py`, `cli-output.schema.json` | `M0-JSON-*`, `M1-SCHEMA-01..04` | All M1 CLI responses conform to `cli-output.schema.json` |
| **D-25** (11-field evidence) | §4.G, §5 | `IMPLEMENTED_IN_M1` | `tests/run_m1_conformance.py`, `tests/evidence/m1-conformance-evidence.json` | `M1-*` | Self-validated against `test-evidence-record.schema.json` |
| **M2–M6 Scope** (`sirrp`, `recover`, `handover`, `guard`, `version-branch`, `install/update/uninstall/diag`) | §5 | `DEFERRED` (`exit 30`) | `core/schemas/cli-contract.json` | `M0-CLI-01`, `M0-CLI-03` | All M2–M5 commands remain `currently_implemented: false` |
