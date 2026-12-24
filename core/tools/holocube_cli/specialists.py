"""Specialist Divisions and Ownership-Aware Task Coordination (M4).

Preserves unified Development Department accountability:
- 6 canonical specialist divisions under Development (`core/departments/specialists.json`).
- Specialists cannot exceed Development's permission ceiling or self-authorize production deploy.
- File-ownership conflict detection prevents uncontrolled simultaneous edits to the same files.
- Parallel batch planning vs serialized execution based on dependencies and owned files.
- Only Development Head can mark a task INTEGRATED, and only after verified integration checks;
  failed integration attempts are always preserved in history and Umbrella Ledger.
"""

from __future__ import annotations

import json
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .guard import guard_check, load_departments_registry
from .ledger import append_event
from .op_journal import repo_root, schemas_dir
from .output import utc_now_iso
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict


def load_specialists_registry() -> dict[str, Any]:
    data = load_file_strict(repo_root() / "core" / "departments" / "specialists.json")
    return data["specialists"]


def _tasks_dir(pdir: Path) -> Path:
    td = pdir / ".holocube" / "development" / "tasks"
    td.mkdir(parents=True, exist_ok=True)
    return td


def _task_path(pdir: Path, task_id: str) -> Path:
    return _tasks_dir(pdir) / f"{task_id}.json"


def _load_all_tasks(pdir: Path) -> list[dict[str, Any]]:
    td = _tasks_dir(pdir)
    tasks: list[dict[str, Any]] = []
    for p in sorted(td.glob("hc_task_*.json")):
        tasks.append(load_file_strict(p))
    return tasks


def _save_task(pdir: Path, task: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "specialist-task.schema.json")
    errs = validate_against_schema(task, schema)
    if errs:
        raise HolocubeError(
            error_code="TASK_SCHEMA_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Specialist task record failed schema validation.",
                why_holocube_stopped="Invalid task records cannot be saved.",
                risk_if_ignored="Broken ownership or integration tracking.",
                action_required="Fix the task fields and retry.",
            ),
        )
    safe_write_bytes(_task_path(pdir, task["task_id"]), (json.dumps(task, indent=2) + "\n").encode("utf-8"), [_tasks_dir(pdir)])


def _norm_rel(path_str: str) -> str:
    p = path_str.replace("\\", "/").strip()
    if p.startswith("./"):
        p = p[2:]
    return p


def _assert_safe_rel_path(path_str: str) -> str:
    norm = _norm_rel(path_str)
    if not norm or norm.startswith("/") or ".." in norm.split("/") or ":" in norm:
        raise HolocubeError(
            error_code="INVALID_OWNED_FILE_PATH",
            message=f"Unsafe owned file path {path_str!r}.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task specified an unsafe file path '{path_str}'.",
                why_holocube_stopped="File ownership paths must stay strictly inside the project root.",
                risk_if_ignored="Path traversal outside the workspace.",
                action_required="Use project-relative paths without '..' or drive prefixes.",
            ),
        )
    return norm


def _append_ledger_if_present(
    holocube_home: Path,
    pdir: Path,
    meta: dict[str, Any],
    *,
    actor: str,
    event_type: str,
    summary: str,
    payload: dict[str, Any],
) -> None:
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department=actor,
            event_type=event_type,
            summary=summary,
            payload=payload,
            project_dir=pdir,
        )


def specialist_list() -> dict[str, Any]:
    specs = load_specialists_registry()
    return {
        "parent_department": "Development",
        "specialist_count": len(specs),
        "specialists": list(specs.values()),
    }


def specialist_check(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    specialist: str,
    action: str,
    target_resource: str,
    permission: str,
    task_id: str | None = None,
) -> dict[str, Any]:
    """Validate specialist action against division spec, owned files, and Development's permission ceiling."""
    specs = load_specialists_registry()
    if specialist not in specs:
        raise HolocubeError(
            error_code="UNKNOWN_SPECIALIST",
            message=f"Specialist '{specialist}' is not a canonical Development specialist.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown specialist division '{specialist}'.",
                why_holocube_stopped="Only registered Development specialists may execute tasks.",
                risk_if_ignored="Unaccountable code changes.",
                action_required=f"Use one of: {', '.join(sorted(specs.keys()))}.",
            ),
        )
    spec = specs[specialist]
    dev_perms = load_departments_registry()["Development"]["allowed_permissions"]
    # Specialist can NEVER exceed Development's permission ceiling
    if permission not in spec["allowed_permissions"] or permission not in dev_perms:
        raise HolocubeError(
            error_code="SPECIALIST_PERMISSION_DENIED",
            message=f"Specialist '{specialist}' cannot perform '{permission}' (allowed: {spec['allowed_permissions']}).",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"{specialist} requested '{permission}' ({action}) on '{target_resource}'.",
                why_holocube_stopped="Specialists cannot exceed their division ceiling or Development's permissions.",
                risk_if_ignored="Privilege escalation.",
                action_required="Route the request to an authorized department or CEO.",
            ),
        )

    # Also enforce Development-level guard check (handles prod deploy gate, traversal, etc.)
    guard_rec = guard_check(
        project_dir=project_dir,
        holocube_home=holocube_home,
        dept="Development",
        action=f"specialist:{specialist}:{action}",
        target_resource=target_resource,
        permission=permission,
        scope="PROJECT",
    )

    # If modifying within a task, enforce file ownership!
    pdir, _meta = load_project_identity(project_dir)
    if permission == "Modify" and task_id:
        tp = _task_path(pdir, task_id)
        if not tp.is_file():
            raise HolocubeError(
                error_code="TASK_NOT_FOUND",
                message=f"Task '{task_id}' not found.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Task '{task_id}' does not exist.",
                    why_holocube_stopped="Cannot verify file ownership against an unknown task.",
                    risk_if_ignored="Unowned file edits.",
                    action_required="Pass a valid task ID.",
                ),
            )
        task = load_file_strict(tp)
        norm_target = _assert_safe_rel_path(target_resource)
        if task["assigned_specialist"] != specialist:
            raise HolocubeError(
                error_code="TASK_ASSIGNMENT_MISMATCH",
                message=f"Task '{task_id}' is assigned to '{task['assigned_specialist']}', not '{specialist}'.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"{specialist} tried to modify files under a task assigned to {task['assigned_specialist']}.",
                    why_holocube_stopped="Cross-specialist editing violates ownership accountability.",
                    risk_if_ignored="Conflicting edits and unclear blame.",
                    action_required="Reassign via Development Head or work on your own task.",
                ),
            )
        if norm_target not in task["owned_files"]:
            raise HolocubeError(
                error_code="FILE_OWNERSHIP_DENIED",
                message=f"File '{norm_target}' is not in task '{task_id}' owned_files: {task['owned_files']}",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"{specialist} attempted to edit '{norm_target}', which it does not own.",
                    why_holocube_stopped="Only the owning task/specialist may modify a file.",
                    risk_if_ignored="Uncontrolled parallel edits and merge conflicts.",
                    action_required="Request ownership transfer or handover through Development Head.",
                ),
            )

    return {"specialist": specialist, "decision": "ALLOW", "guard_decision_id": guard_rec["decision_id"]}


def task_create(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    title: str,
    description: str,
    specialist: str,
    owned_files: list[str],
    depends_on: list[str] | None = None,
    execution_mode: str = "parallel",
    assigned_by: str = "Development-Head",
) -> dict[str, Any]:
    specs = load_specialists_registry()
    if specialist not in specs:
        raise HolocubeError(
            error_code="UNKNOWN_SPECIALIST",
            message=f"Unknown specialist '{specialist}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown specialist '{specialist}' assigned to task.",
                why_holocube_stopped="Only canonical Development specialists can own tasks.",
                risk_if_ignored="Unaccountable task ownership.",
                action_required=f"Choose from: {', '.join(sorted(specs.keys()))}.",
            ),
        )
    if execution_mode not in ("parallel", "serialized"):
        raise HolocubeError(
            error_code="INVALID_EXECUTION_MODE",
            message=f"Invalid execution_mode {execution_mode!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid execution mode '{execution_mode}'.",
                why_holocube_stopped="Only 'parallel' and 'serialized' are supported.",
                risk_if_ignored="Ambiguous scheduling.",
                action_required="Pass 'parallel' or 'serialized'.",
            ),
        )

    norm_files = sorted({_assert_safe_rel_path(f) for f in owned_files})
    deps = list(depends_on or [])
    pdir, meta = load_project_identity(project_dir)
    existing = _load_all_tasks(pdir)
    existing_by_id = {t["task_id"]: t for t in existing}

    for dep in deps:
        if dep not in existing_by_id:
            raise HolocubeError(
                error_code="DEPENDENCY_TASK_NOT_FOUND",
                message=f"Dependency task '{dep}' does not exist.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Task references unknown dependency '{dep}'.",
                    why_holocube_stopped="Dependency graphs must reference real tasks.",
                    risk_if_ignored="Unresolvable execution order.",
                    action_required="Create the prerequisite task first.",
                ),
            )

    # Detect file-ownership conflicts with non-integrated tasks
    active_statuses = {"PENDING", "IN_PROGRESS", "HANDED_OVER", "INTEGRATION_PENDING", "FAILED_INTEGRATION"}
    for t in existing:
        if t["status"] in active_statuses and t["version_id"] == meta["version_id"]:
            overlap = sorted(set(norm_files) & set(t["owned_files"]))
            if overlap:
                # If serialized AND explicitly depends on the overlapping task, permit it!
                if execution_mode == "serialized" and t["task_id"] in deps:
                    continue
                _append_ledger_if_present(
                    holocube_home,
                    pdir,
                    meta,
                    actor="development",
                    event_type="SPECIALIST_CONFLICT_DETECTED",
                    summary=f"File ownership conflict on {overlap} with active task {t['task_id']}.",
                    payload={"overlapping_files": overlap, "existing_task_id": t["task_id"], "requested_specialist": specialist},
                )
                raise HolocubeError(
                    error_code="FILE_OWNERSHIP_CONFLICT",
                    message=f"Files {overlap} are already owned by active task '{t['task_id']}' ({t['assigned_specialist']}).",
                    exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened=f"New task for {specialist} overlaps files owned by '{t['task_id']}' ({overlap}).",
                        why_holocube_stopped="Holocube blocks uncontrolled simultaneous edits to the same files.",
                        risk_if_ignored="Overwrite bugs and merge conflicts.",
                        action_required=f"Wait for '{t['task_id']}' to integrate, or serialize with `--execution-mode serialized --depends-on {t['task_id']}`.",
                    ),
                )

    now = utc_now_iso()
    task_id = f"hc_task_{specialist.lower().replace('-', '_')}_{uuid.uuid4().hex[:6]}"
    task = {
        "schema_version": "1.0",
        "task_id": task_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "title": title,
        "description": description,
        "assigned_specialist": specialist,
        "assigned_by": assigned_by,
        "owned_files": norm_files,
        "depends_on": deps,
        "execution_mode": execution_mode,
        "status": "PENDING",
        "sirrp_tx_id": None,
        "handover_id": None,
        "changes_summary": None,
        "files_modified": [],
        "test_results": None,
        "unresolved_issues": [],
        "integration_verification": None,
        "failed_integration_attempts": [],
        "created_utc": now,
        "updated_utc": now,
    }
    _save_task(pdir, task)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        actor="development",
        event_type="SPECIALIST_TASK_CREATED",
        summary=f"Created task {task_id} for {specialist}: {title}",
        payload={"task_id": task_id, "specialist": specialist, "owned_files": norm_files, "depends_on": deps, "execution_mode": execution_mode},
    )
    return task


def task_plan(*, project_dir: str | Path) -> dict[str, Any]:
    """Compute parallel-safe execution batches from task dependencies and detect cycles."""
    pdir, meta = load_project_identity(project_dir)
    tasks = [t for t in _load_all_tasks(pdir) if t["version_id"] == meta["version_id"] and t["status"] != "INTEGRATED"]
    by_id = {t["task_id"]: t for t in tasks}

    completed = {t["task_id"] for t in _load_all_tasks(pdir) if t["status"] == "INTEGRATED"}
    remaining = set(by_id.keys())
    batches: list[list[str]] = []

    while remaining:
        ready = sorted(tid for tid in remaining if all(d in completed for d in by_id[tid]["depends_on"]))
        if not ready:
            raise HolocubeError(
                error_code="TASK_DEPENDENCY_CYCLE",
                message=f"Circular or unsatisfiable dependency detected among tasks: {sorted(remaining)}",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="Specialist tasks form a circular dependency loop.",
                    why_holocube_stopped="No valid execution order exists.",
                    risk_if_ignored="Deadlocked development schedule.",
                    action_required="Break the dependency cycle in Development Head's task plan.",
                ),
            )
        batches.append(ready)
        completed.update(ready)
        remaining -= set(ready)

    return {
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "batch_count": len(batches),
        "batches": [
            {
                "batch_index": idx + 1,
                "execution": "parallel" if len(b) > 1 else "single",
                "task_ids": b,
            }
            for idx, b in enumerate(batches)
        ],
    }


def task_start(*, project_dir: str | Path, holocube_home: Path, task_id: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    tp = _task_path(pdir, task_id)
    if not tp.is_file():
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Task '{task_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' does not exist.",
                why_holocube_stopped="Cannot start unknown task.",
                risk_if_ignored="None.",
                action_required="Check task IDs via `holocube task status`.",
            ),
        )
    task = load_file_strict(tp)
    for dep in task["depends_on"]:
        dp = _task_path(pdir, dep)
        dep_task = load_file_strict(dp) if dp.is_file() else None
        if not dep_task or dep_task["status"] != "INTEGRATED":
            raise HolocubeError(
                error_code="TASK_DEPENDENCY_UNMET",
                message=f"Dependency task '{dep}' is not INTEGRATED (status={dep_task['status'] if dep_task else 'MISSING'}).",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Task '{task_id}' cannot start because dependency '{dep}' is not integrated yet.",
                    why_holocube_stopped="Starting dependent work early causes integration drift.",
                    risk_if_ignored="Rework and broken assumptions.",
                    action_required=f"Complete and integrate '{dep}' first.",
                ),
            )
    task["status"] = "IN_PROGRESS"
    task["updated_utc"] = utc_now_iso()
    _save_task(pdir, task)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        actor="development",
        event_type="SPECIALIST_TASK_ASSIGNED",
        summary=f"Started task {task_id} ({task['assigned_specialist']}).",
        payload={"task_id": task_id, "specialist": task["assigned_specialist"]},
    )
    return task


def task_handover(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    task_id: str,
    changes_summary: str,
    files_modified: list[str],
    test_results: str,
    handover_id: str | None = None,
    unresolved_issues: list[str] | None = None,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    tp = _task_path(pdir, task_id)
    if not tp.is_file():
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Task '{task_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' does not exist.",
                why_holocube_stopped="Cannot submit handover for unknown task.",
                risk_if_ignored="None.",
                action_required="Check task IDs via `holocube task status`.",
            ),
        )
    task = load_file_strict(tp)
    norm_mod = sorted({_assert_safe_rel_path(f) for f in files_modified})
    unauthorized = sorted(set(norm_mod) - set(task["owned_files"]))
    if unauthorized:
        raise HolocubeError(
            error_code="UNOWNED_FILE_MODIFIED",
            message=f"Specialist '{task['assigned_specialist']}' reported modifying unowned files: {unauthorized}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' modified files outside its assigned ownership: {unauthorized}.",
                why_holocube_stopped="Specialists cannot silently modify files owned by other tasks or divisions.",
                risk_if_ignored="Unreviewed conflicts across specialist outputs.",
                action_required="Revert unowned edits or escalate to Development Head for explicit reassignment.",
            ),
        )

    ho_id = handover_id or f"ho_task_{task_id}"
    task["handover_id"] = ho_id
    task["changes_summary"] = changes_summary
    task["files_modified"] = norm_mod
    task["test_results"] = test_results
    task["unresolved_issues"] = list(unresolved_issues or [])
    task["status"] = "INTEGRATION_PENDING"
    task["updated_utc"] = utc_now_iso()
    _save_task(pdir, task)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        actor="development",
        event_type="SPECIALIST_TASK_HANDED_OVER",
        summary=f"Specialist {task['assigned_specialist']} handed over {task_id} (handover={ho_id}).",
        payload={
            "task_id": task_id,
            "specialist": task["assigned_specialist"],
            "handover_id": ho_id,
            "files_modified": norm_mod,
            "test_results": test_results,
            "unresolved_issues": task["unresolved_issues"],
        },
    )
    return task


def task_integrate(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    task_id: str,
    actor: str,
    verify_cmd: str,
) -> dict[str, Any]:
    """Only Development-Head may integrate a task, and only if integration verification exits 0.

    Failed integration attempts are preserved in task history and Umbrella Ledger.
    """
    if actor != "Development-Head":
        raise HolocubeError(
            error_code="INTEGRATION_AUTHORITY_DENIED",
            message=f"Only 'Development-Head' can integrate specialist tasks (got '{actor}').",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"'{actor}' attempted to mark task '{task_id}' as integrated.",
                why_holocube_stopped="Specialists cannot self-certify their own integration.",
                risk_if_ignored="Unverified specialist changes entering the codebase.",
                action_required="Route the handover to Development-Head for integration verification.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    tp = _task_path(pdir, task_id)
    if not tp.is_file():
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Task '{task_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' does not exist.",
                why_holocube_stopped="Cannot integrate unknown task.",
                risk_if_ignored="None.",
                action_required="Check task IDs via `holocube task status`.",
            ),
        )
    task = load_file_strict(tp)
    if task["status"] not in ("HANDED_OVER", "INTEGRATION_PENDING", "FAILED_INTEGRATION"):
        raise HolocubeError(
            error_code="TASK_NOT_HANDED_OVER",
            message=f"Task '{task_id}' cannot be integrated from status '{task['status']}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' has not been handed over yet (status={task['status']}).",
                why_holocube_stopped="Integration requires a formal specialist handover first.",
                risk_if_ignored="Missing change/test evidence.",
                action_required="Submit `holocube task handover` before integrating.",
            ),
        )

    proc = subprocess.run(verify_cmd, cwd=str(pdir), shell=True, capture_output=True, text=True, check=False)
    now = utc_now_iso()
    if proc.returncode != 0:
        attempt = {
            "attempt_id": f"intfail_{uuid.uuid4().hex[:8]}",
            "timestamp_utc": now,
            "verify_cmd": verify_cmd,
            "exit_code": proc.returncode,
            "reason": (proc.stderr.strip() or proc.stdout.strip() or f"Exited with code {proc.returncode}")[:400],
        }
        task["failed_integration_attempts"].append(attempt)
        task["status"] = "FAILED_INTEGRATION"
        task["updated_utc"] = now
        _save_task(pdir, task)

        _append_ledger_if_present(
            holocube_home,
            pdir,
            meta,
            actor="development",
            event_type="SPECIALIST_TASK_INTEGRATION_FAILED",
            summary=f"Integration verification failed for {task_id} (attempt={attempt['attempt_id']}, rc={proc.returncode}).",
            payload={"task_id": task_id, "attempt": attempt},
        )
        raise HolocubeError(
            error_code="INTEGRATION_VERIFICATION_FAILED",
            message=f"Integration verification failed for '{task_id}' (rc={proc.returncode}): {attempt['reason']}",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="FAILED",
            ceo_brief=CeoBrief(
                what_happened=f"Integration check for task '{task_id}' failed (exit code {proc.returncode}).",
                why_holocube_stopped="Tasks cannot be marked INTEGRATED without passing verification.",
                risk_if_ignored="Broken code integrated into the branch.",
                action_required="Review the preserved failed attempt, fix the defect, and retry integration.",
            ),
        )

    task["integration_verification"] = {
        "verified_by": actor,
        "verify_cmd": verify_cmd,
        "exit_code": 0,
        "verified_utc": now,
        "summary": (proc.stdout.strip() or "Verification command exited 0.")[:400],
    }
    task["status"] = "INTEGRATED"
    task["updated_utc"] = now
    _save_task(pdir, task)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        actor="development",
        event_type="SPECIALIST_TASK_INTEGRATED",
        summary=f"Development-Head integrated task {task_id} ({task['assigned_specialist']}).",
        payload={"task_id": task_id, "verification": task["integration_verification"]},
    )
    return task


def task_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    tasks = _load_all_tasks(pdir)
    return {
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "task_count": len(tasks),
        "tasks": tasks,
    }
