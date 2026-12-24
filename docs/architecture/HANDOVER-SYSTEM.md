# Holocube Handover System (`D-07`, `D-19`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.4.0-m3`)  
**Schemas:** `core/schemas/handover-record.schema.json`, `core/schemas/handover-envelope.schema.json`  
**Engine:** `core/tools/holocube_cli/handover.py`

## 1. Departmental Communication & Envelopes
Supports all 11 canonical departments (`Planning`, `Resourcing`, `Design`, `Development`, `QA`, `Deployment`, `Maintenance`, `Marketing`, `SecOps`, `Todd`, `Mediator`) plus `Holocube-HQ`. Every handover record enforces:
- Sender/recipient, immutable `project_id` + `version_id`, `handover_id`, `workflow_stage`, `completed_work`, `previous_handovers`, `decisions_made`, `evidence_refs`, `open_questions`, `known_risks_and_blockers`, `required_outputs`, `recommended_attachments` (with SHA-256 & `inspected` flag), `permission_and_scope_requirements`, and `expected_next_action`.

## 2. Two-Stage Strict Validation & Non-Overwriting History
- `handover validate` rejects duplicate JSON keys (`strict_json`), schema violations, project/version mismatches, self-handovers, incompatible workflow stages, missing evidence/essential attachments, and department permission/scope mismatches—returning `RETURNED_FOR_REVISION` with actionable explanations.
- `handover revise` creates `.r2.json`, `.r3.json`, etc. while preserving all prior revisions (`r1`, `RETURNED_FOR_REVISION`, `ACCEPTED`, `ACKNOWLEDGED`) and logging every event to the Zone 3 Umbrella Ledger.
- `handover mega-prompt` renders self-contained external AI Mega Prompts (`holocube_envelope_v1` Fenced Strict JSON + Markdown + `<!-- HOLOCUBE_HANDOVER_END ... -->`) separating facts, CEO decisions, recommendations, assumptions, open questions, and required/optional/missing attachments.
