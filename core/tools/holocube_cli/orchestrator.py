"""Holocube M8 Central SDLC Orchestration Engine.

Coordinates all 11 canonical departments across a formal 12-state workflow machine,
supporting Agile, Incremental, Iterative, Waterfall, and Hybrid methodologies while
preserving departmental authority boundaries, external-first manual CEO couriers,
read-only independent QA, Maintenance dormancy, Todd explicit CEO invocation,
SecOps DEFCON/committee rules, and Zone 3 Umbrella Project Ledger durability.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from .ceo_auth import verify_ceo_authorization
from .departments_engine import dept_activate, dept_submit_output
from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .guard import guard_snapshot_tree, guard_verify_tree_unchanged
from .ledger import append_event
from .op_journal import schemas_dir
from .output import utc_now_iso
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict, loads_strict

VALID_METHODOLOGIES = ("Agile", "Incremental", "Iterative", "Waterfall", "Hybrid")
EXTERNAL_FIRST_DEPTS = frozenset({"Planning", "Resourcing", "Marketing", "Mediator"})

# Formal 12-state workflow transition table
VALID_TRANSITIONS: dict[str, set[str]] = {
    "CREATED": {"READY", "CANCELLED"},
    "READY": {"ACTIVE", "AWAITING_EXTERNAL_HANDOVER", "PAUSED", "CANCELLED"},
    "ACTIVE": {
        "ACTIVE",
        "AWAITING_EXTERNAL_HANDOVER",
        "AWAITING_CEO_DECISION",
        "QA_IN_PROGRESS",
        "BLOCKED",
        "FAILED",
        "PAUSED",
        "RECOVERY_REQUIRED",
        "COMPLETED",
        "CANCELLED",
    },
    "AWAITING_EXTERNAL_HANDOVER": {
        "ACTIVE",
        "AWAITING_EXTERNAL_HANDOVER",
        "AWAITING_CEO_DECISION",
        "BLOCKED",
        "PAUSED",
        "RECOVERY_REQUIRED",
        "CANCELLED",
    },
    "AWAITING_CEO_DECISION": {
        "ACTIVE",
        "AWAITING_EXTERNAL_HANDOVER",
        "BLOCKED",
        "PAUSED",
        "COMPLETED",
        "CANCELLED",
    },
    "QA_IN_PROGRESS": {
        "ACTIVE",
        "AWAITING_CEO_DECISION",
        "BLOCKED",
        "FAILED",
        "RECOVERY_REQUIRED",
        "CANCELLED",
    },
    "BLOCKED": {"ACTIVE", "AWAITING_EXTERNAL_HANDOVER", "AWAITING_CEO_DECISION", "RECOVERY_REQUIRED", "CANCELLED"},
    "FAILED": {"RECOVERY_REQUIRED", "ACTIVE", "CANCELLED"},
    "PAUSED": {"ACTIVE", "AWAITING_EXTERNAL_HANDOVER", "AWAITING_CEO_DECISION", "CANCELLED"},
    "RECOVERY_REQUIRED": {"ACTIVE", "PAUSED", "AWAITING_EXTERNAL_HANDOVER", "CANCELLED"},
    "COMPLETED": set(),
    "CANCELLED": set(),
}

SDLC_STAGES = [
    "planning",
    "resourcing",
    "design",
    "development",
    "qa",
    "ceo_review",
    "deployment_prep",
]

DEPT_TO_STAGE = {
    "Planning": "planning",
    "Resourcing": "resourcing",
    "Design": "design",
    "Development": "development",
    "QA": "qa",
    "Deployment": "deployment_prep",
    "Todd": "emergency_todd",
    "SecOps": "secops_incident",
    "Mediator": "mediation",
}


def _wf_dir(pdir: Path) -> Path:
    wd = pdir / ".holocube" / "workflow"
    wd.mkdir(parents=True, exist_ok=True)
    return wd


def _wf_path(pdir: Path, workflow_id: str) -> Path:
    return _wf_dir(pdir) / f"{workflow_id}.json"


def _save_workflow(pdir: Path, wf: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "workflow-state.schema.json")
    errs = validate_against_schema(wf, schema)
    if errs:
        raise HolocubeError(
            error_code="WORKFLOW_STATE_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Workflow state failed schema validation.",
                why_holocube_stopped="Invalid workflow state cannot be persisted.",
                risk_if_ignored="Orchestration state corruption.",
                action_required="Inspect workflow state fields.",
            ),
        )
    safe_write_bytes(_wf_path(pdir, wf["workflow_id"]), (json.dumps(wf, indent=2) + "\n").encode("utf-8"), [_wf_dir(pdir)])


def _load_workflow_checked(pdir: Path, meta: dict[str, Any], workflow_id: str) -> dict[str, Any]:
    wp = _wf_path(pdir, workflow_id)
    if not wp.is_file():
        raise HolocubeError(
            error_code="WORKFLOW_NOT_FOUND",
            message=f"Workflow '{workflow_id}' not found in project '{meta['project_id']}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Workflow '{workflow_id}' does not exist in this workspace.",
                why_holocube_stopped="Cannot operate on an unknown or cross-project workflow.",
                risk_if_ignored="Cross-project contamination.",
                action_required="Check workflow IDs inside this project.",
            ),
        )
    wf = load_file_strict(wp)
    if wf["project_id"] != meta["project_id"]:
        raise HolocubeError(
            error_code="CROSS_PROJECT_WORKFLOW_DENIED",
            message=f"Workflow '{workflow_id}' belongs to '{wf['project_id']}', not '{meta['project_id']}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted to access a workflow belonging to a different project.",
                why_holocube_stopped="Strict project isolation prevents cross-project workflow access.",
                risk_if_ignored="Data leakage across projects.",
                action_required="Switch to the owning project's workspace.",
            ),
        )
    if wf["version_id"] != meta["version_id"]:
        raise HolocubeError(
            error_code="CROSS_VERSION_WORKFLOW_DENIED",
            message=f"Workflow '{workflow_id}' is bound to version '{wf['version_id']}', active version is '{meta['version_id']}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted to mutate a workflow from a different major project version.",
                why_holocube_stopped="Each major version maintains an isolated workflow lifecycle.",
                risk_if_ignored="Cross-version state corruption.",
                action_required="Switch to the matching version or create a workflow for the active version.",
            ),
        )
    return wf


def _transition(wf: dict[str, Any], to_state: str, *, actor: str, reason: str) -> None:
    cur = wf["state"]
    if to_state not in VALID_TRANSITIONS.get(cur, set()):
        raise HolocubeError(
            error_code="INVALID_STATE_TRANSITION",
            message=f"Transition '{cur}' -> '{to_state}' is not permitted by the M8 workflow state machine.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted illegal workflow transition from {cur} to {to_state}.",
                why_holocube_stopped="The state machine prevents out-of-order or terminal-state mutations.",
                risk_if_ignored="Corrupted SDLC state.",
                action_required="Inspect current state via `holocube workflow overview`.",
            ),
        )
    now = utc_now_iso()
    wf["state"] = to_state
    wf["updated_utc"] = now
    wf["transition_history"].append(
        {
            "from_state": cur,
            "to_state": to_state,
            "actor": actor,
            "reason": reason,
            "timestamp_utc": now,
        }
    )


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


def workflow_create(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    idea_summary: str,
    methodology: str = "Iterative",
) -> dict[str, Any]:
    """Stage 1: Create a coordinated SDLC workflow from a plain-English CEO idea."""
    if methodology not in VALID_METHODOLOGIES:
        raise HolocubeError(
            error_code="INVALID_METHODOLOGY",
            message=f"Unknown methodology '{methodology}'. Valid: {VALID_METHODOLOGIES}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid methodology '{methodology}' selected.",
                why_holocube_stopped="Only Agile, Incremental, Iterative, Waterfall, and Hybrid are supported.",
                risk_if_ignored="Ambiguous stage-gate sequencing.",
                action_required="Choose a supported methodology.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    now = utc_now_iso()
    wf_id = f"hc_wf_{uuid.uuid4().hex[:10]}"
    wf: dict[str, Any] = {
        "schema_version": "1.0",
        "workflow_id": wf_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "idea_summary": idea_summary,
        "methodology": methodology,
        "state": "CREATED",
        "current_stage": "initiation",
        "active_department": None,
        "pending_department": "Planning",
        "completed_stages": [],
        "pending_stages": list(SDLC_STAGES),
        "accepted_handover_ids": [],
        "approvals": [],
        "blockers": [],
        "escalations": [],
        "defects": [],
        "decisions": [],
        "transition_history": [
            {
                "from_state": None,
                "to_state": "CREATED",
                "actor": "ceo",
                "reason": f"CEO initiated project idea ({methodology}).",
                "timestamp_utc": now,
            }
        ],
        "iteration_count": 1,
        "maintenance_dormant": True,
        "created_utc": now,
        "updated_utc": now,
    }
    _transition(wf, "READY", actor="system", reason="Project identity established; ready to route to external Planning.")
    _save_workflow(pdir, wf)

    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="ceo", event_type="WORKFLOW_CREATED",
        summary=f"Created {methodology} SDLC workflow '{wf_id}' for '{meta['project_name']}'.",
        payload={"workflow_id": wf_id, "methodology": methodology, "idea_summary": idea_summary},
    )
    return {
        "workflow": wf,
        "ceo_plain_english_next_step": (
            f"Your project '{meta['project_name']}' is ready ({methodology}). "
            "Next: route to Planning to generate your self-contained Planning Starter Mega Prompt for external AI discovery."
        ),
    }


def workflow_route(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    workflow_id: str,
    dept: str,
    trigger_reason: str = "sdlc_routing",
    ceo_reopen_maintenance: bool = False,
    ceo_explicit_invoke: bool = False,
    defcon_level: str | None = None,
    committee_members: list[str] | None = None,
    claim_24_7_monitoring: bool = False,
    telemetry_deployed: bool = False,
) -> dict[str, Any]:
    """Route workflow to a department while enforcing methodology gates and M7 department activation rules."""
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)

    # Methodology stage-gate enforcement
    stage = DEPT_TO_STAGE.get(dept)
    if stage == "design":
        if "planning" not in wf["completed_stages"] or "resourcing" not in wf["completed_stages"]:
            raise HolocubeError(
                error_code="STAGE_GATE_UNMET",
                message="Design requires completed Planning and Resourcing stages first.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Attempted to enter Design before Planning and Resourcing completed.",
                    why_holocube_stopped="Architecture cannot start without approved requirements and feasibility.",
                    risk_if_ignored="Building the wrong or infeasible product.",
                    action_required="Complete Planning and Resourcing handovers first.",
                ),
            )
    if stage == "development" and "design" not in wf["completed_stages"]:
        raise HolocubeError(
            error_code="STAGE_GATE_UNMET",
            message="Development requires completed Design specification first.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted to start Development before Design completed.",
                why_holocube_stopped="Implementation requires approved design specifications.",
                risk_if_ignored="Unstructured code without architectural alignment.",
                action_required="Complete Design stage first.",
            ),
        )
    if stage in ("planning", "design") and "development" in wf["completed_stages"]:
        if wf["methodology"] == "Waterfall":
            raise HolocubeError(
                error_code="WATERFALL_BACKWARD_ROUTING_BLOCKED",
                message=f"Waterfall methodology forbids returning to '{stage}' after Development without CEO methodology change.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Attempted backward routing to '{stage}' under strict Waterfall.",
                    why_holocube_stopped="Waterfall enforces linear forward stage gates.",
                    risk_if_ignored="Uncontrolled scope churn.",
                    action_required="Obtain CEO approval to switch to Iterative/Agile/Hybrid.",
                ),
            )
        wf["iteration_count"] += 1

    # Enforce real M7 department activation gates (Maintenance dormancy, Todd CEO invoke, SecOps committee/telemetry!)
    act_res = dept_activate(
        project_dir=pdir,
        holocube_home=holocube_home,
        dept=dept,
        task_id=f"{workflow_id}_{dept.lower()}_i{wf['iteration_count']}",
        trigger_reason=trigger_reason,
        ceo_reopen_maintenance=ceo_reopen_maintenance,
        ceo_explicit_invoke=ceo_explicit_invoke,
        defcon_level=defcon_level,
        committee_members=committee_members,
        claim_24_7_monitoring=claim_24_7_monitoring,
        telemetry_deployed=telemetry_deployed,
    )

    if dept == "Maintenance" and ceo_reopen_maintenance:
        wf["maintenance_dormant"] = False

    if dept == "QA":
        target_state = "QA_IN_PROGRESS"
    elif dept in EXTERNAL_FIRST_DEPTS:
        target_state = "AWAITING_EXTERNAL_HANDOVER"
    else:
        target_state = "ACTIVE"

    _transition(wf, target_state, actor="orchestrator", reason=f"Routed workflow to {dept} ({trigger_reason}).")
    if stage:
        wf["current_stage"] = stage
    wf["active_department"] = dept
    wf["pending_department"] = dept if dept in EXTERNAL_FIRST_DEPTS else None
    _save_workflow(pdir, wf)

    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="system", event_type="WORKFLOW_STATE_CHANGED",
        summary=f"Workflow '{workflow_id}' routed to {dept} -> {target_state}.",
        payload={"workflow_id": workflow_id, "dept": dept, "state": target_state, "stage": wf["current_stage"]},
    )
    if dept == "QA":
        guard_snapshot_tree(project_dir=pdir)
    return {
        "workflow": wf,
        "activity_id": act_res["activity"]["activity_id"],
        "external_courier_pending": dept in EXTERNAL_FIRST_DEPTS,
    }


def workflow_submit_handover(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    workflow_id: str,
    activity_id: str,
    handover_id: str,
    deliverables_json: str,
    next_dept: str | None = None,
) -> dict[str, Any]:
    """Validate department deliverables & handover ID (blocking duplicates), then advance workflow."""
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)

    if handover_id in wf["accepted_handover_ids"]:
        raise HolocubeError(
            error_code="DUPLICATE_HANDOVER_SUBMISSION",
            message=f"Handover '{handover_id}' was already accepted in workflow '{workflow_id}'.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' was submitted more than once.",
                why_holocube_stopped="Duplicate submissions are rejected so completed work is never duplicated.",
                risk_if_ignored="Corrupted revision lineage.",
                action_required="Submit a new handover revision ID if updating work.",
            ),
        )

    # Delegate validation to M7 dept_submit_output (enforces all 11 department-specific adversarial guards!)
    act = dept_submit_output(
        project_dir=pdir,
        holocube_home=holocube_home,
        activity_id=activity_id,
        deliverables_json=deliverables_json,
        next_dept=next_dept,
    )

    stage = wf["current_stage"]
    wf["accepted_handover_ids"].append(handover_id)
    if stage in SDLC_STAGES and stage not in wf["completed_stages"]:
        wf["completed_stages"].append(stage)
        if stage in wf["pending_stages"]:
            wf["pending_stages"].remove(stage)

    if stage == "deployment_prep":
        _transition(wf, "AWAITING_CEO_DECISION", actor=act["department"], reason=f"Deployment prep handover '{handover_id}' validated; awaiting CEO completion sign-off.")
        wf["pending_department"] = "CEO"
    else:
        _transition(wf, "ACTIVE", actor=act["department"], reason=f"Accepted handover '{handover_id}' from {act['department']}.")
        wf["pending_department"] = next_dept
    _save_workflow(pdir, wf)
    return {"workflow": wf, "activity": act}


def workflow_qa_result(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    workflow_id: str,
    verdict: str,
    summary: str,
    defect_title: str | None = None,
) -> dict[str, Any]:
    """Record independent QA verdict; FAIL returns to Development, PASS prepares CEO Review Package."""
    if verdict not in ("PASS", "FAIL", "BLOCKED"):
        raise HolocubeError(
            error_code="INVALID_QA_VERDICT",
            message=f"Invalid QA verdict '{verdict}'. Must be PASS, FAIL, or BLOCKED.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown QA verdict '{verdict}'.",
                why_holocube_stopped="QA verdicts must be PASS, FAIL, or BLOCKED.",
                risk_if_ignored="Ambiguous quality gate.",
                action_required="Pass PASS, FAIL, or BLOCKED.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)

    # Verify read-only QA tree integrity before accepting PASS
    tree_receipt = guard_verify_tree_unchanged(project_dir=pdir, holocube_home=holocube_home)

    if verdict == "FAIL":
        wf["defects"].append(
            {
                "defect_id": f"def_{uuid.uuid4().hex[:8]}",
                "title": defect_title or summary,
                "status": "OPEN",
                "reported_utc": utc_now_iso(),
            }
        )
        _transition(wf, "ACTIVE", actor="QA", reason=f"QA FAILED: {summary}. Returned to Development.")
        wf["current_stage"] = "development"
        wf["active_department"] = "Development"
        wf["pending_department"] = "Development"
        _save_workflow(pdir, wf)
        return {"workflow": wf, "qa_verdict": "FAIL", "returned_to": "Development", "tree_receipt": tree_receipt}

    if verdict == "BLOCKED":
        wf["blockers"].append(f"QA_BLOCKED: {summary}")
        _transition(wf, "BLOCKED", actor="QA", reason=f"QA BLOCKED: {summary}.")
        _save_workflow(pdir, wf)
        return {"workflow": wf, "qa_verdict": "BLOCKED", "tree_receipt": tree_receipt}

    # PASS -> move to CEO Review Package (Stage 7)
    if "qa" not in wf["completed_stages"]:
        wf["completed_stages"].append("qa")
        if "qa" in wf["pending_stages"]:
            wf["pending_stages"].remove("qa")
    _transition(wf, "AWAITING_CEO_DECISION", actor="QA", reason=f"Independent QA PASSED: {summary}.")
    wf["current_stage"] = "ceo_review"
    wf["active_department"] = None
    wf["pending_department"] = "CEO"
    _save_workflow(pdir, wf)

    ceo_package = {
        "project_id": wf["project_id"],
        "version_id": wf["version_id"],
        "completed_stages": wf["completed_stages"],
        "remaining_stages": wf["pending_stages"],
        "qa_status": "INDEPENDENTLY_VERIFIED_PASS",
        "known_open_defects": [d for d in wf["defects"] if d.get("status") == "OPEN"],
        "blockers": wf["blockers"],
        "recommended_next_action": "Review QA results and approve transition to Deployment Preparation (or request changes).",
        "ceo_uat_note": "CEO UAT remains PENDING_CEO_REVIEW until actual CEO review.",
    }
    return {"workflow": wf, "qa_verdict": "PASS", "ceo_review_package": ceo_package, "tree_receipt": tree_receipt}


def workflow_ceo_decision(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    workflow_id: str,
    decision: str,
    reason: str,
    privileged_auth: bool = False,
    ceo_auth_token: str | None = None,
    ceo_key_file: str | None = None,
    fixture_simulated: bool = False,
) -> dict[str, Any]:
    """Record explicit CEO decision (approve|reject|request_changes|defer)."""
    if decision not in ("approve", "reject", "request_changes", "defer"):
        raise HolocubeError(
            error_code="INVALID_CEO_DECISION",
            message=f"Invalid decision '{decision}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown CEO decision '{decision}'.",
                why_holocube_stopped="Supported decisions: approve, reject, request_changes, defer.",
                risk_if_ignored="Ambiguous governance.",
                action_required="Pass a valid CEO decision.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)

    auth_receipt = None
    if privileged_auth:
        auth_receipt = verify_ceo_authorization(
            operation=f"workflow_ceo_{decision}",
            target=f"{meta['project_id']}:{workflow_id}",
            replay_log=pdir / ".holocube" / "guard" / "used-ceo-nonces.jsonl",
            token_path_or_json=ceo_auth_token,
            key_file=ceo_key_file,
            forbidden_key_roots=[pdir],
        )

    rec = {
        "decision": decision,
        "reason": reason,
        "stage": wf["current_stage"],
        "fixture_simulated": fixture_simulated,
        "auth_receipt": auth_receipt,
        "timestamp_utc": utc_now_iso(),
    }
    wf["decisions"].append(rec)

    if decision == "defer":
        _transition(wf, "PAUSED", actor="ceo", reason=f"CEO deferred decision: {reason}")
    elif decision == "reject":
        _transition(wf, "CANCELLED", actor="ceo", reason=f"CEO rejected workflow: {reason}")
    elif decision == "request_changes":
        _transition(wf, "ACTIVE", actor="ceo", reason=f"CEO requested changes: {reason}")
        wf["current_stage"] = "development"
        wf["active_department"] = "Development"
        wf["pending_department"] = "Development"
    elif decision == "approve":
        wf["approvals"].append(rec)
        if wf["current_stage"] == "ceo_review":
            if "ceo_review" not in wf["completed_stages"]:
                wf["completed_stages"].append("ceo_review")
                if "ceo_review" in wf["pending_stages"]:
                    wf["pending_stages"].remove("ceo_review")
            _transition(wf, "ACTIVE", actor="ceo", reason=f"CEO approved release candidate for Deployment Prep: {reason}")
            wf["current_stage"] = "deployment_prep"
            wf["pending_department"] = "Deployment"
        elif wf["current_stage"] == "deployment_prep":
            _transition(wf, "COMPLETED", actor="ceo", reason=f"CEO approved project completion (Maintenance remains dormant): {reason}")
            wf["current_stage"] = "completed"
            wf["active_department"] = None
            wf["pending_department"] = None
            wf["maintenance_dormant"] = True
            _append_ledger_if_present(
                holocube_home, pdir, meta,
                actor="ceo", event_type="WORKFLOW_COMPLETED",
                summary=f"Workflow '{workflow_id}' completed (Maintenance dormant).",
                payload={"workflow_id": workflow_id, "fixture_simulated": fixture_simulated},
            )
        else:
            _transition(wf, "ACTIVE", actor="ceo", reason=f"CEO approved: {reason}")

    _save_workflow(pdir, wf)
    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="ceo", event_type="WORKFLOW_CEO_DECISION_RECORDED",
        summary=f"CEO decision '{decision}' on '{workflow_id}' ({reason}).",
        payload={"workflow_id": workflow_id, "decision": decision, "fixture_simulated": fixture_simulated},
    )
    return {"workflow": wf, "decision_record": rec}


def workflow_escalate(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    workflow_id: str,
    target: str,
    reason: str,
) -> dict[str, Any]:
    if target not in ("Mediator", "SecOps", "Todd", "CEO"):
        raise HolocubeError(
            error_code="INVALID_ESCALATION_TARGET",
            message=f"Invalid escalation target '{target}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown escalation target '{target}'.",
                why_holocube_stopped="Escalations must target Mediator, SecOps, Todd, or CEO.",
                risk_if_ignored="Misrouted dispute or incident.",
                action_required="Pass Mediator, SecOps, Todd, or CEO.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    esc = {"target": target, "reason": reason, "timestamp_utc": utc_now_iso()}
    wf["escalations"].append(esc)
    wf["blockers"].append(f"ESCALATED_TO_{target.upper()}: {reason}")
    next_state = "AWAITING_EXTERNAL_HANDOVER" if target == "Mediator" else "AWAITING_CEO_DECISION" if target == "CEO" else "BLOCKED"
    _transition(wf, next_state, actor="orchestrator", reason=f"Escalated to {target}: {reason}")
    if target == "Mediator":
        wf["current_stage"] = "mediation"
    wf["pending_department"] = target
    _save_workflow(pdir, wf)

    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="system", event_type="WORKFLOW_ESCALATED",
        summary=f"Workflow '{workflow_id}' escalated to {target}: {reason}",
        payload={"workflow_id": workflow_id, "target": target, "reason": reason},
    )
    return {"workflow": wf, "escalation": esc}


def workflow_pause(*, project_dir: str | Path, workflow_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    _transition(wf, "PAUSED", actor="orchestrator", reason=reason)
    _save_workflow(pdir, wf)
    return {"workflow": wf}


def workflow_resume(*, project_dir: str | Path, workflow_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    target = "AWAITING_EXTERNAL_HANDOVER" if wf.get("pending_department") in EXTERNAL_FIRST_DEPTS else "ACTIVE"
    _transition(wf, target, actor="orchestrator", reason=reason)
    _save_workflow(pdir, wf)
    return {"workflow": wf}


def workflow_interrupt(*, project_dir: str | Path, workflow_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    _transition(wf, "RECOVERY_REQUIRED", actor="system", reason=reason)
    _save_workflow(pdir, wf)
    return {"workflow": wf}


def workflow_recover(*, project_dir: str | Path, holocube_home: Path, workflow_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    if wf["state"] != "RECOVERY_REQUIRED":
        raise HolocubeError(
            error_code="INVALID_STATE_TRANSITION",
            message=f"Workflow '{workflow_id}' is in state '{wf['state']}', not RECOVERY_REQUIRED.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="Recovery called on a workflow that does not require recovery.",
                why_holocube_stopped="Only RECOVERY_REQUIRED workflows can run recovery transition.",
                risk_if_ignored="State confusion.",
                action_required="Inspect workflow state via `holocube workflow overview`.",
            ),
        )
    target = "AWAITING_EXTERNAL_HANDOVER" if wf.get("pending_department") in EXTERNAL_FIRST_DEPTS else "ACTIVE"
    _transition(wf, target, actor="recovery_engine", reason=f"Reconciled & resumed without losing accepted work: {reason}")
    _save_workflow(pdir, wf)
    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="system", event_type="WORKFLOW_RECOVERED",
        summary=f"Recovered workflow '{workflow_id}' preserving {len(wf['accepted_handover_ids'])} accepted handovers.",
        payload={"workflow_id": workflow_id, "preserved_completed_stages": wf["completed_stages"]},
    )
    return {"workflow": wf, "preserved_completed_stages": wf["completed_stages"]}


def workflow_cancel(*, project_dir: str | Path, holocube_home: Path, workflow_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    _transition(wf, "CANCELLED", actor="ceo", reason=reason)
    _save_workflow(pdir, wf)
    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor="ceo", event_type="WORKFLOW_CANCELLED",
        summary=f"Cancelled workflow '{workflow_id}': {reason}",
        payload={"workflow_id": workflow_id, "preserved_completed_stages": wf["completed_stages"]},
    )
    return {"workflow": wf, "preserved_completed_stages": wf["completed_stages"]}


def workflow_overview(*, project_dir: str | Path, workflow_id: str) -> dict[str, Any]:
    """CEO-facing plain-English workflow observability (zero secrets exposed)."""
    pdir, meta = load_project_identity(project_dir)
    wf = _load_workflow_checked(pdir, meta, workflow_id)
    next_action_map = {
        "READY": "Route the project to Planning to generate the external Planning Mega Prompt.",
        "AWAITING_EXTERNAL_HANDOVER": f"Act as manual courier for {wf['pending_department']}: return the completed handover to resume.",
        "AWAITING_CEO_DECISION": "Review the CEO package and submit an explicit decision (approve, request_changes, defer, or reject).",
        "QA_IN_PROGRESS": "Await independent read-only QA verification results.",
        "BLOCKED": f"Resolve blockers or escalations ({len(wf['blockers'])} open).",
        "PAUSED": "Resume workflow when ready via `holocube workflow resume`.",
        "RECOVERY_REQUIRED": "Run `holocube workflow recover` to reconcile state safely without losing completed stages.",
        "COMPLETED": "Project workflow is complete. Maintenance remains dormant unless you explicitly reopen it.",
        "CANCELLED": "Workflow cancelled; all prior history and handovers remain preserved.",
    }
    return {
        "workflow_id": wf["workflow_id"],
        "project_name": meta["project_name"],
        "project_id": wf["project_id"],
        "version_id": wf["version_id"],
        "methodology": wf["methodology"],
        "state": wf["state"],
        "current_stage": wf["current_stage"],
        "responsible_department": wf["active_department"] or wf["pending_department"],
        "completed_stages": wf["completed_stages"],
        "pending_stages": wf["pending_stages"],
        "iteration_count": wf["iteration_count"],
        "blockers": wf["blockers"],
        "open_defects": [d for d in wf["defects"] if d.get("status") == "OPEN"],
        "accepted_handover_count": len(wf["accepted_handover_ids"]),
        "maintenance_dormant": wf["maintenance_dormant"],
        "plain_english_next_action": next_action_map.get(wf["state"], f"Continue work in stage '{wf['current_stage']}'."),
        "ceo_uat_status": "PENDING_CEO_REVIEW",
    }
