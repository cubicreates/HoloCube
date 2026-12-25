# Holocube — M8 Approval and Escalation Report

- **Six Distinct Authority Levels Preserved:** informational notification (`overview`), routine departmental decision (`dept`), departmental handover acceptance (`submit-handover`), explicit CEO decision (`ceo-decision`), privileged cryptographic CEO authorization (`--privileged-auth` via `ceo_auth.py`), and production authorization (out of M8 scope).
- **Escalation Routing (`workflow escalate`):**
  - `Mediator`: transitions to `AWAITING_EXTERNAL_HANDOVER` (`current_stage: "mediation"`); Mediator cannot override CEO decisions.
  - `CEO`: transitions to `AWAITING_CEO_DECISION`.
  - `SecOps` / `Todd`: transitions to `BLOCKED` pending authorized incident/emergency workflow.
- **Visibility ≠ Authority:** Reading `workflow overview` or project records never grants permission to approve, integrate, or transition restricted stages.
