# Holocube — M8 External Handover Report

- **External-First Departments:** `Planning`, `Resourcing`, `Marketing`, `Mediator`.
- **Manual CEO Courier Preserved:** Routing to any external-first department sets `state = AWAITING_EXTERNAL_HANDOVER` and `external_courier_pending = true`.
- **Pause/Resume Continuity:** `workflow pause` and `workflow resume` cleanly preserve `AWAITING_EXTERNAL_HANDOVER` while waiting for the CEO to return from an external AI conversation.
- **Strict Validation on Return:** Malformed JSON, duplicate handover IDs (`DUPLICATE_HANDOVER_SUBMISSION`), missing attachments, or contract violations fail closed without corrupting prior accepted work.
- **No Chat Scraping:** Zero unauthorized external AI access or scraping exists.
