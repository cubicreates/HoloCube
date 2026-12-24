# Holocube M2 — Architecture-to-Implementation Traceability Matrix

**Milestone:** `M2` (`0.3.0-m2`) — SIRRP & Recovery Engine  
**Authoritative Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`D-00`–`D-25`)

| Decision / Scope | Blueprint Ref | M2 Status | Canonical File / Schema Path | Conformance Test ID(s) | Verification Evidence Summary |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **D-13 / D-21** (SIRRP state machine, Class `S1` stash, 4-phase steps, 5-step archival) | §3.13, §4.4 | `IMPLEMENTED_IN_M2` | `sirrp.py`, `op_journal.py`, `sirrp-journal.schema.json` | `M2-SIRRP-01..03`, `M2-CRASH-01..06` | All 7 crash windows, pause/resume drift, abort, and 5-step archival verified |
| **D-21** (Recovery engine: reality inspect, exact/compensated/forward, quarantine) | §4.4, §5 | `IMPLEMENTED_IN_M2` | `recovery.py`, `recovery-report.schema.json` | `M2-SCHEMA-01`, `M2-RECOVER-01..03`, `M2-CRASH-02..05` | 3-way reality inspect, SQLite/deployment compensation, distinct rollback/recovery quarantine |
| **D-09 / D-10** (Node Tier-0 SIRRP subset + `exit 78`) | §3.9, §3.10 | `EXTENDED_IN_M2` | `cli-contract.json`, `m2_tier0.mjs`, `cli.mjs` | `M2-PARITY-01..02` | Node<->Python SIRRP interop + `exit 78` on Python-only ops |
| **D-14 / D-17** (Quarantined SIRRP snapshot protection in Zone 4 prune) | §3.14, §4.2 | `EXTENDED_IN_M2` | `op_journal.py` (`find_referenced_snapshot_ids`) | `M2-CRASH-04` | `backup prune` protects snapshots referenced by `journals/quarantined/` |
| **D-16 / D-20** (Path safety, `tx_id` traversal block, engine-repo guard, 3-axis CLI) | §4.1, §4.C | `IMPLEMENTED_IN_M0_EXTENDED_M2` | `sirrp.py`, `recovery.py`, `cli.py` | `M2-SEC-01`, `M2-SCHEMA-02` | `INVALID_TX_ID`, `REPARSE_POINT_DETECTED`, `ENGINE_REPO_GUARD_TRIGGERED` |
| **Ten-Gate Gate 7 & 8** (Waiver disclosure, never claim unverified rollback) | `TEN-GATE-WAIVER-MATRIX.md` | `IMPLEMENTED_IN_M2` | `sirrp.py`, `recovery.py` | `M2-SIRRP-03`, `M2-CRASH-04..05` | `WAIVED_BY_CEO_DISCLOSED` & quarantined failure states verified |
| **M3–M6 Scope** (`handover`, `guard`, `version-branch`, `install/update/uninstall/diag`) | §5 | `DEFERRED` (`exit 30`) | `core/schemas/cli-contract.json` | `M0-CLI-01` | All M3–M5 commands remain `currently_implemented: false` |
