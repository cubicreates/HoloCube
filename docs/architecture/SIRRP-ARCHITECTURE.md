# Holocube SIRRP Architecture (`D-13`, `D-21`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.3.0-m2`)  
**Schema:** `core/schemas/sirrp-journal.schema.json` (v1.1)  
**Primary Engine:** `core/tools/holocube_cli/sirrp.py` | **Node Tier-0 Subset:** `core/tools/fallback_node/m2_tier0.mjs`

---

## 1. Runtime Layout (`<project>/.holocube/runtime/`)
- `journals/<tx_id>.sirrp.json` — Active, paused, or interrupted transaction journals (`fsync`ed on every state transition).
- `journals/quarantined/<tx_id>.sirrp.json` — Quarantined failed rollback/recovery transactions (`ROLLBACK_FAILED_QUARANTINED`, `RECOVERY_FAILED_QUARANTINED`). Protected from `backup prune` deletion via `find_referenced_snapshot_ids()`.
- `journals/completed/<tx_id>.sirrp.json` — Terminal verified journals.
- `journals/journal-history.jsonl` — Append-only `fsync`ed terminal transaction log.
- `stash/<tx_id>/` — Class `S1` metadata-preserving pre-op baseline & dirty-worktree stash (`0700`/`0600` on POSIX), guarded by `.stash-prep-manifest.json` during copy so partial-stash crashes are detected deterministically.
- `forensics/<id>/` — Class `S1` forensic preservation directory for orphaned `.hc_tmp_*` files, partial stashes, corrupted journals, and pre-recovery workspace states.

---

## 2. Operational State Machine & Subcommands
- **`sirrp begin`:** Blocks if any active, interrupted, or quarantined journal or partial stash residue exists. Captures a verified Zone 4 `pre_destructive` backup (unless `--snapshot-id` is supplied or `--waive-external-backup --waiver-reason` is explicitly recorded with `WAIVED_BY_CEO_DISCLOSED`), writes `PREPARING` journal, builds the Class `S1` baseline stash, and transitions to `CHECKPOINTED`.
- **`sirrp step`:** Enforces monotonic 4-phase progression per declared step (`INTENT_RECORDED` → `EXECUTION_CONFIRMED_STARTED` → `EXECUTION_COMPLETED` → `COMPLETION_VERIFIED`) and records `irreversible_side_effects`.
- **`sirrp monitor`:** Evaluates token/time utilization (`<75%` `NOMINAL_CONTINUE`, `75%–89%` `WARN_PREPARE_SAFE_STOP`, `>=90%` `CRITICAL_SAFE_STOP_NOW`), orphaned temp files, quarantined journals, and live workspace SHA-256 drift.
- **`sirrp safe-stop` & `sirrp resume`:** Stops at a clean step boundary (`PAUSED_AT_SAFE_BOUNDARY` with recorded `boundary_sha256`), or honestly marks `INTERRUPTED_NEEDS_RECONCILIATION` if any step is mid-flight. `sirrp resume` refuses (`exit 20` `SAFE_BOUNDARY_DRIFT_DETECTED`) if disk files changed while paused.
- **`sirrp abort`:** Allowed only in `PREPARING`/`CHECKPOINTED` when live `workspace_tree_sha256` matches `pre_op_baseline.clean_tracked_tree_sha256` (`ABORTED_PRE_EXEC`).
- **`sirrp end`:** Requires all steps `COMPLETION_VERIFIED`, runs optional `--verify-cmd`, and executes **5-Step Crash-Safe Archival** (`ARCHIVING_TERMINAL` → `completed/` → `journal-history.jsonl` → Zone 3 ledger `SIRRP_TX_COMPLETED` → unlink active journal).
- **`sirrp reconcile`:** Startup/post-crash reconciler quarantining orphaned `.hc_tmp_*` files, partial `.stash-prep-manifest.json` stashes, and corrupted journals to `forensics/`, finishing interrupted `ARCHIVING_TERMINAL` transactions idempotently, and transitioning dead mid-flight journals to `INTERRUPTED_NEEDS_RECONCILIATION` (with `[SPAWN_AMBIGUITY]` annotations for non-idempotent `INTENT_RECORDED` steps).
