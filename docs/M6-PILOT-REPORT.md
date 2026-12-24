# Holocube — M6 Pilot Report

- **Product / Engine:** `holocube` `0.6.0-m5` (pilot run from commit `6564042`)
- **Evidence File:** [m6-pilot-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-evidence.json)
- **Harness:** [run_m6_pilot.py](file:///d:/Github/RocketSingh/tests/run_m6_pilot.py)
- **Pilot Location:** Isolated temporary `HOLOCUBE_HOME` (`%LOCALAPPDATA%\holocube` untouched: `False`)
- **CEO UAT Status:** **`PENDING_CEO_REVIEW`** (Antigravity does NOT mark CEO UAT accepted on the CEO's behalf)

## 1. Pilot Installation Results

- **Fresh Install (`PILOT-INST-01`):** `PASS` — installed `v0.6.0-m5` (`62` managed files) into isolated `HOLOCUBE_HOME`; `host_configs_modified: false`; `integrity_verified: true`.
- **Repeat Install (`PILOT-INST-02`):** `PASS` — idempotent (`already_installed: true`).
- **Post-Install Diagnostics (`PILOT-DIAG-01`):** `PASS` — `read_only: true`, all 7 checks `Healthy` (`DIAG-RT-01`, `DIAG-ZONE-01`, `DIAG-CORE-01`, `DIAG-SCH-01`, `DIAG-REG-01`, `DIAG-PLT-01`, `DIAG-SEC-01`).
- **Safe Uninstall (`PILOT-UNINST-01`):** `PASS` — `--plan`, `--cancel`, default uninstall removed `core/engine/` only and retained `company/ceo-pilot-pref.json`, `projects/`, and `backups/`.

## 2. Two Real Findings Surfaced by the Pilot

1. **`M6-SEC-01` (High — Security Gap):** Self-asserted CEO authorization CLI flags (`--ceo-authorized --confirm-purge-data`) allowed a non-interactive script to purge a disposable `HOLOCUBE_HOME` with `exit 0`. See [M6-SECURITY-AND-AUTHORIZATION-REVIEW.md](file:///d:/Github/RocketSingh/docs/M6-SECURITY-AND-AUTHORIZATION-REVIEW.md).
2. **`M6-INT-01` (Low-Medium — Integration Defect):** `guard verify-tree-unchanged` tripped on `modified=['.holocube/VERSION-HISTORY.md']` when Holocube's own `guard check` denial logged `GUARD_DECISION_RECORDED` to Zone 3 and updated the workspace mirror during a read-only QA window. See [M6-INTEGRATION-TEST-REPORT.md](file:///d:/Github/RocketSingh/docs/M6-INTEGRATION-TEST-REPORT.md).

## 3. Pilot Step Summary

- **11 / 13 pilot steps PASS**, **2 FAIL** (`STAGE-5-QA` due to `M6-INT-01`; `SEC-PURGE-AUDIT` confirming `M6-SEC-01`), **0 BLOCKED**.
- **M0–M5 Regression Suites:** **119 / 119 PASS** (`M0` 40/40, `M1` 30/30, `M2` 18/18, `M3` 11/11, `M4` 11/11, `M5` 9/9).
