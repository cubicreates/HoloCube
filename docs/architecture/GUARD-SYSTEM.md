# Holocube Operational Guard System (`D-04`, `D-06`, `D-08`, `D-18`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.4.0-m3`)  
**Registry:** `core/departments/departments.json` | **Schema:** `core/schemas/guard-decision.schema.json`  
**Engine:** `core/tools/holocube_cli/guard.py`

## 1. Departmental Boundaries & 5-Level Permission Model
All 11 canonical departments declare `allowed_permissions` from `{Read, Analyse, Modify, Execute, Administer}` alongside 7-point Accountability Contracts.
- **Read-Only QA (`D-08`):** `QA` is restricted to `["Read", "Analyse"]`; `Modify`/`Execute`/`Administer` requests fail closed (`DEPARTMENT_PERMISSION_DENIED` / `QA_READONLY_VIOLATION`, `exit 40`), backed by `guard snapshot-tree` and `guard verify-tree-unchanged`.
- **Production & Emergency Gates (`D-04`):** Production deployment (`deploy_prod`) and `Todd` emergency activation escalate to CEO (`exit 30`) even under `AutonomousHandoff` unless explicitly approved via `guard approve --ceo-authorized`.

## 2. Scope Enforcement & Approval Modes
- Enforces `GLOBAL`, `PROJECT`, and `PLATFORM` scope separation, blocking cross-project access (`CROSS_PROJECT_ACCESS_DENIED`, `exit 40`) and `GLOBAL` mutations without CEO authorization (`GLOBAL_SCOPE_ESCALATION_REQUIRED`, `exit 30`).
- Supports `Standard`, `MegaApproval`, and `AutonomousHandoff` modes (`guard set-mode --ceo-authorized`) with full JSONL audit logging (`.holocube/guard/guard-audit.jsonl`) and Zone 3 ledger recording.
