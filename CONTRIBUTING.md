# Contributing to Holocube (`v1.2.27.12.26`)

Thank you for contributing to **Holocube (`holocube`)**!

---

## 1. Engine Repository Guard (`.holocube-engine-repo`)
The root sentinel file `.holocube-engine-repo` identifies this repository as the Holocube engine source tree.
- Customer-project routing (`using-holocube` and `hooks/session-start`) **automatically stands down** inside this repository.
- Contributor instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`) and black-box verification tests remain active.

---

## 2. Core Engineering Rules
1. **Zero Third-Party Core Dependencies:**
   - `core/tools/holocube_cli/` MUST use **Python 3.11+ standard library only**.
   - Ecosystem capabilities (`Graphify`, `Ruflo`, `StitchMCP`, `Context7`, `agent-browser`, `agent-reach`, `/watch`, Docker) are integrated via `broker.py`, `mcp_config.json`, and skills with automatic zero-friction fallbacks.
2. **Strict JSON & Path Safety:**
   - Use `strict_json.py` (duplicate-key rejection) and `paths.py` (atomic writes + workspace-boundary path checks).
3. **No Silent Host Mutations in Tests:**
   - Automated tests MUST use isolated `tempfile.TemporaryDirectory()` sandboxes and never mutate user home directories.
4. **Windows & POSIX Portability:**
   - Write UTF-8 without BOM. `hooks/session-start` MUST emit native Windows paths via `cygpath -m` on Git Bash so PowerShell invocations work cleanly in external customer repos.

---

## 3. Repository Layout

```text
.antigravity-plugin/  # Antigravity plugin manifest
.claude-plugin/       # Claude Code plugin & marketplace manifests
.codex-plugin/        # OpenAI Codex plugin manifest
assets/               # Plugin logo (assets/logo.svg)
hooks.json            # Antigravity native SessionStart hook config
mcp_config.json       # Bundled Context7 live-docs MCP server
hooks/                # Cross-platform SessionStart hook & Windows wrapper
skills/               # 14 SKILL.md department & capability playbooks
agents/               # 9 Elephant-Goldfish & QA Counterevidence Judge personas
resources/            # Review rubrics & Strix security playbooks
core/                 # Lean Python 3 stdlib CLI, DLP firewall, Beads DAG, BM25 UI engine, Mega Prompts
docs/                 # User guides, harness matrix & CLI reference
tests/                # Black-box conformance suite (tests/run_conformance.py)
website/              # Next.js 15 marketing, tutorial, departments, security & API docs site
```

---

## 4. Verification Commands

```powershell
# 1. Black-box conformance suite (9/9 checks including external-repo wrapper E2E)
py -3 tests/run_conformance.py

# 2. Official Antigravity plugin validation
agy plugin validate .

# 3. Website lint & static production build
cd website; npm run lint; npm run build
```

*(On macOS/Linux, substitute `python3` for `py -3`.)*
