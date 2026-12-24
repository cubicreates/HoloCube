# Contributing to Holocube

## Engine Repository Guard (`.holocube-engine-repo`)
The root sentinel file `.holocube-engine-repo` indicates that this directory is the canonical `holocube` engine source repository.
- Customer-project virtual-company interception (Tier 0 project routing, automatic Planning triggers, customer ledger bindings) **stands down** in this repository.
- Contributor instructions (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`), schema validators, manifest checks, and the conformance test suite remain **fully active**.

## Engineering Rules
1. **Zero third-party runtime dependencies:** Primary CLI code under `core/tools/holocube_cli/` must use Python 3.11+ standard library only. Tier-0 fallback code under `core/tools/fallback_node/` must use Node.js active LTS built-in modules only.
2. **Single canonical source:** Never duplicate schemas, compatibility baselines, or CLI contracts across Python and Node. Both runtimes must read `core/schemas/cli-contract.json` and `core/schemas/runtime-compatibility.json`.
3. **No silent runtime installation or host mutations:** Never modify `%LOCALAPPDATA%\holocube`, `~/.holocube`, `~/.gemini`, `~/.claude`, or `~/.codex` during automated tests; use isolated temporary directories.
4. **Windows & POSIX portability:** On Windows PowerShell 5.1, invoke Python via `py -3` when `python`/`python3` are not on `PATH`. Always write UTF-8 without BOM.

## Running Conformance Tests
```powershell
py -3 tests/run_conformance.py
py -3 tests/run_m1_conformance.py
py -3 tests/run_m2_conformance.py
py -3 tests/run_m3_conformance.py
```
