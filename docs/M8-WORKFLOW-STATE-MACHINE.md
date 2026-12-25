# Holocube — M8 Formal Workflow State Machine

- **Schema:** [workflow-state.schema.json](file:///d:/Github/RocketSingh/core/schemas/workflow-state.schema.json)
- **Transition Table:** `VALID_TRANSITIONS` in [orchestrator.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/orchestrator.py)

## 12 Formal States

`CREATED`, `READY`, `ACTIVE`, `AWAITING_EXTERNAL_HANDOVER`, `AWAITING_CEO_DECISION`, `BLOCKED`, `QA_IN_PROGRESS`, `FAILED`, `PAUSED`, `RECOVERY_REQUIRED`, `COMPLETED`, `CANCELLED`.

## Guarantees

1. Every transition records `from_state`, `to_state`, `actor`, `reason`, and `timestamp_utc` in `transition_history[]`.
2. Illegal transitions (including any transition out of terminal `COMPLETED` or `CANCELLED`) fail closed with `exit 20` (`INVALID_STATE_TRANSITION`) without mutating workflow state.
3. Duplicate handover submissions fail closed with `exit 20` (`DUPLICATE_HANDOVER_SUBMISSION`).
4. `pause`/`resume` and `interrupt`/`recover` preserve all `completed_stages` and `accepted_handover_ids`.
