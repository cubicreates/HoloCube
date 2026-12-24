# M3 Guard Enforcement Review & Targeted Improvements (M4 Follow-Up)

**Date:** 2026-12-24  
**Scope:** Targeted M3 follow-up required by CEO M4 Execution Authorization  
**Status:** Findings recorded; targeted fixes implemented in M4 without breaking M0–M3 contracts.

## 1. Three Enforcement Layers (Explicit Distinction)

Holocube must never confuse policy checks with OS-level security boundaries:

| Layer | Label | What It Actually Does | Implemented In |
|---|---|---|---|
| 1 | `POLICY_LEVEL` | Evaluates `(dept, action, target_resource, permission, scope, approval_mode)` against `departments.json` and records `guard-audit.jsonl`. Cannot stop direct edits made outside the CLI. | `holocube guard check` (M3, hardened M4) |
| 2 | `APPLICATION_LEVEL` | Runs `guard check` **before** executing a command via `subprocess.run(..., shell=False)`. Blocks unauthorized commands executed through Holocube. Cannot intercept commands run directly outside Holocube. | `holocube guard exec-checked` (M4) |
| 3 | `HOST_OS_LEVEL` | OS sandboxing, filesystem ACLs, and host-enforced tool-approval hooks. Depends on the host AI platform and user settings. | Host environment only |

## 2. Defects & Gaps Found in M3 Guard Review

### Defect `M3-GUARD-GAP-01` — `writable_canonical_paths` Not Enforced on `Modify`
- **Severity:** Medium (policy-enforcement gap)
- **Root Cause:** `core/departments/departments.json` defined `writable_canonical_paths` for every department (e.g., `Design`: `[".holocube/specs/", "docs/"]`), but `guard.py` never checked `target_resource` against those paths when `permission == "Modify"`.
- **Impact:** Calling `holocube guard check --dept Design --permission Modify --target src/app.py` returned `ALLOW`.
- **M4 Fix:** Added section `5c` in [guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py) to deny out-of-boundary `Modify` requests with `exit 40` (`DEPARTMENT_PATH_BOUNDARY_DENIED`). Verified in `M4-GUARD-01`.

### Defect `M3-GUARD-GAP-02` — Path Traversal Not Checked on `target_resource`
- **Severity:** Medium (boundary-validation gap)
- **Root Cause:** `guard.py` normalized slashes on `target_resource` but did not reject `..`, leading `/`, or drive-letter escapes on `PROJECT`-scoped requests.
- **M4 Fix:** Added section `5b` in [guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py) to reject workspace-escaping paths with `exit 40` (`GUARD_PATH_TRAVERSAL_DENIED`). Verified in `M4-GUARD-01`.

### Gap `M3-GUARD-GAP-03` — No Application-Level Execution Wrapper
- **Severity:** Medium (enforcement-boundary gap)
- **Root Cause:** M3 only offered `guard check` (advisory/policy validation). It had no command wrapper to gate actual command execution.
- **M4 Fix:** Added `holocube guard exec-checked` in [guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py) and [cli.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/cli.py), recording `enforcement_layer: "APPLICATION_LEVEL"` in `guard-audit.jsonl` and blocking unauthorized commands *before* `subprocess.run`. Verified in `M4-GUARD-01`.

### Documentation Correction `M3-CAP-01` — Overstated `AGY-APP-GUARD-01` Strength
- **Severity:** Low-Medium (honesty/evidence accuracy)
- **Root Cause:** `capabilities.json` labeled `AGY-APP-GUARD-01` as `"Preventive"` without clarifying that subagent context isolation is not OS-level permission isolation and direct user/tool edits bypass Holocube's CLI.
- **M4 Fix:** Updated [capabilities.json](file:///d:/Github/RocketSingh/core/platform-adapters/capabilities.json) to record `"enforcement_strength": "Detective"` for the local Holocube guard + context-isolation surface with explicit honest limitations.

## 3. Backward Compatibility

- `enforcement_layer` in [guard-decision.schema.json](file:///d:/Github/RocketSingh/core/schemas/guard-decision.schema.json) is optional so all M3 audit records remain 100% valid.
- All M0–M3 tests remain unmodified and passing.
