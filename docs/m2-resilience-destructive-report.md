# Holocube — M2 Resilience & Destructive Testing Report

**Milestone:** `M2` (`0.3.0-m2`)  
**Host Surface:** Windows 11 (`10.0`, Non-Elevated, Developer Mode ON) / Python `3.13.5` / Node.js `v22.18.0`  
**Evidence Bundle:** `tests/evidence/m2-conformance-evidence.json`

| Fault / Attack Scenario | Test ID | Injected Fault / Condition | Verified Behavior | Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **Window 1: Partial Stash Crash** | `M2-CRASH-01` | Leftover `.stash-prep-manifest.json` in `runtime/stash/` | Blocks new `sirrp begin` (`exit 30`); `sirrp reconcile` quarantines residue to `forensics/`, workspace untouched | **PASS** |
| **Window 2: Abrupt Kill + Dirty Git Worktree** | `M2-CRASH-02` | Modified tracked file, extra file, `.hc_tmp_crash99` mid-step over dirty Git worktree | `sirrp reconcile` quarantines `.hc_tmp_*`; `recover rollback` preserves forensics and restores exact pre-op dirty worktree (`ROLLED_BACK_EXACT_VERIFIED`) | **PASS** |
| **Window 3: Spawn Ambiguity (`INTENT_RECORDED`)** | `M2-CRASH-03` | Non-idempotent step stuck at `INTENT_RECORDED` on crash | `recover inspect` reports `UNCERTAIN_MANUAL_DECISION_REQUIRED`; auto-rollback refuses (`exit 30`) without `--confirm-uncertain` | **PASS** |
| **Window 5: Failure During Rollback** | `M2-CRASH-04` | `--simulate-fail` during `recover rollback` | Transitions to `ROLLBACK_FAILED_QUARANTINED` (`exit 10`), protects Zone 4 snapshot from `backup prune`, blocks new `sirrp begin` (`exit 30`) | **PASS** |
| **Window 6: Failure During Forward Recovery** | `M2-CRASH-05` | Failing `--verify-cmd` during `recover forward` | Transitions to `RECOVERY_FAILED_QUARANTINED` (`exit 10`); passing `--verify-cmd` reaches `RECOVERED_FORWARD_VERIFIED` | **PASS** |
| **Window 7: Mid-Archival Crash** | `M2-CRASH-06` | Active journal left in `ARCHIVING_TERMINAL` | `sirrp reconcile` finishes archival idempotently to `completed/` and removes active journal | **PASS** |
| **Domain 14: SQLite DDL & Multi-Plane Deployment** | `M2-RECOVER-01` | Live SQLite DDL tables + active `db_schema` deployment plane | `recover rollback` refuses exact claim and terminates honestly as `RECOVERED_COMPENSATED_DISCLOSED` | **PASS** |
| **Journal Lie & Corrupt Journal** | `M2-RECOVER-02` | `CHECKPOINTED` journal over drifted disk, then truncated JSON | Detects `JOURNAL_CLAIMS_CHECKPOINTED_BUT_WORKSPACE_DRIFTED` and `CORRUPTED_STATE_DETECTED`; `recover restore --clear-quarantine` restores from Zone 4 checkpoint | **PASS** |
| **Repeated Recovery Block** | `M2-RECOVER-03` | Re-run `recover rollback` / `forward` on terminal `tx_id` | Exits `20` (`TX_ALREADY_TERMINAL`) without mutating files | **PASS** |
| **Pause Boundary Drift** | `M2-SIRRP-02` | Mutate file while `PAUSED_AT_SAFE_BOUNDARY` | `sirrp resume` blocks with `exit 20` (`SAFE_BOUNDARY_DRIFT_DETECTED`) | **PASS** |
| **Path Traversal & Symlink Escape** | `M2-SEC-01` | `--tx-id ../../evil` and workspace `os.symlink` escape | Blocked with `INVALID_TX_ID` (`exit 10`) and `REPARSE_POINT_DETECTED` (`exit 40`) | **PASS** |
