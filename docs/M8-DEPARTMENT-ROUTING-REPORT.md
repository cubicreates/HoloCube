# Holocube — M8 Department Routing Report

All 11 canonical departments are routed through `workflow route` → `dept_activate` and return outputs via `workflow submit-handover` → `dept_submit_output`:

- **External-First (`Planning`, `Resourcing`, `Marketing`, `Mediator`):** Transition to `AWAITING_EXTERNAL_HANDOVER`; never claim external work completed when only a Mega Prompt was generated.
- **In-IDE Core (`Design`, `Development`, `Deployment`):** Enforced stage gates (`STAGE_GATE_UNMET`), writable paths, specialist ownership, and self-QA blocks.
- **Independent Isolated (`QA`):** Automatically opens read-only audit window (`guard_snapshot_tree`) and verifies tree integrity (`guard_verify_tree_unchanged`) before accepting `PASS`.
- **Restricted Special Divisions:**
  - `Maintenance`: Blocked (`exit 30`, `MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN`) without explicit CEO reopen.
  - `Todd`: Blocked (`exit 30`, `TODD_EXPLICIT_CEO_INVOCATION_REQUIRED`) on urgent wording without explicit CEO invocation.
  - `SecOps`: Enforces `DEFCON1`/`DEFCON3`, 5-member committee excluding `Design-Head`, and telemetry-backed monitoring claims.
