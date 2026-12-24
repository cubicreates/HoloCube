# Holocube Update and Migration Architecture (M5)

- **Command:** `holocube update [--holocube-home <dir>] [--source-dir <dir>] [--preserve-quarantine] [--acknowledge-breaking] [--simulate-fail]`
- **Module:** [lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)

## 1. Category Separation

Updates apply strictly to **Holocube-managed categories** inside `core/engine/`:
- `core_engine`, `schemas`, `departments`, `skills`, `platform_adapters`.

The following user/project zones are **never overwritten or deleted** by updates:
- `company/` (CEO-owned policies)
- `projects/` (project records & Umbrella Project Ledgers)
- `backups/` (verified recovery snapshots)

## 2. Pre-Activation Safety Checks

1. **Corrupt package rejection:** Parses `core/version.json` strictly and verifies `product == "holocube"` and installable files before touching `core/engine/` (`exit 10`, `UPDATE_PACKAGE_CORRUPTED`).
2. **Breaking change gate:** Major version changes or explicit `breaking_changes` metadata require `--acknowledge-breaking` (`exit 30`, `BREAKING_CHANGE_ACK_REQUIRED`).
3. **4-way customization triage:** Compares actual on-disk SHA-256 of every installed managed file against `install-manifest.json`. Local edits block the update (`exit 20`, `UPDATE_CUSTOMIZATION_CONFLICT`) unless `--preserve-quarantine` copies modified files safely into `backups/update-quarantine/<tx_id>/`.

## 3. Staged Activation & Verified Rollback

1. Snapshots current `core/engine/` SHA-256 tree (`pre_hashes`).
2. Stages new package into `core/.staging-<tx_id>/` and verifies every file hash.
3. Renames `core/engine/` → `core/.rollback-<tx_id>/` and activates staging.
4. On any error/interruption: restores `core/.rollback-<tx_id>/` → `core/engine/`, cleans staging, and verifies `restored_hashes == pre_hashes` (`rollback_verified=True/False`) in `core/.update-journal.json`.
