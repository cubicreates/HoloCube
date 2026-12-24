# Platform Installation Compatibility Matrix (M5)

- **Evidence Register:** [capabilities.json](file:///d:/Github/RocketSingh/core/platform-adapters/capabilities.json)
- **Detector:** `_detect_platforms()` in [lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)

## 1. Platform Support Status

| Platform | Surface | Evidence Status on This Host | Host Config Mutation | Notes |
|---|---|---|---|---|
| **Google Antigravity** | Antigravity Desktop App | `locally_inspected` | **Never** (read-only detect) | `~/.gemini/antigravity` inspected read-only; CLI guard is `POLICY_LEVEL` / `APPLICATION_LEVEL` (`Detective` locally). |
| **Claude Code** | Claude Code CLI | `documentation_verified` (not installed) | **Never** | No live test fabricated; installer reports unavailable clearly. |
| **OpenAI Codex** | Codex CLI (Local) | `documentation_verified` (not installed) | **Never** | No live test fabricated; installer reports unavailable clearly. |

## 2. Security Boundary Honesty

- `holocube guard exec-checked` is **application-level enforcement** (`APPLICATION_LEVEL`), not an OS sandbox.
- Commands run directly outside Holocube's CLI bypass `guard exec-checked`.
- Installer and updater respect OS filesystem permissions and never request administrator elevation.
