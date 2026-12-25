# Holocube — M10 Performance and Reliability Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`  
**Evidence:** `tests/evidence/m10-conformance-evidence.json` (`M10-PERF-01`)

---

## 1. Justified Practical Performance Thresholds & Live Results

Because Holocube is a zero-dependency Python 3.13 CLI invoked as a subprocess on Windows (including Python interpreter startup, strict JSON parsing, and SHA-256 verification), practical interactive thresholds were set to ensure responsive CLI ergonomics without sacrificing cryptographic/schema correctness:

| Operation | Practical Threshold | Measured Result (`M10-PERF-01`) | Status |
|---|---:|---:|---|
| CLI startup & runtime detection (`env --json`) | `< 3.00s` | **`2.30s`** | **PASS** |
| Read-only full diagnostics (`diag --json`, 30 schemas + 86 SHA-256 hashes) | `< 4.00s` | **`2.33s`** | **PASS** |
| 5-layer sanitized Zone 4 backup create (`backup create --json`) | `< 5.00s` | **`1.58s`** | **PASS** |

---

## 2. Concurrency & Fault-Tolerance Results (`M10-PERF-01`)

- **Concurrent Multi-Project Operations:** 2 isolated projects (`ConcProjA`, `ConcProjB`) initialized concurrently in parallel subprocesses → both exited `0` with zero cross-project leakage and valid independent Zone 3 ledgers (`ledger verify` PASS on both).
- **Concurrent Same-Project Ledger Appends:** 4 parallel subprocesses simultaneously attempted `ledger append` on `ConcProjA`:
  - Observed exit codes: `[50, 50, 0, 50]` — 1 writer acquired the host-scoped lock and committed cleanly (`exit 0`), while the 3 contending writers failed closed cleanly with lock contention (`exit 50`) rather than corrupting `events.jsonl`.
  - Post-concurrency `ledger verify` returned **`PASS`** (zero torn lines, intact SHA-256 hash chain).
- **Malformed Input:** Duplicate-key JSON (`{"a": 1, "a": 2}`) rejected fail-closed (`exit 10`) by `parse-strict-json`.
- **Corrupted Core State:** Tampered `core/version.json` detected by `diag` (`Error`) and cleanly repaired by `repair` (`M10-INST-01`).
- **Disk-Full / OS Permission-Denied:** Non-destructive permission probes are live-tested in M0 (`M0-PATH-*`); physical disk-full simulation is not induced on the host drive to protect host stability.
