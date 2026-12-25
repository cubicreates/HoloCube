# Holocube — M8 SDLC Orchestration Architecture

- **Engine Version:** `0.8.0-m8` ([version.json](file:///d:/Github/RocketSingh/core/version.json))
- **Orchestrator Module:** [orchestrator.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/orchestrator.py)
- **State Schema:** [workflow-state.schema.json](file:///d:/Github/RocketSingh/core/schemas/workflow-state.schema.json)
- **CLI Surface:** `holocube workflow {create, route, submit-handover, qa-result, ceo-decision, escalate, pause, resume, interrupt, recover, cancel, overview}`

## 1. Design Principles

- **Coordination, NOT usurpation:** The orchestrator coordinates sequencing, dependencies, handovers, and state transitions without replacing departmental authority (`dept_activate` and `dept_submit_output` enforce every department's 15-point contract).
- **Single Source of Truth:** Workflow records live per-project in `.holocube/workflow/<workflow_id>.json`, and every major lifecycle event (`WORKFLOW_CREATED`, `WORKFLOW_STATE_CHANGED`, `WORKFLOW_ESCALATED`, `WORKFLOW_CEO_DECISION_RECORDED`, `WORKFLOW_RECOVERED`, `WORKFLOW_CANCELLED`, `WORKFLOW_COMPLETED`) is appended to the canonical Zone 3 Umbrella Project Ledger.
- **Methodology-Aware:** Supports `Agile`, `Incremental`, `Iterative`, `Waterfall`, and `Hybrid`. Waterfall blocks backward routing to Planning/Design after Development; Agile/Iterative/Hybrid allow iterative loops (`iteration_count++`) without invalidating prior accepted work.
- **Platform-Neutral:** Orchestration contracts are JSON-schema-backed and do not hardcode one IDE; Antigravity is `locally_inspected`, while Claude Code & Codex CLI remain `documentation_verified`.
