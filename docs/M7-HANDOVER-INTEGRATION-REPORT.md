# Holocube — M7 Handover & External-First Integration Report

- **External-First Departments:** `Planning`, `Resourcing`, `Marketing`, `Mediator`.
- **Courier Model:** CEO remains the manual courier between external AI conversations and Holocube; zero automated chat scraping.
- **Activity & Ledger Continuity:**
  - `dept activate` records `.holocube/departments/<activity_id>.json` with `handover_status: "EXTERNAL_COURIER_PENDING"` for external-first departments and appends `DEPARTMENT_ACTIVATED` to Zone 3 `events.jsonl`.
  - `dept submit-output` validates `next_dept` strictly against each department's `handover_destinations` (`INVALID_HANDOVER_DESTINATION` otherwise) and appends `DEPARTMENT_OUTPUT_RECORDED` to Zone 3.
  - All handovers continue using M3's strict `handover create`/`validate`/`revise`/`mega-prompt`/`accept`/`acknowledge` pipeline without duplicate sources of truth.
- **M8 Boundary Preserved:** M7 implements department interfaces, activation gates, and handover readiness only — no autonomous end-to-end SDLC orchestration.
