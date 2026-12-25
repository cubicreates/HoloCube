# Holocube — M8 Failure Handling and Recovery Report

- **Handled Failure Classes:** missing handovers, invalid JSON, wrong project/version identity (`CROSS_PROJECT_WORKFLOW_DENIED` / `CROSS_VERSION_WORKFLOW_DENIED`), duplicate handover submissions (`DUPLICATE_HANDOVER_SUBMISSION`), unmet stage gates (`STAGE_GATE_UNMET`), Waterfall backward routing (`WATERFALL_BACKWARD_ROUTING_BLOCKED`), invalid state transitions (`INVALID_STATE_TRANSITION`), QA defects (`qa-result FAIL`), and workflow interruption (`interrupt` → `RECOVERY_REQUIRED` → `recover`).
- **Non-Destructive Recovery:** `workflow recover` reconciles state and resumes cleanly while preserving all `completed_stages` and `accepted_handover_ids` (never restarts the SDLC or discards accepted outputs).
- **Safe Cancellation:** `workflow cancel` transitions to terminal `CANCELLED` while preserving full history and Zone 3 ledger events (`WORKFLOW_CANCELLED`).
