# Supported Harnesses & Platform Adapters

Holocube ships multi-harness plugin manifests in a single canonical repository so the same skills, Elephant-Goldfish personas, Strix playbooks, and zero-dependency CLI work across major AI coding environments.

---

## Harness Compatibility Matrix

| Harness | Plugin Manifest / Hook | Fresh Subagent Tool (Goldfish / Strix) | Verification Basis |
| :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.antigravity-plugin/plugin.json` + `skills/using-holocube/SKILL.md` | `invoke_subagent` (+ built-in `browser` subagent for E2E QA) | **Live-Tested (Windows 11)** |
| **Claude Code CLI** | `.claude-plugin/plugin.json` + `.claude-plugin/marketplace.json` + `hooks/hooks.json` (`SessionStart`) | `Agent` | `documentation_verified` |
| **OpenAI Codex** | `.codex-plugin/plugin.json` + `skills/using-holocube/SKILL.md` | `spawn_agent` | `documentation_verified` |
| **Standalone CLI** | `core/tools/holocube_cli/` + `core/tools/wrappers/` + verified `.zip` release | Manual / scripted invocation | **Live-Tested (Python 3.13 + Node 22)** |

---

## Session-Start Activation & Engine Repo Guard
- **Antigravity:** Automatically indexes `skills/using-holocube/SKILL.md` at session start.
- **Claude Code / Hook-Enabled Harnesses:** `hooks/hooks.json` runs `hooks/run-hook.cmd session-start` (pure POSIX shell on Unix, Git Bash discovery on Windows, zero subshell forks on bash 4+).
- **Engine Repo Guard (`.holocube-engine-repo`):** Both `hooks/session-start` and `skills/using-holocube/SKILL.md` immediately stand down if `.holocube-engine-repo` exists in the current working directory.

---

## Optional Ecosystem Tools (Probed Read-Only)
Run `holocube env --json` to inspect optional host integrations under `data.optional_plugins`:
- **`agent-browser`:** Token-light CLI browser automation for functional E2E QA (`snapshot -i`, `console`, `errors`, `a11y`, `vitals`).
- **`agent-reach`:** Read-only multi-platform internet retrieval (GitHub, YouTube subtitles, Reddit, X, LinkedIn, etc.).
- **`docker`:** Optional disposable pentest binary sandbox (`nuclei`, `ffuf`, `opengrep`, `httpx`) orchestrated by the sidebar AI with zero external LLM key.
- **`uv`:** Fast Python tool installer for optional companion CLIs.
