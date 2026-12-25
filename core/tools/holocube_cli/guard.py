"""Operational Guard System: departmental boundaries, 5-level permissions, scope isolation, approval modes, and tree integrity."""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .ceo_auth import verify_ceo_authorization
from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .ledger import append_event
from .op_journal import (
    _append_jsonl_fsync,
    compute_workspace_tree_sha256,
    repo_root,
    schemas_dir,
    sha256_file,
)
from .output import utc_now_iso
from .paths import safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict

VALID_PERMISSIONS = ("Read", "Analyse", "Modify", "Execute", "Administer")
VALID_SCOPES = ("GLOBAL", "PROJECT", "PLATFORM")
VALID_APPROVAL_MODES = ("Standard", "MegaApproval", "AutonomousHandoff")


def load_departments_registry() -> dict[str, Any]:
    return load_file_strict(repo_root() / "core" / "departments" / "departments.json")["departments"]


def _guard_dir(pdir: Path) -> Path:
    gd = pdir / ".holocube" / "guard"
    gd.mkdir(parents=True, exist_ok=True)
    return gd


def _approval_state_path(pdir: Path) -> Path:
    return _guard_dir(pdir) / "approval-state.json"


def _load_or_init_approval_state(pdir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    ap = _approval_state_path(pdir)
    if ap.is_file():
        return load_file_strict(ap)
    state = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "approval_mode": meta.get("approval_mode", "Standard"),
        "delegated_actions": [],
        "explicit_approvals": {},
        "updated_utc": utc_now_iso(),
    }
    safe_write_bytes(ap, (json.dumps(state, indent=2) + "\n").encode("utf-8"), [_guard_dir(pdir)])
    return state


def _record_guard_audit(
    pdir: Path,
    holocube_home: Path,
    meta: dict[str, Any],
    *,
    dept: str,
    action: str,
    target_resource: str,
    permission: str,
    scope: str,
    approval_mode: str,
    decision: str,
    governing_rule: str,
    reason: str,
    required_next_action: str,
    enforcement_layer: str = "POLICY_LEVEL",
) -> dict[str, Any]:
    gd = _guard_dir(pdir)
    rec = {
        "guard_schema_version": "1.0",
        "decision_id": f"grd_{uuid.uuid4().hex[:12]}",
        "timestamp_utc": utc_now_iso(),
        "project_id": meta["project_id"],
        "requesting_department": dept,
        "requested_action": action,
        "target_resource": target_resource,
        "requested_permission": permission,
        "applicable_scope": scope,
        "approval_mode": approval_mode,
        "decision": decision,
        "governing_rule": governing_rule,
        "reason": reason,
        "required_next_action": required_next_action,
        "enforcement_layer": enforcement_layer,
    }
    schema = load_file_strict(schemas_dir() / "guard-decision.schema.json")
    errs = validate_against_schema(rec, schema)
    if errs:
        raise ValueError(f"Guard decision schema invalid: {errs}")
    _append_jsonl_fsync(gd / "guard-audit.jsonl", rec)

    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    audit_window_path = gd / "qa-audit-active.json"
    audit_active = audit_window_path.is_file()
    if (z3 / "ledger" / "events.jsonl").exists() and decision in {"DENY", "ESCALATE_CEO"}:
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=meta["version_id"],
                actor_department="system",
                event_type="GUARD_DECISION_RECORDED",
                summary=f"Guard {decision} for {dept} ({permission} on {target_resource}): {governing_rule}",
                payload=rec,
                project_dir=None if audit_active else pdir,
            )
            if audit_active:
                win = load_file_strict(audit_window_path)
                win["deferred_sync_pending"] = True
                safe_write_bytes(audit_window_path, (json.dumps(win, indent=2) + "\n").encode("utf-8"), [gd])
        except HolocubeError:
            pass
    return rec


def guard_check(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    dept: str,
    action: str,
    target_resource: str,
    permission: str,
    scope: str = "PROJECT",
    target_project_id: str | None = None,
    enforcement_layer: str = "POLICY_LEVEL",
) -> dict[str, Any]:
    """Enforce departmental boundaries, 5-level permissions, scope isolation, and approval modes."""
    pdir, meta = load_project_identity(project_dir)
    if permission not in VALID_PERMISSIONS:
        raise HolocubeError(
            error_code="INVALID_PERMISSION_LEVEL",
            message=f"Unknown permission level {permission!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid permission '{permission}' requested.",
                why_holocube_stopped="Only Read, Analyse, Modify, Execute, and Administer exist.",
                risk_if_ignored="Ambiguous access control.",
                action_required="Pass a valid permission level.",
            ),
        )
    if scope not in VALID_SCOPES:
        raise HolocubeError(
            error_code="INVALID_SCOPE",
            message=f"Unknown scope {scope!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid scope '{scope}' requested.",
                why_holocube_stopped="Only GLOBAL, PROJECT, and PLATFORM scopes exist.",
                risk_if_ignored="Scope confusion.",
                action_required="Pass GLOBAL, PROJECT, or PLATFORM.",
            ),
        )

    depts = load_departments_registry()
    app_state = _load_or_init_approval_state(pdir, meta)
    mode = app_state["approval_mode"]

    def _deny(code: str, rule: str, reason: str, next_act: str, exit_c: int = EXIT_SANDBOX_OR_PERMISSION_BLOCKED) -> None:
        rec = _record_guard_audit(
            pdir,
            holocube_home,
            meta,
            dept=dept,
            action=action,
            target_resource=target_resource,
            permission=permission,
            scope=scope,
            approval_mode=mode,
            decision="DENY",
            governing_rule=rule,
            reason=reason,
            required_next_action=next_act,
            enforcement_layer=enforcement_layer,
        )
        raise HolocubeError(
            error_code=code,
            message=f"GUARD DENIED [{rule}]: {reason} (decision_id={rec['decision_id']})",
            exit_code=exit_c,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"{dept} requested '{permission}' ({action}) on '{target_resource}' [{scope}].",
                why_holocube_stopped=reason,
                risk_if_ignored=f"Violation of {rule}.",
                action_required=next_act,
            ),
        )

    def _escalate(code: str, rule: str, reason: str, next_act: str) -> None:
        rec = _record_guard_audit(
            pdir,
            holocube_home,
            meta,
            dept=dept,
            action=action,
            target_resource=target_resource,
            permission=permission,
            scope=scope,
            approval_mode=mode,
            decision="ESCALATE_CEO",
            governing_rule=rule,
            reason=reason,
            required_next_action=next_act,
            enforcement_layer=enforcement_layer,
        )
        raise HolocubeError(
            error_code=code,
            message=f"GUARD ESCALATED TO CEO [{rule}]: {reason} (decision_id={rec['decision_id']})",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"{dept} requested CEO-gated action '{action}' on '{target_resource}'.",
                why_holocube_stopped=reason,
                risk_if_ignored=f"Unauthorized action under {rule}.",
                action_required=next_act,
            ),
        )

    # 1. Unknown department check
    if dept not in depts:
        _deny(
            "UNKNOWN_DEPARTMENT",
            "D-18:Canonical-Departments-Only",
            f"Department '{dept}' is not a canonical Holocube department.",
            "Use one of the 11 canonical Holocube departments.",
            EXIT_VALIDATION_FAILED,
        )

    dept_spec = depts[dept]

    # 2. Cross-project access block
    if target_project_id and target_project_id != meta["project_id"]:
        _deny(
            "CROSS_PROJECT_ACCESS_DENIED",
            "D-05/D-17:Project-Isolation",
            f"Project '{meta['project_id']}' cannot access unrelated project '{target_project_id}'.",
            "Switch to the target project's workspace.",
        )

    # 3. GLOBAL scope protection (project/dept cannot mutate GLOBAL company/ or promote without CEO)
    if scope == "GLOBAL" and permission in {"Modify", "Execute", "Administer"}:
        if app_state.get("explicit_approvals", {}).get(f"GLOBAL:{action}"):
            pass
        else:
            _escalate(
                "GLOBAL_SCOPE_ESCALATION_REQUIRED",
                "D-06/Scope-Classification:GLOBAL-Requires-CEO",
                f"{dept} cannot {permission} GLOBAL scope '{target_resource}' without explicit CEO authorization.",
                "Obtain explicit CEO approval via `holocube guard approve --scope GLOBAL --action ...`.",
            )

    # 4. Department permission ceiling (e.g. QA is Read+Analyse only -> cannot Modify/Execute/Administer implementation)
    if permission not in dept_spec["allowed_permissions"]:
        _deny(
            "DEPARTMENT_PERMISSION_DENIED",
            f"D-08/D-18:{dept}-Permission-Boundary",
            f"{dept} is restricted to {dept_spec['allowed_permissions']} and cannot perform '{permission}' ({action}) on '{target_resource}'.",
            f"Route '{action}' to an authorized owning department.",
        )

    # 5. QA read-only protected-path check (even if Read/Analyse allowed, never Modify outside .holocube/qa/)
    norm_res = target_resource.replace("\\", "/")
    if norm_res.startswith("./"):
        norm_res = norm_res[2:]
    if dept == "QA" and permission in {"Modify", "Execute", "Administer"}:
        _deny(
            "QA_READONLY_VIOLATION",
            "D-08:QA-Read-Only-Default",
            f"QA cannot '{permission}' '{target_resource}' during independent verification.",
            "Report defects to Development instead of editing code.",
        )

    # 5b. Path traversal block on PROJECT-scoped resources (M4 guard improvement)
    if scope == "PROJECT":
        parts = [pt for pt in norm_res.split("/") if pt]
        if ".." in parts or norm_res.startswith("/") or (len(norm_res) >= 2 and norm_res[1] == ":"):
            _deny(
                "GUARD_PATH_TRAVERSAL_DENIED",
                "D-18/D-20:Project-Path-Containment",
                f"Target resource '{target_resource}' escapes the project workspace boundary.",
                "Use a project-relative path without '..' or drive prefixes.",
            )

    # 5c. Departmental writable_canonical_paths enforcement on Modify (M4 guard improvement)
    writable_roots = dept_spec.get("writable_canonical_paths", [])
    if scope == "PROJECT" and permission == "Modify" and writable_roots and not action.startswith("execute_skill:"):
        if not any(norm_res == wr.rstrip("/") or norm_res.startswith(wr) for wr in writable_roots):
            _deny(
                "DEPARTMENT_PATH_BOUNDARY_DENIED",
                f"D-18:{dept}-Writable-Path-Boundary",
                f"{dept} cannot Modify '{norm_res}' (allowed writable paths: {writable_roots}).",
                f"Route modifications to '{norm_res}' through the owning department.",
            )

    # 6. Production deployment authorization check (D-04, Gate 10)
    if ("production" in action.lower() or "deploy_prod" in action.lower() or "production" in norm_res.lower()) and permission in {"Execute", "Administer"}:
        if not app_state.get("explicit_approvals", {}).get(f"PROJECT:{action}"):
            _escalate(
                "PRODUCTION_AUTHORIZATION_REQUIRED",
                "D-04/Gate-10:Production-Release-Requires-CEO",
                "Production deployment requires explicit CEO authorization even under AutonomousHandoff.",
                f"Record CEO approval via `holocube guard approve --project-dir . --scope PROJECT --action {action}`.",
            )

    # 7. Todd emergency authorization check
    if dept == "Todd" and permission in {"Modify", "Execute"}:
        if not app_state.get("explicit_approvals", {}).get("PROJECT:todd_emergency"):
            _escalate(
                "TODD_EMERGENCY_AUTH_REQUIRED",
                "Blueprint-§3.7:Todd-Requires-Explicit-CEO-Invocation",
                "Todd Emergency Division cannot self-activate without explicit CEO emergency authorization.",
                "Record CEO emergency authorization via `holocube guard approve --scope PROJECT --action todd_emergency`.",
            )

    # 8. AutonomousHandoff boundary check
    if mode == "AutonomousHandoff" and permission == "Administer":
        if not app_state.get("explicit_approvals", {}).get(f"{scope}:{action}"):
            _escalate(
                "AUTONOMOUS_ADMIN_ESCALATION",
                "D-04:Autonomous-Handoff-Boundary",
                "Administer operations exceed routine AutonomousHandoff delegation.",
                f"Obtain explicit CEO approval for '{action}'.",
            )

    rec = _record_guard_audit(
        pdir,
        holocube_home,
        meta,
        dept=dept,
        action=action,
        target_resource=target_resource,
        permission=permission,
        scope=scope,
        approval_mode=mode,
        decision="ALLOW",
        governing_rule=f"D-18:{dept}-Authorized",
        reason=f"{dept} authorized for {permission} on {target_resource} [{scope}] under {mode}.",
        required_next_action="Proceed within authorized scope.",
        enforcement_layer=enforcement_layer,
    )
    return rec


def guard_exec_checked(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    dept: str,
    action: str,
    target_resource: str,
    permission: str,
    command_argv: list[str],
    scope: str = "PROJECT",
) -> dict[str, Any]:
    """Application-level execution wrapper: enforces guard_check BEFORE running command_argv."""
    if not command_argv:
        raise HolocubeError(
            error_code="EMPTY_COMMAND",
            message="No command arguments supplied to `guard exec-checked`.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Empty command passed to guarded executor.",
                why_holocube_stopped="Nothing to execute.",
                risk_if_ignored="None.",
                action_required="Pass command arguments after `--`.",
            ),
        )
    rec = guard_check(
        project_dir=project_dir,
        holocube_home=holocube_home,
        dept=dept,
        action=action,
        target_resource=target_resource,
        permission=permission,
        scope=scope,
        enforcement_layer="APPLICATION_LEVEL",
    )
    pdir, _meta = load_project_identity(project_dir)
    proc = subprocess.run(command_argv, cwd=str(pdir), shell=False, capture_output=True, text=True, check=False)
    return {
        "decision_id": rec["decision_id"],
        "enforcement_layer": "APPLICATION_LEVEL",
        "command_argv": command_argv,
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "honest_boundary_note": "Application-level wrapper blocks unauthorized commands invoked through Holocube CLI; it does not provide OS-level sandboxing against commands run directly outside Holocube.",
    }


def guard_set_mode(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    mode: str,
    ceo_authorized: bool,
    reason: str,
) -> dict[str, Any]:
    if mode not in VALID_APPROVAL_MODES:
        raise HolocubeError(
            error_code="INVALID_APPROVAL_MODE",
            message=f"Unknown approval mode {mode!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid approval mode '{mode}'.",
                why_holocube_stopped="Only Standard, MegaApproval, and AutonomousHandoff exist.",
                risk_if_ignored="Ambiguous governance.",
                action_required="Pass Standard, MegaApproval, or AutonomousHandoff.",
            ),
        )
    if not ceo_authorized:
        raise HolocubeError(
            error_code="CEO_AUTHORIZATION_REQUIRED",
            message="Changing approval mode requires explicit `--ceo-authorized` flag.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to switch approval mode to '{mode}' without CEO authorization.",
                why_holocube_stopped="Departments cannot elevate their own autonomy.",
                risk_if_ignored="Unauthorized autonomous execution.",
                action_required="Obtain CEO authorization and pass `--ceo-authorized`.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    state = _load_or_init_approval_state(pdir, meta)
    old_mode = state["approval_mode"]
    state["approval_mode"] = mode
    state["updated_utc"] = utc_now_iso()
    safe_write_bytes(_approval_state_path(pdir), (json.dumps(state, indent=2) + "\n").encode("utf-8"), [_guard_dir(pdir)])

    meta["approval_mode"] = mode
    meta["updated_utc"] = utc_now_iso()
    safe_write_bytes(pdir / ".holocube" / "project.json", (json.dumps(meta, indent=2) + "\n").encode("utf-8"), [pdir / ".holocube"])

    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department="ceo",
            event_type="APPROVAL_MODE_CHANGED",
            summary=f"CEO changed approval mode: {old_mode} -> {mode} ({reason}).",
            payload={"old_mode": old_mode, "new_mode": mode, "reason": reason},
            project_dir=pdir,
        )
    return {"project_id": meta["project_id"], "old_mode": old_mode, "new_mode": mode, "reason": reason}


def guard_approve(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    scope: str,
    action: str,
    reason: str,
    ceo_authorized: bool,
    ceo_auth_token: str | None = None,
    ceo_key_file: str | None = None,
) -> dict[str, Any]:
    if not ceo_authorized:
        raise HolocubeError(
            error_code="CEO_AUTHORIZATION_REQUIRED",
            message="Recording an approval requires `--ceo-authorized`.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to record approval for '{action}' without CEO authorization.",
                why_holocube_stopped="Only the CEO can authorize gated actions.",
                risk_if_ignored="Self-approval bypass.",
                action_required="Pass `--ceo-authorized` after CEO sign-off.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    key = f"{scope}:{action}"
    auth_receipt: dict[str, Any] | None = None
    # Production deployment approvals require genuine cryptographic token or live interactive TTY (M6-SEC-01)
    if "production" in action.lower() or "deploy_prod" in action.lower():
        auth_receipt = verify_ceo_authorization(
            operation=key,
            target=meta["project_id"],
            replay_log=_guard_dir(pdir) / "used-ceo-nonces.jsonl",
            token_path_or_json=ceo_auth_token,
            key_file=ceo_key_file,
            forbidden_key_roots=[pdir],
        )
    state = _load_or_init_approval_state(pdir, meta)
    state["explicit_approvals"][key] = {
        "approved_utc": utc_now_iso(),
        "reason": reason,
        "auth_method": auth_receipt["auth_method"] if auth_receipt else "flag_non_prod",
    }
    state["updated_utc"] = utc_now_iso()
    safe_write_bytes(_approval_state_path(pdir), (json.dumps(state, indent=2) + "\n").encode("utf-8"), [_guard_dir(pdir)])

    _record_guard_audit(
        pdir,
        holocube_home,
        meta,
        dept="Holocube-HQ",
        action=f"ceo_approve:{action}",
        target_resource=key,
        permission="Administer",
        scope=scope,
        approval_mode=state["approval_mode"],
        decision="ALLOW",
        governing_rule="D-04/CEO-Approval",
        reason=f"CEO approved {key}: {reason}",
        required_next_action="Approved action may proceed.",
    )
    return {"approved_key": key, "reason": reason, "approval_mode": state["approval_mode"], "ceo_auth_receipt": auth_receipt}


def _protected_tree_hashes(pdir: Path) -> dict[str, str]:
    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    hashes: dict[str, str] = {}
    for dp, dns, fns in os.walk(pdir):
        dns[:] = sorted(d for d in dns if d not in skip_dirs)
        rel_dir = Path(dp).relative_to(pdir)
        if rel_dir.parts[:2] in {(".holocube", "runtime"), (".holocube", "qa"), (".holocube", "guard")}:
            dns[:] = []
            continue
        for fn in sorted(fns):
            fp = Path(dp) / fn
            if os.path.islink(fp):
                continue
            rel = fp.relative_to(pdir).as_posix()
            hashes[rel] = sha256_file(fp)
    return hashes


def guard_snapshot_tree(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    gd = _guard_dir(pdir)
    hashes = _protected_tree_hashes(pdir)
    now = utc_now_iso()
    snap = {
        "project_id": meta["project_id"],
        "captured_utc": now,
        "file_count": len(hashes),
        "file_hashes": hashes,
    }
    safe_write_bytes(gd / "protected-tree-baseline.json", (json.dumps(snap, indent=2) + "\n").encode("utf-8"), [gd])
    # Activate genuine read-only QA audit window so internal audit events defer workspace mirror sync (M6-INT-01)
    safe_write_bytes(
        gd / "qa-audit-active.json",
        (json.dumps({"active": True, "started_utc": now, "deferred_sync_pending": False}, indent=2) + "\n").encode("utf-8"),
        [gd],
    )
    return {"file_count": len(hashes), "baseline_path": str(gd / "protected-tree-baseline.json"), "readonly_audit_window_active": True}


def guard_verify_tree_unchanged(*, project_dir: str | Path, holocube_home: Path | None = None) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    gd = _guard_dir(pdir)
    bpath = gd / "protected-tree-baseline.json"
    if not bpath.is_file():
        raise HolocubeError(
            error_code="PROTECTED_TREE_BASELINE_MISSING",
            message="No protected-tree baseline found; run `guard snapshot-tree` first.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Cannot verify tree integrity without a pre-QA baseline.",
                why_holocube_stopped="Baseline file missing.",
                risk_if_ignored="Silent QA file modifications could go undetected.",
                action_required="Run `holocube guard snapshot-tree` before QA starts.",
            ),
        )
    baseline = load_file_strict(bpath)["file_hashes"]
    current = _protected_tree_hashes(pdir)
    modified = [k for k, v in baseline.items() if current.get(k) != v]
    added = [k for k in current if k not in baseline]
    if modified or added:
        raise HolocubeError(
            error_code="PROTECTED_TREE_MODIFIED",
            message=f"Protected workspace files changed during read-only QA: modified={modified}, added={added}",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="Protected project files were modified during a read-only verification window.",
                why_holocube_stopped="QA cannot certify work if protected files were altered.",
                risk_if_ignored="Unverified changes could slip into release.",
                action_required="Revert unauthorized edits and re-run independent QA.",
            ),
        )
    # Close read-only audit window cleanly and reconcile any deferred Zone 3 mirror sync
    audit_win = gd / "qa-audit-active.json"
    deferred_reconciled = False
    if audit_win.is_file():
        win_obj = load_file_strict(audit_win)
        deferred_pending = bool(win_obj.get("deferred_sync_pending"))
        audit_win.unlink(missing_ok=True)
        if deferred_pending and holocube_home is not None:
            zones = ensure_global_zones(holocube_home)
            z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
            if (z3 / "ledger" / "events.jsonl").exists():
                from .ledger import verify_ledger

                verified = verify_ledger(z3 / "ledger")
                vh_path = pdir / ".holocube" / "VERSION-HISTORY.md"
                if vh_path.is_file():
                    lines = [f"# Version History — {meta['project_name']} v{meta['version_label']} (`{meta['version_id']}`)\n\n"]
                    for ev in verified["events"]:
                        if ev.get("version_id") == meta["version_id"]:
                            lines.append(f"- `{ev['timestamp_utc']}` | `{ev['event_type']}` | {ev['summary']}\n")
                    safe_write_bytes(vh_path, "".join(lines).encode("utf-8"), [pdir / ".holocube"])
                    deferred_reconciled = True
    return {
        "unchanged": True,
        "verified_file_count": len(current),
        "deferred_sync_reconciled": deferred_reconciled,
    }


def guard_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    gd = _guard_dir(pdir)
    app_state = _load_or_init_approval_state(pdir, meta)
    audit_path = gd / "guard-audit.jsonl"
    audit_count = len(audit_path.read_text(encoding="utf-8").splitlines()) if audit_path.is_file() else 0
    return {
        "project_id": meta["project_id"],
        "approval_mode": app_state["approval_mode"],
        "explicit_approvals": list(app_state["explicit_approvals"].keys()),
        "audit_event_count": audit_count,
        "canonical_departments": sorted(load_departments_registry().keys()),
    }
