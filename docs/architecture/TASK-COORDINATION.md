# Holocube Task Ownership, Parallel Coordination & Integration (M4)

**Engine Version:** `0.5.0-m4`  
**Milestone:** M4  
**Module:** [specialists.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/specialists.py)  
**Schema:** [specialist-task.schema.json](file:///d:/Github/RocketSingh/core/schemas/specialist-task.schema.json)

## 1. Task Lifecycle

```text
PENDING -> IN_PROGRESS -> INTEGRATION_PENDING (after handover) -> INTEGRATED (Development-Head verified)
                                                               -> FAILED_INTEGRATION (attempt preserved)
```

## 2. File-Ownership Conflict Prevention

- Every task declares explicit project-relative `owned_files`.
- Unsafe paths (`..`, leading `/`, drive prefixes) are rejected with `exit 40` (`INVALID_OWNED_FILE_PATH`).
- Creating a task whose `owned_files` overlap any non-`INTEGRATED` task in the same version fails with `exit 20` (`FILE_OWNERSHIP_CONFLICT`) and records `SPECIALIST_CONFLICT_DETECTED` to the Zone 3 ledger.
- Overlapping edits are permitted **only** when `--execution-mode serialized` is set AND the overlapping task is explicitly listed in `--depends-on`.

## 3. Parallel Batch Planning & Dependency Enforcement

- `holocube task plan` computes parallel-safe batches from the dependency DAG.
- Circular or unsatisfiable dependencies fail with `exit 10` (`TASK_DEPENDENCY_CYCLE`).
- `holocube task start` refuses to start any task whose `depends_on` tasks are not yet `INTEGRATED` (`exit 30`, `TASK_DEPENDENCY_UNMET`).

## 4. Handover & Verified Integration

- `holocube task handover` records `handover_id`, `changes_summary`, `files_modified`, `test_results`, and `unresolved_issues`.
- If `files_modified` contains any file outside `owned_files`, handover is rejected with `exit 40` (`UNOWNED_FILE_MODIFIED`).
- `holocube task integrate` enforces:
  1. `--actor Development-Head` only (`exit 40`, `INTEGRATION_AUTHORITY_DENIED` otherwise).
  2. Real execution of `--verify-cmd`.
  3. On non-zero exit: transition to `FAILED_INTEGRATION`, append structured entry to `failed_integration_attempts[]`, log `SPECIALIST_TASK_INTEGRATION_FAILED`, and return `exit 20`. Failed attempts are **never** discarded.
  4. On exit `0`: record `integration_verification`, transition to `INTEGRATED`, and log `SPECIALIST_TASK_INTEGRATED`.
