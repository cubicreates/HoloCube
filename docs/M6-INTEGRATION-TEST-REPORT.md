# Holocube — M6 Integration Test Report (Remediated)

- **Original Evidence Preserved:** [m6-pilot-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-evidence.json)
- **Remediated Evidence:** [m6-pilot-remediated-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-remediated-evidence.json)

## 1. Original Defect `M6-INT-01` (Low-Medium) — Now Remediated

- **Original Finding:** `guard verify-tree-unchanged` falsely flagged `modified=['.holocube/VERSION-HISTORY.md']` when Holocube's own `guard check` denial appended `GUARD_DECISION_RECORDED` to Zone 3 and updated the workspace mirror during an active read-only QA window.
- **Remediation Implemented (WITHOUT excluding `.holocube/VERSION-HISTORY.md`!):**
  - `guard_snapshot_tree()` ([guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py)) opens a genuine read-only audit window (`.holocube/guard/qa-audit-active.json`).
  - While active, both `_record_guard_audit()` and `append_event()` ([ledger.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ledger.py)) still record authoritative events to Zone 3 `events.jsonl` immediately, while deferring workspace `.holocube/VERSION-HISTORY.md` mirror updates (`deferred_sync_pending: true`).
  - `guard_verify_tree_unchanged()` verifies the **entire** protected tree INCLUDING `.holocube/VERSION-HISTORY.md`, closes the audit window on `unchanged: true`, and reconciles `.holocube/VERSION-HISTORY.md` from the verified Zone 3 ledger.

## 2. All 6 Required Integrity Tests (`STAGE-5-QA`: PASS)

1. Legitimate `ledger sync` before QA baseline → **PASS**.
2. QA verification after `guard check` & `guard exec-checked` denials → **PASS** (`unchanged: true`, `deferred_sync_reconciled: true`).
3. Unauthorized external modification of `.holocube/VERSION-HISTORY.md` during active audit → **DETECTED** (`exit 20`, `PROTECTED_TREE_MODIFIED`).
4. Unauthorized modification of `src/app.py` during active audit → **DETECTED** (`exit 20`, `PROTECTED_TREE_MODIFIED`).
5. Concurrent `ledger append` during active read-only audit window → Zone 3 recorded event, workspace remained read-only, `verify-tree-unchanged` passed & reconciled cleanly → **PASS**.
6. Repeated audit runs → **PASS**.

## 3. 7-Stage NotesVault Workflow Summary

All 7 stages (`STAGE-1-INIT` through `STAGE-7-DONE`) now **PASS**.
