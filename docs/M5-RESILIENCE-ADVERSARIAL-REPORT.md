# Holocube M5 Resilience & Adversarial Testing Report

**Engine Version:** `0.6.0-m5`  
**Conformance Harness:** [run_m5_conformance.py](file:///d:/Github/RocketSingh/tests/run_m5_conformance.py)

## Adversarial & Failure Scenarios Verified

| Scenario | Condition Tested | Expected & Enforced Outcome |
|---|---|---|
| Install interruption | `install --simulate-fail` | Staging deleted, journal records `ROLLED_BACK`, zero partial `core/engine`, `exit 90` |
| Install inside source repo | `--holocube-home <repo>/nested_target` | Blocked `exit 40` (`INVALID_INSTALL_PATH`) |
| Repeat install | Same version already intact | Idempotent `already_installed: true`, `company/` preserved |
| Corrupt update package | Malformed `core/version.json` | Rejected before staging `exit 10` (`UPDATE_PACKAGE_CORRUPTED`) |
| Update activation failure | `update --simulate-fail` | `core/engine` restored byte-for-byte, `rollback_verified=True`, `exit 90` |
| Breaking update gate | Major version bump without flag | Blocked `exit 30` (`BREAKING_CHANGE_ACK_REQUIRED`) |
| Customization overwrite | Modified managed file without quarantine | Blocked `exit 20` (`UPDATE_CUSTOMIZATION_CONFLICT`) |
| Corrupted core file detection | Edit to managed file on disk | `diag` reports `Error` by SHA-256 (never existence alone) |
| Unauthorized full purge | `uninstall --purge-all` without dual flags | Blocked `exit 30` (`PURGE_REQUIRES_CEO_AUTH`) |
| Uninstall modified file | Modified managed file on disk | Blocked `exit 20` (`UNINSTALL_MODIFIED_FILES_DETECTED`) unless `--quarantine-modified` |
| Default uninstall data loss | Safe uninstall | Removes `core/engine` only; `company/`, `projects/`, `backups/` verified intact |
| Read-only diag mutation | `diag` on installed home | Before/after SHA-256 tree hashes identical |
