# Holocube — M6 Update and Recovery Report

- **Pilot Evidence:** [m6-pilot-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-evidence.json)
- **M5 Conformance Reference:** [run_m5_conformance.py](file:///d:/Github/RocketSingh/tests/run_m5_conformance.py)

## Stages Tested (Distinguishing Simulated Failures from Real Process Kills)

| Update Stage | Test Type | Result | Evidence |
|---|---|---|---|
| Before staging (corrupt package) | Real corrupt file (`{corrupt`) | **PASS** | Rejected `exit 10` (`UPDATE_PACKAGE_CORRUPTED`); zero mutation |
| During staging (install interruption) | Simulated (`--simulate-fail`) | **PASS** | Staging deleted, journal `ROLLED_BACK`, zero partial `core/engine/` |
| During validation (breaking change) | Real metadata gate | **PASS** | Blocked `exit 30` (`BREAKING_CHANGE_ACK_REQUIRED`) |
| During customization check | Real modified file | **PASS** | Blocked `exit 20` (`UPDATE_CUSTOMIZATION_CONFLICT`) or quarantined to `backups/update-quarantine/` |
| During activation (`UPD-RECOVERY-01`) | Simulated (`--simulate-fail`) | **PASS** | `core/engine/` restored byte-for-byte (`rollback_verified=True`); `company/keep.txt`, `projects/keep.txt`, `backups/keep.txt` intact |
| Final integrity verification | Real SHA-256 check | **PASS** | `diag` detects any tampered managed file by SHA-256 |

## Honest Limitation

Update interruption tests used Holocube's deterministic `--simulate-fail` hook rather than hard `SIGKILL`/power-loss mid-rename on NTFS. Real OS-level abrupt kill testing for `update` remains recommended as a future hardening test (note: M2 `sirrp`/`recover` already covers abrupt kill tests for SIRRP journals).
