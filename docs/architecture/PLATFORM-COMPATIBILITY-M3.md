# Holocube M3 — Platform Compatibility Report (`D-22`)

**Register:** `core/platform-adapters/capabilities.json` (validated against `core/schemas/platform-evidence-register.schema.json`)

| Platform & Surface | Enforcement Strength | Evidence Basis | Documented Limitations |
| :--- | :--- | :--- | :--- |
| **Google Antigravity (Desktop App 2.0)** | Preventive (subagent isolation + workspace settings) / Detective (`guard verify-tree-unchanged`) | `locally_inspected` | Direct user edits outside agent tool calls bypass hooks; caught detectively via protected-tree hashes. |
| **Claude Code (CLI)** | Preventive (`PreToolUse`, `PreCompact`/`PostCompact`, tool-restricted agents) | `documentation_verified` *(not installed on host)* | Untested live on this Windows host; disabled user hooks degrade to Detective. |
| **OpenAI Codex (Local CLI)** | Preventive (`sandbox_mode=read-only`, `fork_turns=none`, trusted `hooks.json`) | `documentation_verified` *(not installed on host)* | Hooks require explicit user trust; Codex Cloud disallows hooks (Detective/Advisory only). |
