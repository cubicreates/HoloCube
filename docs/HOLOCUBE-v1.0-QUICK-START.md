# Holocube v1.0 Quick-Start Guide

**Product:** Holocube (`holocube`)  
**Version:** `1.0.0-rc.1`

---

## 1. Prerequisites

- **Python 3.11+** (tested on Python 3.13.5) — primary CLI runtime, zero external packages required.
- **Node.js 20.11+ LTS** (optional, tested on Node.js 22.18.0) — Tier-0 safety fallback.
- **Git 2.35+** (recommended) — version branching and backup bundles.
- **OpenSSH `ssh-keygen`** (optional, built into Windows 10/11, macOS, and Linux) — required for asymmetric Ed25519 CEO authorization token verification.

Check your host environment (read-only):

```powershell
py -3 -m core.tools.holocube_cli env --json
```

---

## 2. Installing Holocube

Install from a verified release archive (`holocube-1.0.0-rc.1.zip`) or canonical source directory. Use `HOLOCUBE_HOME` to choose a custom installation directory (defaults to `%LOCALAPPDATA%\holocube` on Windows or `~/.holocube` on macOS/Linux):

```powershell
# 1. Verify the release archive first
py -3 -m core.tools.holocube_cli release verify --archive dist/holocube-1.0.0-rc.1.zip --manifest dist/release-manifest.json --sums dist/SHA256SUMS.txt

# 2. Install into your chosen HOLOCUBE_HOME
py -3 -m core.tools.holocube_cli --holocube-home <TARGET_DIR> install --source-dir dist/holocube-1.0.0-rc.1.zip

# 3. Run read-only diagnostics
py -3 -m core.tools.holocube_cli --holocube-home <TARGET_DIR> diag
```

Holocube creates four isolated zones under `<HOLOCUBE_HOME>`:
- `core/` — Holocube-managed engine files (verified by SHA-256).
- `company/` — CEO-owned global policies (never overwritten by updates or uninstall).
- `projects/` — Canonical Zone 3 Umbrella Project Ledgers.
- `backups/` — Independent Zone 4 sanitized backups and update quarantine.

---

## 3. Starting a Project & Running the SDLC

```powershell
# Initialize a customer software project
py -3 -m core.tools.holocube_cli --holocube-home <TARGET_DIR> project init --project-dir <PROJECT_DIR> --name "MyProduct" --tier Medium

# Start an orchestrated SDLC workflow from a CEO idea
py -3 -m core.tools.holocube_cli --holocube-home <TARGET_DIR> workflow create --project-dir <PROJECT_DIR> --idea "Build an invoice tracker"

# Route work to Planning and generate an external Mega Prompt handover
py -3 -m core.tools.holocube_cli --holocube-home <TARGET_DIR> workflow route --project-dir <PROJECT_DIR> --workflow-id <WF_ID> --dept Planning
```

---

## 4. Backups, Recovery & Maintenance

- **Create & verify a backup:** `backup create`, `backup verify`, `backup test-restore`, `backup restore`.
- **Inspect or recover interrupted work:** `sirrp status`, `recover inspect`, `recover rollback`.
- **Maintenance is dormant by default:** Reopen only when needed with `maint open --ceo-reopen-maintenance --reason "..."`, log entries with `maint log`, hand off to Planning with `maint handover-planning`, and close back to `DORMANT` with `maint close`.
- **SecOps incidents:** Manage incidents through the 10-state defensive lifecycle via `secops create`, `secops transition`, and `secops status`.

---

## 5. Updating, Repairing & Uninstalling

- **Update:** `holocube update --source-dir <NEW_ARCHIVE_OR_DIR> --preserve-quarantine` (automatically rolls back if activation fails; never touches `company/`, `projects/`, or `backups/`).
- **Repair corrupted core files:** `holocube repair --source-dir <VERIFIED_ARCHIVE_OR_DIR>` (quarantines modified files and restores verified core files without touching user data).
- **Safe uninstall (preserves user data):** `holocube uninstall` removes only `core/engine/` while preserving `company/`, `projects/`, and `backups/`. Full data purge requires explicit interactive TTY confirmation or a valid single-use cryptographic CEO authorization token.
