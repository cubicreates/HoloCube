# Holocube — M10 Installer and Update Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`  
**Implementation:** `core/tools/holocube_cli/lifecycle.py`, `core/tools/holocube_cli/release_ops.py`

---

## 1. Audited & Hardened Lifecycle Operations

| Operation | Behavior & Safety Guarantees | Verification |
|---|---|---|
| **Fresh Install (`install`)** | Accepts canonical source directory OR verified `.zip` release archive (`holocube-1.0.0-rc.1.zip`); detects OS, runtimes, and platforms read-only; stages into `.staging-<tx_id>`, verifies every file by SHA-256, activates atomically, creates default `company/company-policy.json` only if absent, never touches host AI configs. | **Live-Tested (`M5`, `M10-INST-01`, `M10-E2E-01`)** |
| **Existing Installation Detection** | Detects existing `install-manifest.json`; returns idempotently if identical & healthy, fails closed with `INSTALL_USE_UPDATE` on version change or `INSTALL_CONFLICT_MODIFIED_FILES` if managed files were modified. | **Live-Tested (`M5`)** |
| **Staged Update (`update`)** | Validates package & breaking-change acknowledgment, quarantines modified managed files into `backups/update-quarantine/<tx_id>/` when `--preserve-quarantine` is passed, stages & verifies SHA-256, swaps atomically, and rolls back with verified hash comparison (`rollback_verified=True`) on failure. | **Live-Tested (`M5`, `M6`, `M10-E2E-01`)** |
| **Core Repair (`repair`)** | Added in M10: repairs corrupted/missing `core/engine/` files from a verified directory or `.zip` archive, quarantines modified managed files, cleans abandoned `.staging-*` directories from interrupted installs/updates, verifies post-repair SHA-256, and preserves `company/`, `projects/`, and `backups/`. | **Live-Tested (`M10-INST-01`)** |
| **Safe Uninstallation (`uninstall`)** | Default mode removes ONLY `core/engine/` while preserving `company/`, `projects/`, and `backups/`. Full purge (`--purge-all`) requires genuine interactive TTY confirmation or a valid single-use cryptographic CEO authorization token. | **Live-Tested (`M5`, `M6-SEC-01`, `M10-E2E-01`)** |
| **Read-Only Diagnostics (`diag`)** | Strictly read-only; verifies actual on-disk SHA-256 hashes against `install-manifest.json`, validates all 30 schemas strictly, reports unavailable platforms honestly as `Unsupported`, and validates optional project workspaces. | **Live-Tested (`M5`, `M10-INST-01`, `M10-PERF-01`)** |
