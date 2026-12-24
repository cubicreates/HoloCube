# Holocube Storage Architecture (`D-05`, `D-06`, `D-16`, `D-17`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.2.0-m1`)

---

## 1. `<HOLOCUBE_HOME>` Resolution & Platform Defaults
`resolve_holocube_home()` in `core/tools/holocube_cli/storage.py` (and `core/tools/fallback_node/m1_tier0.mjs`) resolves the global root in strict precedence order:
1. Explicit CLI flag `--holocube-home <path>`
2. Environment variable `HOLOCUBE_HOME`
3. Platform default:
   - **Windows:** `%LOCALAPPDATA%\holocube` *(falls back to `%USERPROFILE%\.holocube` only if `LOCALAPPDATA` is unset)*
   - **macOS / Linux:** `~/.holocube`

Resolved paths pass `_check_segment_safety`, `_walk_check_reparse_points`, and `.holocube-engine-repo` guard checks so global storage can never be placed inside the Holocube engine source repository.

---

## 2. Four-Zone Global Storage Layout
| Zone | Directory | Owner | Purpose & Update Rules |
| :--- | :--- | :--- | :--- |
| **Zone 1** | `<HOLOCUBE_HOME>/core/` | Holocube Updater | Updater-managed canonical engine (`departments/`, `skills/`, `platform-adapters/`, `workflows/`, `tools/`). |
| **Zone 2** | `<HOLOCUBE_HOME>/company/` | CEO (User) | CEO-owned `constitution-overrides/`, `global-preferences/`, `custom-policies/`, `promoted-lessons/`, `company-manifest.json`. **Updates must never overwrite Zone 2.** |
| **Zone 3** | `<HOLOCUBE_HOME>/projects/` | Holocube Ledger Engine | Branch-independent live project control records (`<slug>--<project_id>/project-binding.json` + `ledger/`). |
| **Zone 4** | `<HOLOCUBE_HOME>/backups/` | Holocube Backup Engine | Independent verified backup snapshots (`<slug>--<project_id>/snapshots/`, `backup-catalog.json`, `restoration-evidence/`). |

---

## 3. Project-Local `.holocube/` Layout
Each customer project repository contains its own independent `.holocube/` directory:
- `project.json` — Validated against `core/schemas/project-identity.schema.json` (immutable `project_id` + version-specific `version_id`, `inherit_prior_decisions_by_default: false`).
- `.gitignore` — Excludes `runtime/` and `*.secret.local` from project Git commits.
- `PROJECT-SUMMARY.md` & `VERSION-HISTORY.md` — Project overview and version-scoped history.
- `ledger-snapshot/` — Read-only portable export from Zone 3 with `.snapshot-meta.json` SHA-256 manifest.
- `versions/<old_version_id>/` — Read-only archived records of superseded major versions.
- Version-scoped working directories: `docs/`, `specs/`, `handovers/{outbound,inbound}/`, `development/`, `qa/{reports,evidence}/`, `deployment/`, `maintenance/`, `emergency/`, `security/`.
- `runtime/{journals,locks,stash}/` — Crash-recovery SIRRP v1.1 journals (`journals/completed/`, `journal-history.jsonl`), local locks, and Class `S1` pre-operation dirty-worktree stashes.

---

## 4. Scope Isolation & Survival Guarantees
- **GLOBAL vs PROJECT vs PLATFORM:** Global CEO policies live strictly in `<HOLOCUBE_HOME>/company/`; project records live strictly in `<repo>/.holocube/` and `<HOLOCUBE_HOME>/projects/<slug>--<project_id>/`. Neither scope bleeds into the other.
- **Engine Repository Guard (`.holocube-engine-repo`):** Customer commands (`project`, `ledger`, `backup`) refuse execution (`exit 30` `ENGINE_REPO_GUARD_TRIGGERED`) inside the `holocube` engine source repository.
- **Relocation & Fresh-Host Survival:** Moving or renaming `<project-repo>` preserves `project_id`; `holocube project attach` rebinds the moved path to the existing Zone 3 ledger. On a fresh host without Zone 3, `project attach` stages `.holocube/ledger-snapshot/` as **`READ_ONLY_PENDING_RECONCILIATION`** until explicitly accepted via `ledger import-snapshot --reconcile-accept`.
- **Honest Filesystem Durability Limits:** On POSIX, Holocube applies `fsync()` on both files and parent directories (`O_RDONLY`). On Windows NTFS, Holocube applies `os.fsync()` on file descriptors, while noting honestly that Windows lacks POSIX `openat`/`O_NOFOLLOW` directory-fd guarantees and native parent-dir `fsync`.
