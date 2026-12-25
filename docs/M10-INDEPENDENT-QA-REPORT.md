# Holocube — M10 Independent QA Report (`v1.0.0-rc.1`)

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`  
**Verifier:** Independent M10 Read-Only Security & QA Verifier (`ed34482c-e467-4aaa-ae8f-20e0d71153da`)  
**Final Verdict:** **PASS**

---

## 1. Read-Only Isolation & Host Safety

- **SHA-256 Hash Comparison** (`D:\Github\RocketSingh` excluding `.git` and `__pycache__` vs. `$env:TEMP\hc_m10_pre_qa_hashes.json`):
  - `PRE_COUNT=214`, `POST_COUNT=214`, **`EXACT_MATCH=True`** (0 files added, removed, or modified).
- **Host Footprint:** `%LOCALAPPDATA%\holocube` exists = **`False`**.
- **Disposable Cleanup:** All `$env:TEMP` probe/install directories and JSON outputs verified removed.

---

## 2. Independent Conformance Suite Re-Runs

Executed with `PYTHONDONTWRITEBYTECODE=1`:

| Suite | Exit Code | Total | Passed | Failed | Blocked | Not Tested |
|---|---:|---:|---:|---:|---:|---:|
| `tests/run_m10_conformance.py` | `0` | 5 | 5 | 0 | 0 | 0 |
| `tests/run_m9_conformance.py` | `0` | 5 | 5 | 0 | 0 | 0 |
| `tests/run_m8_conformance.py` | `0` | 7 | 7 | 0 | 0 | 0 |
| `tests/run_m7_conformance.py` | `0` | 14 | 14 | 0 | 0 | 0 |
| `tests/run_m6_pilot.py` | `0` | 14 | 14 | 0 | 0 | 0 |

---

## 3. Release Candidate Artifact & Clean-Install Verification

- **`release verify` on `dist/holocube-1.0.0-rc.1.zip`:**
  - Exit Code `0`, `verified=true`, `manifest_verified=true`, `sums_verified=true`, `path_traversal_safe=true`, `secret_and_path_scan_clean=true`, `member_count=86`.
  - Archive SHA-256: `1e3cb24c4fc02b2e601870c2a667a2d5df10617d393603f1e995ee5750fca8bd`.
- **Clean Disposable Lifecycle (`$env:TEMP\qa_m10_rc\home`):**
  - `install`: Exit Code `0` (`engine_version=1.0.0-rc.1`, `integrity_verified=true`, `host_configs_modified=false`).
  - `diag`: Exit Code `0` (`overall_status=Healthy`, `read_only=true`).
  - `uninstall`: Exit Code `0` (`removed=["core/engine"]`, `retained=["company", "projects", "backups"]`, `company/company-policy.json` preserved).

---

## 4. Independent Live Adversarial Security Probes

| Probe | Payload | Exit Code | Error Code | Result |
|---|---|---:|---|---|
| **Probe A (Zip Slip)** | `../escape.txt` | `40` | `ARCHIVE_PATH_TRAVERSAL` | **PASS** |
| **Probe B (ZIP Symlink)** | `holocube-1.0.0-rc.1/evil_link` (`0o120777`) | `40` | `ARCHIVE_SYMLINK_FORBIDDEN` | **PASS** |
| **Probe C (Secret Leak)** | `sk-test1234567890abcdef` | `40` | `RELEASE_SECRET_OR_PATH_LEAK` | **PASS** |

---

## 5. Independent Verdict

**PASS.** Gate **G9 (Independent QA)** is satisfied with zero unresolved critical or high-severity findings.
