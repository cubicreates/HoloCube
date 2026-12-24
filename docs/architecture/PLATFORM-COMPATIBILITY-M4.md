# Platform Security, Isolation & Trust Boundaries Assessment (M4)

**Engine Version:** `0.5.0-m4`  
**Evidence Register:** [capabilities.json](file:///d:/Github/RocketSingh/core/platform-adapters/capabilities.json)

## 1. Six Distinct Isolation Layers

A separate AI context or department identity is **never** automatically a security boundary.

| Layer | Description | Enforcement |
|---|---|---|
| **Agent context isolation** | Clean subagent conversation transcript / `fork_turns=none`. Prevents reasoning bias, NOT file access. | Context only |
| **Application-level enforcement** | `holocube guard exec-checked`, `task handover` ownership checks, `version-branch` dirty-tree checks. | Preventive *only inside Holocube CLI* |
| **Tool-level permission enforcement** | Host `PreToolUse` hooks or restricted subagent tool lists. | Preventive *only if hooks are enabled & trusted* |
| **Filesystem permissions** | OS file ACLs, read-only mounts, separate directories. | OS Preventive |
| **Operating-system sandboxing** | Host container/AppContainer/Seatbelt/bubblewrap sandbox (e.g. Codex `sandbox_mode=read-only`). | OS Preventive (host-dependent) |
| **Host-level administrative privileges** | OS elevation / admin rights. Holocube does not request or grant elevation. | Host OS boundary |

## 2. Surface-Specific Matrix

| Platform Surface | Context Isolation | Tool Hooks / Guard | OS Sandbox | Evidence Basis |
|---|---|---|---|---|
| **Google Antigravity Desktop App** | Native subagent context separation | Host tool-approval prompts + Holocube CLI `POLICY_LEVEL` / `APPLICATION_LEVEL` + `verify-tree-unchanged` (`Detective`) | Host-managed; not controlled by Holocube CLI | `locally_inspected` |
| **Claude Code CLI** | Native subagent markdown definitions | `PreToolUse`, `PreCompact`, `PostCompact` (if user-enabled) | Depends on host config | `documentation_verified` (not installed here) |
| **OpenAI Codex CLI (Local)** | `fork_turns=none` | Trusted `hooks.json` (requires user trust) | `sandbox_mode=read-only` (OS/host-dependent) | `documentation_verified` (not installed here) |
| **OpenAI Codex Cloud / Public Plugin** | Isolated run | Lifecycle hooks restricted/unavailable (`Detective` / `Advisory`) | Cloud-managed | `documentation_verified` |
