# Holocube Version Branching & Lifecycle Architecture (M4)

**Engine Version:** `0.5.0-m4`  
**Milestone:** M4  
**Module:** [version_branch.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/version_branch.py)  
**Schema:** [version-branch.schema.json](file:///d:/Github/RocketSingh/core/schemas/version-branch.schema.json)

## 1. Core Principles

- **Independent major versions:** Every major project version receives its own `version_id` (`hc_ver_<slug>_<rand>`), lifecycle status, Git branch reference, and version-specific documentation directory tree under `.holocube/versions/<version_id>/`.
- **No implicit decision inheritance:** `inherit_prior_decisions_by_default` is locked to `false`. Decisions from an earlier major version are only inherited when explicitly passed via `--inherit-decision`.
- **Non-destructive lifecycle:** Deprecated and archived versions retain their full documentation, history, and Git branches. Archived versions cannot be switched to (`exit 30`, `VERSION_ARCHIVED_READONLY`) without explicit status change.
- **No forced Git operations:** Holocube never runs `git reset --hard`, `git push --force`, or creates/publishes remote branches.

## 2. Lifecycle States

| Status | Meaning | Switchable | Security Maintenance |
|---|---|---|---|
| `active` | Current active major version | Yes | Yes |
| `maintenance` | Older supported major version | Yes | Yes |
| `security_only` | Security fixes / backports only | Yes | Yes |
| `deprecated` | Superseded; retained for reference | Yes | Yes (explicit) |
| `archived` | Frozen read-only historical record | No (`exit 30`) | No (`exit 30`) |

## 3. Branch Safety Protocol

Before creating or switching branches:
1. Verify repository identity via `load_project_identity`.
2. Inspect Git working tree via `git status --porcelain` (ignoring `.holocube/` internal tracking).
3. Block with `exit 20` (`DIRTY_WORKTREE_BLOCKED`) if uncommitted changes exist.
4. Open a SIRRP transaction (`sirrp_begin`) with step markers (`STARTED` → `COMPLETED_VERIFIED`).
5. Execute non-destructive `git branch`, `git checkout`, or `git worktree add`.
6. Update `.holocube/versions/registry.json` and (on checkout/switch) `.holocube/project.json`.
7. Complete SIRRP archival (`sirrp_end`) and append Zone 3 ledger event (`VERSION_BRANCH_CREATED`, `VERSION_BRANCH_SWITCHED`, `VERSION_BRANCH_DEPRECATED`, `VERSION_BRANCH_ARCHIVED`, `VERSION_SECURITY_MAINTENANCE_RECORDED`).

If an interruption occurs mid-operation, the SIRRP journal remains intact for inspection and recovery via `holocube recover inspect`.

## 4. Per-Version Documentation Layout

```text
.holocube/versions/<version_id>/
  VERSION-HISTORY.md
  specs/
  development/
  qa/
  deployment/
  maintenance/
  security/
```

## 5. CLI Commands

- `holocube version-branch create --project-dir . --version-label 2.0 [--inherit-decision D-01] [--branch-name ...] [--worktree-path ...] [--checkout] [--no-git-branch]`
- `holocube version-branch list --project-dir .`
- `holocube version-branch switch --project-dir . --version-id <id>`
- `holocube version-branch set-status --project-dir . --version-id <id> --status <status> --reason "..."`
- `holocube version-branch compare --project-dir . --from-version <v1> --to-version <v2>`
- `holocube version-branch security-maint --project-dir . --version-id <id> --summary "..." --severity <low|medium|high|critical> [--backport-of <id>]`
