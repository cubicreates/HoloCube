# Holocube Read-Only Diagnostics Reference (M5)

- **Command:** `holocube diag [--holocube-home <dir>] [--project-dir <dir>]`
- **Module:** [lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)
- **Schema:** [diag-report.schema.json](file:///d:/Github/RocketSingh/core/schemas/diag-report.schema.json)

## 1. Read-Only Guarantee

`holocube diag` is **strictly read-only** (`read_only: true`). It never repairs, installs, overwrites, deletes, or migrates files.

## 2. Classification Levels

1. `Healthy` — Verified condition passes.
2. `Warning` — Non-fatal gap or missing optional configuration.
3. `Error` — Integrity failure, invalid schema, incompatible runtime, or corrupted core file.
4. `Unsupported` — Platform adapter not installed/live-tested on this host.
5. `Requires CEO action` — Missing installation or action needing explicit authorization.

## 3. Checks Performed

| Check ID | Component | What It Actually Verifies |
|---|---|---|
| `DIAG-RT-01` | `runtime_compatibility` | Python/Node versions against `runtime-compatibility.json` |
| `DIAG-ZONE-01` | `four_zone_storage` | Existence of `core/`, `company/`, `projects/`, `backups/` |
| `DIAG-CORE-01` | `core_installation_integrity` | **Actual SHA-256 hash** of every file in `install-manifest.json` (never existence alone) |
| `DIAG-SCH-01` | `schema_validity` | Strict JSON parse of all canonical schemas |
| `DIAG-REG-01` | `departments_and_skills` | Strict parse of `departments.json`, `specialists.json`, and all `skills/*/skill.json` |
| `DIAG-PLT-01` | `platform_adapters` | Honest host availability check for Antigravity, Claude Code, Codex |
| `DIAG-SEC-01` | `security_boundaries` | Explicit `POLICY_LEVEL` vs `APPLICATION_LEVEL` vs `HOST_OS_LEVEL` reminder |
| `DIAG-PROJ-01` | `project_workspace` | Optional read-only check of `.holocube/project.json` |
