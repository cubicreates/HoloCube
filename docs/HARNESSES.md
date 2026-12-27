# Supported Harnesses & Multi-Plugin Priority (`v1.3.27.12.26`)

Holocube ships multi-harness manifests in one canonical repository so all **14 skills, 9 Goldfish agents, 1 bundled MCP server (`context7`), and 1 `SessionStart` hook** work cleanly across Antigravity, Claude Code, and OpenAI Codex.

---

## Harness Compatibility Matrix

| Harness | Plugin Manifest & Hook | Fresh Subagent Tool | Verification Basis |
| :--- | :--- | :--- | :--- |
| **Google Antigravity** | `.antigravity-plugin/plugin.json` + `hooks.json` + `mcp_config.json` + `assets/logo.svg` | `invoke_subagent` (+ native `browser` & `StitchMCP`) | **Live-Tested (`agy plugin validate` + `agy plugin install`)** |
| **Claude Code** | `.claude-plugin/plugin.json` + `.claude-plugin/marketplace.json` + `hooks/hooks.json` | `Agent` | Spec-compliant |
| **OpenAI Codex** | `.codex-plugin/plugin.json` + `skills/using-holocube/SKILL.md` | `spawn_agent` | Spec-compliant |
| **Standalone CLI** | `core/tools/holocube_cli/` + `core/tools/wrappers/` | Scripted / manual | **Live-Tested (Python 3.13, external-repo E2E)** |

---

## Making Holocube the Front-Foot Plugin (Multi-Plugin Priority)
If you have multiple coding/workflow plugins installed simultaneously (for example, `superpowers` alongside `holocube`), follow these 3 rules so Holocube always takes the front foot:
1. **Disable Overlapping SDLC Routers:** Holocube already incorporates TDD, Git worktrees, debugging, and verification. Disable competing general SDLC plugins (e.g. `agy plugin disable superpowers`) so two `SessionStart` hooks don't fight for routing control.
2. **Pin Holocube in Your Workspace `AGENTS.md` / `CLAUDE.md` / `GEMINI.md`:** Workspace-level instruction files outrank global plugins in Antigravity, Claude Code, and Codex. Add:
   ```markdown
   Primary SDLC Orchestrator: Holocube. Always route through `using-holocube` first.
   ```
3. **Check Active Capabilities Anytime:** Run `holocube doctor --project-dir .` to inspect all **14 integrated capabilities** and their active primary/fallback paths.
