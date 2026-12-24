# Holocube M4 Resilience & Adversarial Testing Report

**Engine Version:** `0.5.0-m4`  
**Conformance Suite:** [run_m4_conformance.py](file:///d:/Github/RocketSingh/tests/run_m4_conformance.py)  
**Scope:** Version branch safety, specialist permission/ownership adversarial cases, and M3 follow-up guard enforcement boundaries.

## Scenarios Covered

| Scenario | Adversarial Input / Condition | Expected Result |
|---|---|---|
| Duplicate version label | `version-branch create --version-label 2.0` twice | `exit 20` (`VERSION_ALREADY_EXISTS`) |
| Dirty worktree switch | Uncommitted edit in `src/app.py` before `version-branch switch` | `exit 20` (`DIRTY_WORKTREE_BLOCKED`); file preserved |
| Archived version switch | `version-branch switch` to `archived` version | `exit 30` (`VERSION_ARCHIVED_READONLY`); docs preserved |
| Specialist privilege escalation | `Frontend` requesting `Administer` | `exit 40` (`SPECIALIST_PERMISSION_DENIED`) |
| Overlapping parallel edit | Two tasks claiming `db/schema.sql` without serialization + dependency | `exit 20` (`FILE_OWNERSHIP_CONFLICT`) + ledger event |
| Premature dependent start | `task start` while `depends_on` task not `INTEGRATED` | `exit 30` (`TASK_DEPENDENCY_UNMET`) |
| Unowned file handover | `Database` task reporting `src/ui/shell.js` in `--file-modified` | `exit 40` (`UNOWNED_FILE_MODIFIED`) |
| Self-integration bypass | `Database` calling `task integrate --actor Database` | `exit 40` (`INTEGRATION_AUTHORITY_DENIED`) |
| Failed integration attempt | `Development-Head` running failing `--verify-cmd` | `exit 20` (`INTEGRATION_VERIFICATION_FAILED`); attempt preserved in `failed_integration_attempts[]` |
| Out-of-boundary Modify | `Design` calling `guard check --permission Modify --target src/app.py` | `exit 40` (`DEPARTMENT_PATH_BOUNDARY_DENIED`) |
| Guard path traversal | `Development` targeting `../escape.py` | `exit 40` (`GUARD_PATH_TRAVERSAL_DENIED`) |
| Pre-execution command block | `QA` running `guard exec-checked` with print payload | `exit 40`; payload **never executed** |

See independent read-only QA verification results in [m4-completion-report.md](file:///d:/Github/RocketSingh/docs/m4-completion-report.md).
