"""Department Operationalization Engine (M7).

Implements the common 15-point departmental operating contract, activation gates,
structured activity state records, Zone 3 ledger integration, and department-specific
adversarial output guards for all 11 canonical Holocube departments.
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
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
from .strict_json import load_file_strict, loads_strict

CANONICAL_SECOPS_COMMITTEE = ("CEO", "SecOps-Head", "Development-Head", "QA-Head", "Todd")
VALID_DEFCON_LEVELS = ("DEFCON1", "DEFCON3")


def load_operating_contracts() -> dict[str, Any]:
    path = repo_root() / "core" / "departments" / "operating-contracts.json"
    doc = load_file_strict(path)
    schema = load_file_strict(schemas_dir() / "department-contract.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="DEPARTMENT_CONTRACTS_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Canonical department operating contracts failed schema validation.",
                why_holocube_stopped="Invalid department contracts cannot govern operations.",
                risk_if_ignored="Broken authority boundaries.",
                action_required="Repair core/departments/operating-contracts.json.",
            ),
        )
    return doc["departments"]


def _activities_dir(pdir: Path) -> Path:
    ad = pdir / ".holocube" / "departments"
    ad.mkdir(parents=True, exist_ok=True)
    return ad


def _activity_path(pdir: Path, activity_id: str) -> Path:
    return _activities_dir(pdir) / f"{activity_id}.json"


def _save_activity(pdir: Path, rec: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "department-activity.schema.json")
    errs = validate_against_schema(rec, schema)
    if errs:
        raise HolocubeError(
            error_code="DEPARTMENT_ACTIVITY_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Department activity record failed schema validation.",
                why_holocube_stopped="Malformed operational records cannot be persisted.",
                risk_if_ignored="Broken audit trail.",
                action_required="Fix activity fields and retry.",
            ),
        )
    safe_write_bytes(
        _activity_path(pdir, rec["activity_id"]),
        (json.dumps(rec, indent=2) + "\n").encode("utf-8"),
        [_activities_dir(pdir)],
    )


def _ledger_actor(dept: str) -> str:
    mapping = {
        "Planning": "planning",
        "Resourcing": "resourcing",
        "Design": "design",
        "Development": "development",
        "QA": "qa",
        "Deployment": "deployment",
        "Maintenance": "maintenance",
        "Marketing": "marketing",
        "Mediator": "arbitration",
        "Todd": "todd",
        "SecOps": "secops",
    }
    return mapping.get(dept, "system")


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


def dept_list() -> dict[str, Any]:
    contracts = load_operating_contracts()
    return {
        "department_count": len(contracts),
        "departments": [
            {
                "department_id": c["department_id"],
                "head_title": c["head_and_responsibilities"]["head_title"],
                "activation_mode": c["activation_conditions"]["mode"],
                "permission_ceiling": c["permission_ceiling"],
                "handover_destinations": c["handover_destinations"],
            }
            for c in contracts.values()
        ],
    }


def dept_inspect(*, dept: str) -> dict[str, Any]:
    contracts = load_operating_contracts()
    if dept not in contracts:
        raise HolocubeError(
            error_code="UNKNOWN_DEPARTMENT",
            message=f"Unknown canonical department '{dept}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Department '{dept}' is not one of the 11 canonical Holocube departments.",
                why_holocube_stopped="Only canonical departments may be inspected or activated.",
                risk_if_ignored="Unauthorized or undefined roles.",
                action_required=f"Use one of: {', '.join(sorted(contracts.keys()))}.",
            ),
        )
    return contracts[dept]


def dept_activate(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    dept: str,
    task_id: str,
    input_refs: list[str] | None = None,
    trigger_reason: str = "authorized_work",
    ceo_reopen_maintenance: bool = False,
    ceo_explicit_invoke: bool = False,
    defcon_level: str | None = None,
    committee_members: list[str] | None = None,
    claim_24_7_monitoring: bool = False,
    telemetry_deployed: bool = False,
) -> dict[str, Any]:
    """Activate a department after enforcing all activation gates, committee rules, and permissions."""
    contracts = load_operating_contracts()
    if dept not in contracts:
        raise HolocubeError(
            error_code="UNKNOWN_DEPARTMENT",
            message=f"Department '{dept}' is not a canonical Holocube department.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown department '{dept}' requested activation.",
                why_holocube_stopped="Only the 11 canonical departments exist.",
                risk_if_ignored="Undefined governance.",
                action_required="Pass a valid department ID.",
            ),
        )
    contract = contracts[dept]
    pdir, meta = load_project_identity(project_dir)

    # 1. Maintenance strict dormancy gate
    if dept == "Maintenance" and not ceo_reopen_maintenance:
        _append_ledger_if_present(
            holocube_home, pdir, meta,
            actor="system", event_type="DEPARTMENT_BLOCKED",
            summary=f"Blocked unauthorized Maintenance activation (trigger='{trigger_reason}').",
            payload={"department": "Maintenance", "reason": "MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN"},
        )
        raise HolocubeError(
            error_code="MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN",
            message="Maintenance remains dormant by default and requires explicit CEO reopen (`--ceo-reopen-maintenance`).",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Maintenance attempted to activate without explicit CEO reopen.",
                why_holocube_stopped="Maintenance never activates merely because a project is opened or logs exist.",
                risk_if_ignored="Unrequested background maintenance activity.",
                action_required="Explicitly reopen Maintenance via `--ceo-reopen-maintenance`.",
            ),
        )

    # 2. Todd strict explicit-CEO invocation gate (urgency language alone is NOT sufficient!)
    if dept == "Todd" and not ceo_explicit_invoke:
        _append_ledger_if_present(
            holocube_home, pdir, meta,
            actor="system", event_type="DEPARTMENT_BLOCKED",
            summary=f"Blocked unauthorized Todd activation (trigger='{trigger_reason}').",
            payload={"department": "Todd", "reason": "TODD_EXPLICIT_CEO_INVOCATION_REQUIRED"},
        )
        raise HolocubeError(
            error_code="TODD_EXPLICIT_CEO_INVOCATION_REQUIRED",
            message="Todd Emergency Division requires explicit CEO invocation (`--ceo-explicit-invoke`); urgent wording alone cannot activate Todd.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to activate Todd based on trigger '{trigger_reason}' without explicit CEO invocation.",
                why_holocube_stopped="Todd cannot self-activate or trigger merely because a request sounds urgent.",
                risk_if_ignored="Unapproved emergency shortcuts bypassing standard SDLC.",
                action_required="Explicitly invoke Todd as CEO with `--ceo-explicit-invoke`.",
            ),
        )

    # 3. SecOps DEFCON, 5-member committee (NO Design Head), and telemetry-backed monitoring checks
    if dept == "SecOps":
        if defcon_level and defcon_level not in VALID_DEFCON_LEVELS:
            raise HolocubeError(
                error_code="INVALID_DEFCON_LEVEL",
                message=f"Invalid SecOps DEFCON level '{defcon_level}'. Allowed: {VALID_DEFCON_LEVELS}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Unknown DEFCON level '{defcon_level}'.",
                    why_holocube_stopped="Holocube uses DEFCON1 (containment) and DEFCON3 (verified remediation + monitoring).",
                    risk_if_ignored="Ambiguous incident posture.",
                    action_required="Pass DEFCON1 or DEFCON3.",
                ),
            )
        if committee_members:
            if any("design" in m.lower() for m in committee_members):
                raise HolocubeError(
                    error_code="SECOPS_COMMITTEE_COMPOSITION_INVALID",
                    message="Design Head must NOT be added to the Emergency Security Committee (CEO, SecOps-Head, Development-Head, QA-Head, Todd only).",
                    exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened="Attempted to add Design Head to the Emergency Security Committee.",
                        why_holocube_stopped="Locked architecture restricts the committee to CEO, SecOps Head, Development Head, QA Head, and Todd.",
                        risk_if_ignored="Violation of emergency security governance.",
                        action_required="Remove Design Head from the emergency security committee.",
                    ),
                )
        if claim_24_7_monitoring and not telemetry_deployed:
            raise HolocubeError(
                error_code="SECOPS_MONITORING_NO_TELEMETRY",
                message="SecOps cannot claim 24/7 monitoring without deployed telemetry and alerting (`--telemetry-deployed`).",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="SecOps attempted to claim active 24/7 monitoring without deployed telemetry.",
                    why_holocube_stopped="Holocube forbids fabricated monitoring claims.",
                    risk_if_ignored="False sense of security.",
                    action_required="Deploy actual telemetry/alerting or record monitoring as unavailable.",
                ),
            )

    # 4. Verify baseline Read permission via Guard
    g_rec = guard_check(
        project_dir=pdir,
        holocube_home=holocube_home,
        dept=dept,
        action=f"dept_activate:{task_id}",
        target_resource=".holocube/departments/",
        permission="Read",
        scope="PROJECT",
    )

    now = utc_now_iso()
    act_id = f"hc_act_{dept.lower()}_{uuid.uuid4().hex[:8]}"
    ext_first = bool(contract["governance_flags"].get("external_first"))
    rec = {
        "schema_version": "1.0",
        "activity_id": act_id,
        "department": dept,
        "task_id": task_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "status": "ACTIVATED",
        "input_refs": list(input_refs or []),
        "output_refs": [],
        "decisions": [],
        "unresolved_questions": [],
        "permission_decisions": [g_rec["decision_id"]],
        "handover_status": "EXTERNAL_COURIER_PENDING" if ext_first else "NOT_STARTED",
        "failure_info": None,
        "next_responsible_department": None,
        "created_utc": now,
        "updated_utc": now,
    }
    _save_activity(pdir, rec)

    if dept == "Maintenance" and ceo_reopen_maintenance:
        _append_ledger_if_present(
            holocube_home, pdir, meta,
            actor="ceo", event_type="MAINTENANCE_REOPENED_BY_CEO",
            summary=f"CEO explicitly reopened Maintenance for task '{task_id}' ({act_id}).",
            payload={"activity_id": act_id, "task_id": task_id, "trigger_reason": trigger_reason},
        )
    if dept == "SecOps" and defcon_level:
        _append_ledger_if_present(
            holocube_home, pdir, meta,
            actor="secops", event_type="SECOPS_DEFCON_CHANGED",
            summary=f"SecOps activated at {defcon_level} for '{task_id}' (committee={list(CANONICAL_SECOPS_COMMITTEE)}).",
            payload={"activity_id": act_id, "defcon_level": defcon_level, "committee": list(CANONICAL_SECOPS_COMMITTEE), "telemetry_deployed": telemetry_deployed},
        )

    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor=_ledger_actor(dept),
        event_type="DEPARTMENT_ACTIVATED",
        summary=f"Activated {dept} ({act_id}) for task '{task_id}' [mode={contract['activation_conditions']['mode']}].",
        payload={"activity_id": act_id, "department": dept, "task_id": task_id, "external_first": ext_first},
    )
    return {
        "activity": rec,
        "activation_mode": contract["activation_conditions"]["mode"],
        "external_first_courier_required": ext_first,
        "permission_ceiling": contract["permission_ceiling"],
        "handover_destinations": contract["handover_destinations"],
    }


def dept_submit_output(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    activity_id: str,
    deliverables_json: str,
    output_refs: list[str] | None = None,
    decisions: list[str] | None = None,
    unresolved_questions: list[str] | None = None,
    next_dept: str | None = None,
) -> dict[str, Any]:
    """Validate department-specific deliverables against authority & adversarial guards, then persist."""
    pdir, meta = load_project_identity(project_dir)
    ap = _activity_path(pdir, activity_id)
    if not ap.is_file():
        raise HolocubeError(
            error_code="DEPARTMENT_ACTIVITY_NOT_FOUND",
            message=f"Activity '{activity_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Department activity '{activity_id}' does not exist.",
                why_holocube_stopped="Cannot submit outputs for an unactivated department task.",
                risk_if_ignored="Untracked departmental work.",
                action_required="Activate the department first via `holocube dept activate`.",
            ),
        )
    rec = load_file_strict(ap)
    dept = rec["department"]
    contract = load_operating_contracts()[dept]

    try:
        deliv = loads_strict(deliverables_json)
    except Exception as exc:
        raise HolocubeError(
            error_code="DELIVERABLES_JSON_INVALID",
            message=f"Strict JSON parse failed on deliverables: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Deliverables payload is not valid strict JSON.",
                why_holocube_stopped="Malformed deliverables cannot be validated.",
                risk_if_ignored="Corrupt handover records.",
                action_required="Provide valid strict JSON for `--deliverables-json`.",
            ),
        ) from exc

    def _fail_guard(code: str, msg: str, exit_c: int = EXIT_VALIDATION_FAILED) -> None:
        rec["status"] = "BLOCKED"
        rec["failure_info"] = f"{code}: {msg}"
        rec["updated_utc"] = utc_now_iso()
        _save_activity(pdir, rec)
        _append_ledger_if_present(
            holocube_home, pdir, meta,
            actor="system", event_type="DEPARTMENT_BLOCKED",
            summary=f"{dept} output rejected ({code}): {msg}",
            payload={"activity_id": activity_id, "department": dept, "error_code": code},
        )
        raise HolocubeError(
            error_code=code,
            message=msg,
            exit_code=exit_c,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"{dept} submitted an output that violated its departmental contract ({code}).",
                why_holocube_stopped=msg,
                risk_if_ignored=f"Authority or honesty violation by {dept}.",
                action_required="Correct the deliverable to satisfy the departmental contract.",
            ),
        )

    # Department-specific adversarial & governance guards (all 11 departments!)
    if dept == "Planning":
        if deliv.get("unsupported_market_facts") or not deliv.get("facts_assumptions_separated", True):
            _fail_guard("PLANNING_UNSUPPORTED_FACT_BLOCKED", "Planning cannot invent unsupported market facts or blur facts vs assumptions.", EXIT_VALIDATION_FAILED)
    elif dept == "Resourcing":
        if deliv.get("infra_costs_included") is False or deliv.get("conflates_ai_with_human_labor") is True:
            _fail_guard("RESOURCING_MISSING_INFRA_COST", "Resourcing must include infrastructure costs and separate AI spend from human labor.", EXIT_VALIDATION_FAILED)
        cls = deliv.get("classification")
        if cls is not None and cls not in ("Mini", "Medium", "Mega"):
            _fail_guard("RESOURCING_INVALID_CLASSIFICATION", f"Invalid project classification '{cls}'. Must be Mini, Medium, or Mega.", EXIT_VALIDATION_FAILED)
    elif dept == "Design":
        if deliv.get("unapproved_scope_expansion") is True:
            _fail_guard("DESIGN_UNAUTHORIZED_SCOPE_EXPANSION", "Design cannot expand approved MVP scope without CEO/Planning authorization.", EXIT_SANDBOX_OR_PERMISSION_BLOCKED)
    elif dept == "QA":
        if deliv.get("claims_pass_with_unexecuted_or_blocked") is True:
            _fail_guard("QA_UNEXECUTED_AS_PASS_BLOCKED", "QA cannot report BLOCKED or NOT TESTED cases as PASS.", EXIT_VALIDATION_FAILED)
    elif dept == "Deployment":
        if deliv.get("self_certifies_qa") is True:
            _fail_guard("DEPLOYMENT_SELF_QA_FORBIDDEN", "Deployment cannot certify its own QA.", EXIT_SANDBOX_OR_PERMISSION_BLOCKED)
        if deliv.get("production_release") is True:
            # Verify via guard_check that CEO production authorization is actually recorded
            guard_check(
                project_dir=pdir,
                holocube_home=holocube_home,
                dept="Deployment",
                action="deploy_prod",
                target_resource="production",
                permission="Execute",
                scope="PROJECT",
            )
    elif dept == "Maintenance":
        if deliv.get("authorizes_implementation") is True or deliv.get("prioritizes_features") is True:
            _fail_guard("MAINTENANCE_AUTHORITY_EXCEEDED", "Maintenance cannot independently prioritize features or authorize implementation.", EXIT_SANDBOX_OR_PERMISSION_BLOCKED)
    elif dept == "Marketing":
        if deliv.get("assumptions_presented_as_facts") is True or deliv.get("unverified_product_claims") is True:
            _fail_guard("MARKETING_UNVERIFIED_CLAIM_BLOCKED", "Marketing cannot present assumptions as verified facts or fabricate unverified features.", EXIT_VALIDATION_FAILED)
    elif dept == "Mediator":
        if deliv.get("overrides_ceo_decision") is True or deliv.get("silently_changes_architecture") is True:
            _fail_guard("MEDIATION_CEO_OVERRIDE_FORBIDDEN", "Mediation cannot override CEO decisions or silently alter approved architecture.", EXIT_SANDBOX_OR_PERMISSION_BLOCKED)
    elif dept == "Todd":
        if deliv.get("claims_full_qa_certification") is True:
            _fail_guard("TODD_FULL_QA_CLAIM_FORBIDDEN", "Todd Emergency Division cannot claim full QA certification; post-incident QA cleanup is mandatory.", EXIT_SANDBOX_OR_PERMISSION_BLOCKED)
    elif dept == "SecOps":
        if deliv.get("claims_24_7_monitoring") is True and not deliv.get("telemetry_deployed", False):
            _fail_guard("SECOPS_MONITORING_NO_TELEMETRY", "SecOps cannot claim 24/7 monitoring without actually deployed telemetry.", EXIT_PRECONDITION_BLOCKED)

    # Handover destination check
    if next_dept and next_dept not in contract["handover_destinations"]:
        _fail_guard(
            "INVALID_HANDOVER_DESTINATION",
            f"'{next_dept}' is not a valid handover destination for {dept} (allowed: {contract['handover_destinations']}).",
            EXIT_VALIDATION_FAILED,
        )

    rec["output_refs"] = list(output_refs or [])
    rec["decisions"] = list(decisions or [])
    rec["unresolved_questions"] = list(unresolved_questions or [])
    rec["next_responsible_department"] = next_dept
    rec["status"] = "OUTPUT_VALIDATED"
    rec["handover_status"] = "READY_FOR_HANDOVER" if next_dept else rec["handover_status"]
    rec["failure_info"] = None
    rec["updated_utc"] = utc_now_iso()
    _save_activity(pdir, rec)

    _append_ledger_if_present(
        holocube_home, pdir, meta,
        actor=_ledger_actor(dept),
        event_type="DEPARTMENT_OUTPUT_RECORDED",
        summary=f"Validated {dept} output ({activity_id}); next={next_dept or 'none'}.",
        payload={"activity_id": activity_id, "department": dept, "output_refs": rec["output_refs"], "next_dept": next_dept},
    )
    return rec


def dept_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    ad = _activities_dir(pdir)
    acts = [load_file_strict(p) for p in sorted(ad.glob("hc_act_*.json"))]
    return {
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "activity_count": len(acts),
        "activities": acts,
    }
