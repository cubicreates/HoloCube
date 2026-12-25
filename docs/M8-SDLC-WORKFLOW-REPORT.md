# Holocube — M8 SDLC Workflow Report (9-Stage Lifecycle)

- **Conformance Evidence:** [m8-conformance-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m8-conformance-evidence.json)
- **3 Disposable Projects Tested:** `LedgerCore Waterfall` (Waterfall), `TaskPulse Agile` (Agile), `OpsBridge Hybrid` (Hybrid).

| Stage | Orchestrator Behavior |
|---|---|
| 1. CEO Idea Initiation | `workflow create --idea "..." --methodology ...` establishes `CREATED → READY` and plain-English next action. |
| 2. Planning | Routes to `AWAITING_EXTERNAL_HANDOVER`; rejects unsupported facts (`exit 10`); accepts revised handover. |
| 3. Resourcing | Enforces Design stage gate (`STAGE_GATE_UNMET` before Resourcing); rejects missing infra costs (`exit 10`). |
| 4. Design | Blocks unauthorized MVP scope expansion (`exit 40`); unlocks Development on acceptance. |
| 5. Development | Integrates M4 specialist task ownership (`FILE_OWNERSHIP_CONFLICT` blocked) and incremental/iterative loops. |
| 6. Independent QA | Activates read-only audit window (`guard_snapshot_tree` → `QA_IN_PROGRESS`); `FAIL` returns defect to Development; `PASS` verifies tree unchanged and moves to `AWAITING_CEO_DECISION`. |
| 7. CEO Review & Iteration | Builds plain-English CEO Review Package; supports `approve`, `reject`, `request_changes`, `defer` (test fixtures explicitly flagged `fixture_simulated: true`; CEO UAT stays `PENDING_CEO_REVIEW`). |
| 8. Deployment Preparation | Validates release checklist handover; actual production deployment remains prohibited in M8. |
| 9. Completion & Maintenance | Transitions to `COMPLETED` with `maintenance_dormant: true` enforced unless explicitly reopened by CEO. |
