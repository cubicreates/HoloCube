# Holocube Recovery Engine Architecture (`D-13`, `D-21`, Domain 14)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.3.0-m2`)  
**Schema:** `core/schemas/recovery-report.schema.json` (v1.0)  
**Engine:** `core/tools/holocube_cli/recovery.py`

---

## 1. Three-Way Reality Inspection (`holocube recover inspect`)
The Recovery Engine **never** assumes a SIRRP journal accurately reflects disk or external reality. Before any recovery action, `recover inspect` verifies:
1. **Journal & Stash Integrity:** Strictly parses and schema-validates every journal in `runtime/journals/` and `quarantined/`, and verifies every file in `runtime/stash/<tx_id>/files/` against `dirty-manifest.sha256.json`.
2. **Live Filesystem & Git Reality:** Re-computes `workspace_tree_sha256`, detects orphaned `.hc_tmp_*` files, checks `git rev-parse HEAD` & `git status --porcelain`, and flags `JOURNAL_CLAIMS_CHECKPOINTED_BUT_WORKSPACE_DRIFTED` if a `CHECKPOINTED` journal disagrees with disk files.
3. **Zone 4 & Zone 3 Checkpoints:** Discovers the latest integrity-verified Zone 4 backup snapshot (`_verify_single_snapshot`).
4. **External Planes (Domain 14):** Supports read-only SQLite inspection (`--db-sqlite`, opening `mode=ro` to detect non-transactional DDL/migrations) and multi-plane deployment JSON inspection (`--deployment-state`).

`recover inspect` classifies state deterministically into one of: `CLEAN_NO_RECOVERY_NEEDED`, `RECOVERABLE_EXACT_ROLLBACK`, `RECOVERABLE_COMPENSATED`, `RECOVERABLE_FORWARD`, `UNCERTAIN_MANUAL_DECISION_REQUIRED`, `UNRECOVERABLE_QUARANTINED`, or `CORRUPTED_STATE_DETECTED`.

---

## 2. Recovery Safeguards & Operations
- **Pre-Recovery Forensics First:** `recover rollback`, `recover forward`, and `recover restore` **always** archive the current workspace files, SHA-256 manifest, and journal copy into Class `S1` `.holocube/runtime/forensics/` **before** modifying any workspace file.
- **Refusal on Uncertainty & Repeated Recovery:**
  - `UNCERTAIN_MANUAL_DECISION_REQUIRED` blocks automatic destructive rollback/forward recovery (`exit 30` `RECOVERY_UNCERTAIN_CONFIRM_REQUIRED`) unless `--confirm-uncertain` is explicitly provided.
  - Already-terminal transactions in `completed/` block repeated recovery (`exit 20` `TX_ALREADY_TERMINAL`).
- **Evidence-Verified Rollback (`recover rollback`):** Restores exact pre-op baseline files (including pre-existing dirty Git worktree & untracked files), removes mid-tx added files (preserved in `forensics/`), verifies post-rollback `workspace_tree_sha256 == pre_op_baseline` and optional `--verify-cmd`. Terminates as `ROLLED_BACK_EXACT_VERIFIED` only when zero irreversible side effects exist; otherwise discloses **`RECOVERED_COMPENSATED_DISCLOSED`** with populated `irreversible_side_effects[]`. If baseline verification or rollback verification fails, transitions to **`ROLLBACK_FAILED_QUARANTINED`** (`journals/quarantined/`) and exits `10`.
- **Verified Forward Recovery (`recover forward`):** Requires `--verify-cmd`; transitions to `RECOVERED_FORWARD_VERIFIED` on pass or **`RECOVERY_FAILED_QUARANTINED`** (`exit 10`) on failure.
- **Checkpoint Restore (`recover restore`):** Automatically selects the latest verified Zone 4 snapshot (or `--snapshot-id`), requires `--clear-quarantine` when unresolved/quarantined/corrupt journals exist, preserves forensics, restores files, and verifies post-restore SHA-256 digests.
