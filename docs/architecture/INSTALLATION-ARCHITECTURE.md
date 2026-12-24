# Holocube Installation Architecture (M5)

- **Command:** `holocube install [--holocube-home <dir>] [--source-dir <dir>] [--simulate-fail]`
- **Module:** [lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)
- **Schema:** [install-manifest.schema.json](file:///d:/Github/RocketSingh/core/schemas/install-manifest.schema.json)

## 1. Default Locations

- Windows: `%LOCALAPPDATA%\holocube`
- macOS / Linux: `~/.holocube`
- Override: `<HOLOCUBE_HOME>` or `--holocube-home`

## 2. Safety Guarantees

- **Zero silent dependency installs** and **no admin elevation requested**.
- **Read-only platform detection:** `~/.gemini`, `~/.claude`, and `~/.codex` are inspected read-only and never modified without explicit consent.
- **No self-install:** Rejects target directories equal to or nested inside the source repository (`exit 40`, `INVALID_INSTALL_PATH`).
- **Staged transactional activation:** Copies canonical `core/` and `skills/` into `core/.staging-<tx_id>/`, verifies every file's SHA-256 against source, writes `install-manifest.json`, renames staging to `core/engine/`, and re-verifies every hash after activation.
- **Rollback on failure:** Any staging error or interruption cleans up staging, records `ROLLED_BACK` in `core/.install-journal.json`, and returns `exit 90` (`INSTALL_FAILED_ROLLED_BACK`).
- **User-owned policy preservation:** `company/company-policy.json` is created *only* if absent and is never overwritten.
- **Idempotent repeat & conflict detection:** Re-running on an intact same-version install returns `already_installed: true` (`exit 0`). Modified managed files fail with `exit 20` (`INSTALL_CONFLICT_MODIFIED_FILES`). Version mismatch redirects to `holocube update` (`exit 30`, `INSTALL_USE_UPDATE`).
