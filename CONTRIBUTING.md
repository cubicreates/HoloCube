# Contributing to Holocube

Thank you for contributing to **Holocube (`holocube`)**! Please read these guidelines carefully before opening a pull request.

---

## 1. Engine Repository Guard (`.holocube-engine-repo`)
The root sentinel file `.holocube-engine-repo` identifies this repository as the canonical `holocube` engine source tree (`D-16`).
- Customer-project virtual-company interception (`using-holocube` Tier-0 routing and `hooks/session-start`) **automatically stands down** inside this repository.
- Contributor rules (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), strict JSON schema validators, manifest checks, and the conformance test suites remain **fully active**.

---

## 2. Core Engineering Rules (Non-Negotiable)
1. **Zero Third-Party Runtime Dependencies (`D-09`):**
   - Primary CLI code under `core/tools/holocube_cli/` MUST use **Python 3.11+ standard library only**.
   - Tier-0 fallback code under `core/tools/fallback_node/` MUST use **Node.js active LTS built-in modules only**.
   - Optional ecosystem tools (`agent-reach`, `agent-browser`, Docker) may be probed read-only via `runtime_detect.py`, never required by core.
2. **Single Canonical Source:**
   - Never duplicate schemas or CLI contracts across Python and Node. Both runtimes read `core/schemas/cli-contract.json` and `core/schemas/runtime-compatibility.json`.
   - Locked architectural decisions **`D-00` through `D-25`** in [PHASE1-CANONICAL-BLUEPRINT.md](docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md) are authoritative.
3. **No Silent Host Mutations:**
   - Automated tests MUST NEVER modify `%LOCALAPPDATA%\holocube`, `~/.holocube`, `~/.gemini`, `~/.claude`, or `~/.codex`. Always use isolated `tempfile.TemporaryDirectory()` sandboxes.
4. **Windows & POSIX Portability:**
   - Always write UTF-8 without BOM.
   - Avoid hardcoded personal paths or workspace paths — `holocube release build` scans all managed files and blocks leaks fail-closed.

---

## 3. Repository Layout

```text
.antigravity-plugin/  # Antigravity plugin manifest
.claude-plugin/       # Claude Code plugin & marketplace manifests
.codex-plugin/        # OpenAI Codex plugin manifest
hooks/                # Cross-platform SessionStart hooks (zero-fork POSIX + Windows wrapper)
skills/               # Tier-0 router + department SKILL.md playbooks & skill.json manifests
agents/               # Elephant-Goldfish fresh-subagent reviewer & QA judge personas
resources/            # Review rubrics & Sidebar-Powered Strix security playbooks
core/                 # Canonical schemas, department contracts, Mega Prompt templates, Python & Node CLIs
docs/                 # User guides, harness matrix, CLI reference & architecture blueprint
tests/                # Black-box conformance suites (M0–M12)
```

---

## 4. Running Conformance Tests

Run with `PYTHONDONTWRITEBYTECODE=1` to keep the tree clean:

```powershell
# Core foundation & schema vectors (M0)
py -3 tests/run_conformance.py

# Native plugin, UI/UX BM25 engine, backlog DAG & memory (M11)
py -3 tests/run_m11_conformance.py

# External Mega Prompts, inbound parser, CEO dashboard & release install E2E (M12)
py -3 tests/run_m12_conformance.py
```

On macOS/Linux, substitute `python3` for `py -3`.

---

## 5. Adding New Skills, Personas, or Playbooks
- **Skills (`skills/<skill-name>/SKILL.md`):** Keep instructions concise and token-disciplined. Respect `D-07` (external chatbots handle Planning/Resourcing/Marketing/Mediation; IDE sidebar handles repo-touching execution).
- **Goldfish Personas (`agents/<name>.md`):** Require checkable `file:line` citations, anti-sycophancy, and read-only discipline.
- **Security Playbooks (`resources/security-playbooks/`):** Strictly scope dynamic testing to `localhost` / authorized staging targets and require Counterevidence Judge PoC verification.

---

## 6. Pull Request Checklist
- [ ] Zero third-party Python/Node runtime dependencies introduced.
- [ ] All relevant conformance suites (`M0`, `M11`, `M12`, and any touched milestone) pass with `0` failures.
- [ ] `holocube release build` + `holocube release verify` pass cleanly with zero secret/path leaks.
- [ ] Documentation (`README.md`, `CHANGELOG.md`, `docs/`) updated to match any CLI or skill changes.
