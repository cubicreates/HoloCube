# Holocube Uninstallation and Data Preservation (M5)

- **Command:** `holocube uninstall [--plan] [--cancel] [--quarantine-modified] [--purge-all --ceo-authorized --confirm-purge-data]`
- **Module:** [lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)

## 1. Default Safe Behavior

Default uninstallation removes **only** `core/engine/` (Holocube-managed files) and **retains**:
- `company/`
- `projects/`
- `backups/`

## 2. Ownership & Safety Controls

- **Plan preview (`--plan`):** Read-only listing of `will_remove`, `will_retain`, `modified_after_install`, `missing_after_install`, and `ownership_conflicts`.
- **Safe cancel (`--cancel`):** Guaranteed no-op exit `0`.
- **Modified-file protection:** Blocks default uninstall if any managed file was modified after installation (`exit 20`, `UNINSTALL_MODIFIED_FILES_DETECTED`) unless `--quarantine-modified` saves copies into `backups/uninstall-quarantine/<tx_id>/`.
- **Dual-authorized full purge:** `--purge-all` is blocked (`exit 30`, `PURGE_REQUIRES_CEO_AUTH`) unless **both** `--ceo-authorized` and `--confirm-purge-data` are provided.
- **Post-uninstall verification:** Confirms every removed path no longer exists before reporting `post_uninstall_verified: true`.
