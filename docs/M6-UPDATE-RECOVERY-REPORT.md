# Holocube — M6 Update and Recovery Report (Updated)

- **Remediated Pilot Evidence:** [m6-pilot-remediated-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-remediated-evidence.json)

## Stages Tested (Simulated vs Controlled Subprocess Termination)

| Update Stage | Test Type | Result | Evidence |
|---|---|---|---|
| Before staging (corrupt package) | Real corrupt file (`{corrupt`) | **PASS** | Rejected `exit 10` (`UPDATE_PACKAGE_CORRUPTED`); zero mutation |
| During staging (install fail) | Simulated (`--simulate-fail`) | **PASS** | Staging deleted, journal `ROLLED_BACK`, zero partial `core/engine/` |
| During staging (OS process kill) | **Controlled OS `subprocess.terminate()`** (`UPD-RECOVERY-KILL-01`, 300-blob pkg) | **PASS** | Process terminated (`rc=1`); post-kill `diag` verified `DIAG-CORE-01: Healthy` (SHA-256) and `company/`, `projects/`, `backups/` intact |
| During activation (`UPD-RECOVERY-01`) | Simulated (`--simulate-fail`) | **PASS** | `core/engine/` restored byte-for-byte (`rollback_verified=True`); user zones intact |
| Final integrity verification | Real SHA-256 check | **PASS** | `diag` verifies every managed file hash |

## Residual Limitation

Power-loss / kernel crash mid-NTFS-rename has **not** been tested; controlled OS `subprocess.terminate()` mid-staging was tested safely in a disposable directory (`UPD-RECOVERY-KILL-01`).
