# Holocube — M10 Storage and Disaster Recovery Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`

---

## 1. Four-Zone Storage Audit Results

| Zone | Path under `<HOLOCUBE_HOME>` | Ownership | Verified Guarantees |
|---|---|---|---|
| **Zone 1** | `core/` | Holocube-managed | SHA-256 manifest verified on install/update/repair/diag; stale `.staging-*` cleaned on repair; removed cleanly by default `uninstall`. |
| **Zone 2** | `company/` | CEO-owned | Created only if absent; never overwritten by `install`, `update`, `repair`, or default `uninstall` (verified in `M10-INST-01` & `M10-E2E-01`). |
| **Zone 3** | `projects/` | Project Umbrella Ledgers | Hash-chained `events.jsonl`, cross-host lock serialization (`M10-PERF-01`), torn-tail recovery (`M1`), read-only portable snapshots (`M1`), Multiverse version isolation (`M4`, `M10-E2E-01`), preserved on uninstall. |
| **Zone 4** | `backups/` | Independent Verified Backups | 5-layer secret guard, manifest hash chain, optional external anchors, Level 3 `test-restore`, SIRRP-journaled `restore`, staged `prune` protecting last known-good backup, update quarantine, preserved on uninstall. |

---

## 2. Actual Recoverability Demonstrated

- **Backup Creation, Verification, Level 3 Test-Restore & Live Restore:** Verified in `M1` (30/30) and end-to-end in `M10-E2E-01` (steps 19–20), modifying `app.txt` in a disposable workspace and restoring it cleanly via SIRRP-journaled `backup restore`.
- **Corrupted Core & Interrupted Staging Recovery:** Verified in `M10-INST-01` via `holocube repair`, restoring tampered `core/version.json`, quarantining the modified copy, and cleaning `.staging-interrupted-test`.
- **Update Failure Rollback:** Verified in `M5`, `M6`, and `M10-E2E-01` (step 22) via `update --simulate-fail`, restoring previous engine files with `rollback_verified=True`.
- **Deployment Rollback:** Verified in `M9-DEPLOY-02` on disposable staging deployment.

---

## 3. Honest NTFS Power-Loss & Kernel-Crash Gap

Holocube uses `write()`, `flush()`, `os.fsync()`, and atomic rename semantics where supported by the OS. Controlled process interruption, torn-tail JSONL recovery, and staged rollback are **live-tested**. However, **actual physical power-loss or kernel-crash recovery mid-NTFS rename** cannot be safely induced on this host and remains an **explicitly documented platform limitation**.
