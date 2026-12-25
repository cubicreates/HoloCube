# Holocube — M10 Resilience and Adversarial Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`  
**Evidence:** `tests/evidence/m10-conformance-evidence.json`

---

## 1. M10 Adversarial & Fault-Injection Scenarios Verified

| Test ID | Adversarial / Fault Scenario | Expected Behavior | Observed Result |
|---|---|---|---|
| `M10-SEC-01` | Malicious Zip Slip archive (`../escape.txt`) | Fail closed (`exit 40`, `ARCHIVE_PATH_TRAVERSAL`). | **PASS** |
| `M10-SEC-01` | Malicious ZIP symlink entry (`0o120777`) | Fail closed (`exit 40`, `ARCHIVE_SYMLINK_FORBIDDEN`). | **PASS** |
| `M10-SEC-01` | Leaked secret (`sk-live...`) inside archive | Fail closed (`exit 40`, `RELEASE_SECRET_OR_PATH_LEAK`). | **PASS** |
| `M10-SEC-01` | 1-byte tampered release archive | Fail closed (`exit 10`, `RELEASE_CHECKSUM_MISMATCH`). | **PASS** |
| `M10-SEC-01` | Subprocess executed outside Holocube CLI | Confirm honest non-OS-sandbox boundary (`rc=0` outside CLI). | **PASS** |
| `M10-INST-01` | Interrupted `.staging-*` dir + tampered `core/version.json` | `diag` reports `Error`; `repair` quarantines edit, cleans stale dir, restores SHA-256 health, preserves `company/`. | **PASS** |
| `M10-PERF-01` | 4 parallel `ledger append` writers on same project | Host lock serializes safely (`[50, 50, 0, 50]`); `ledger verify` PASS with zero corruption. | **PASS** |
| `M10-PERF-01` | Duplicate-key JSON input (`{"a":1,"a":2}`) | Reject fail-closed (`exit 10`). | **PASS** |
| `M10-E2E-01` | Simulated update failure mid-activation | Rollback automatically (`UPDATE_FAILED_ROLLED_BACK`, `rollback_verified=True`). | **PASS** |

---

## 2. Full M0–M10 Regression Summary

- **M0:** 40/40 PASS (`RC=0`)
- **M1:** 30/30 PASS (`RC=0`)
- **M2:** 18/18 PASS (`RC=0`)
- **M3:** 11/11 PASS (`RC=0`)
- **M4:** 11/11 PASS (`RC=0`)
- **M5:** 9/9 PASS (`RC=0`)
- **M6:** 14/14 PASS (`RC=0`)
- **M7:** 14/14 PASS (`RC=0`)
- **M8:** 7/7 PASS (`RC=0`)
- **M9:** 5/5 PASS (`RC=0`)
- **M10:** 5/5 PASS (`RC=0`)
- **Combined Total:** **164/164 PASS**, 0 failures, 0 blocked, 0 untested.
