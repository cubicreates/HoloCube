"""SecOps Department Operational Engine (M9).

Implements the complete 10-state defensive security incident lifecycle:
  DETECTED -> TRIAGED -> INVESTIGATING -> CONTAINMENT_REQUIRED -> CONTAINED
  -> RECOVERY_REQUIRED -> RECOVERED -> VERIFICATION_REQUIRED -> VERIFIED -> CLOSED

Enforces:
- Exact 5-member Emergency Security Committee (CEO, SecOps-Head, Development-Head, QA-Head, Todd — never Design-Head!).
- DEFCON1 (temporary containment) vs DEFCON3 (permanent verified remediation + closed with elevated monitoring).
- Separation of temporary containment (Todd requires explicit CEO invocation!) vs permanent remediation (Development).
- Independent QA + SecOps verification (SecOps cannot self-certify its own implementation).
- Honest monitoring classification (never claim 24/7 telemetry without deployed telemetry).
- Closing an incident NEVER auto-activates Maintenance.
"""

from __future__ import annotations

import json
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
from .ledger import append_event
from .op_journal import schemas_dir
from .output import utc_now_iso
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict

CANONICAL_COMMITTEE = ["CEO", "SecOps-Head", "Development-Head", "QA-Head", "Todd"]
VALID_INCIDENT_TRANSITIONS: dict[str, set[str]] = {
    "DETECTED": {"TRIAGED"},
    "TRIAGED": {"INVESTIGATING"},
    "INVESTIGATING": {"CONTAINMENT_REQUIRED"},
    "CONTAINMENT_REQUIRED": {"CONTAINED"},
    "CONTAINED": {"RECOVERY_REQUIRED"},
    "RECOVERY_REQUIRED": {"RECOVERED"},
    "RECOVERED": {"VERIFICATION_REQUIRED"},
    "VERIFICATION_REQUIRED": {"VERIFIED"},
    "VERIFIED": {"CLOSED"},
    "CLOSED": set(),
}


def _sec_dir(pdir: Path) -> Path:
    sd = pdir / ".holocube" / "security"
    (sd / "incidents").mkdir(parents=True, exist_ok=True)
    return sd


def _inc_path(pdir: Path, incident_id: str) -> Path:
    return _sec_dir(pdir) / "incidents" / f"{incident_id}.json"


def _save_incident(pdir: Path, inc: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "secops-incident.schema.json")
    errs = validate_against_schema(inc, schema)
    if errs:
        raise HolocubeError(
            error_code="SECOPS_INCIDENT_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="SecOps incident record failed schema validation.",
                why_holocube_stopped="Invalid security records cannot be persisted.",
                risk_if_ignored="Broken forensic audit trail.",
                action_required="Check incident fields.",
            ),
        )
    safe_write_bytes(_inc_path(pdir, inc["incident_id"]), (json.dumps(inc, indent=2) + "\n").encode("utf-8"), [_sec_dir(pdir) / "incidents"])


def _append_ledger(holocube_home: Path, pdir: Path, meta: dict[str, Any], *, event_type: str, summary: str, payload: dict[str, Any]) -> None:
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department="secops",
            event_type=event_type,
            summary=summary,
            payload=payload,
            project_dir=pdir,
        )


def secops_create(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    severity: str,
    summary: str,
    evidence_refs: list[str] | None = None,
    committee_members: list[str] | None = None,
    monitoring_mode: str = "manual_scheduled_check",
    telemetry_deployed: bool = False,
    shared_dependency_expansion: bool = False,
) -> dict[str, Any]:
    if severity not in ("low", "medium", "high", "critical"):
        raise HolocubeError(
            error_code="INVALID_SEVERITY",
            message=f"Invalid severity '{severity}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown severity '{severity}'.",
                why_holocube_stopped="Severity must be low, medium, high, or critical.",
                risk_if_ignored="Ambiguous triage.",
                action_required="Pass low, medium, high, or critical.",
            ),
        )
    if committee_members:
        if sorted(committee_members) != sorted(CANONICAL_COMMITTEE):
            raise HolocubeError(
                error_code="SECOPS_COMMITTEE_COMPOSITION_INVALID",
                message=f"Emergency Security Committee MUST be exact 5 members {CANONICAL_COMMITTEE}; got {committee_members}.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Attempted to alter the 5-member Emergency Security Committee.",
                    why_holocube_stopped="Committee membership is locked (CEO, SecOps-Head, Development-Head, QA-Head, Todd — never Design-Head).",
                    risk_if_ignored="Governance violation.",
                    action_required="Use the exact 5 canonical committee members.",
                ),
            )
    if monitoring_mode == "telemetry_backed" and not telemetry_deployed:
        raise HolocubeError(
            error_code="SECOPS_MONITORING_NO_TELEMETRY",
            message="Cannot claim telemetry_backed monitoring without deployed telemetry (`--telemetry-deployed`).",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Claimed telemetry-backed monitoring without deployed telemetry.",
                why_holocube_stopped="Holocube forbids false monitoring claims.",
                risk_if_ignored="False security posture.",
                action_required="Use `manual_scheduled_check` or `none`, or deploy real telemetry.",
            ),
        )

    pdir, meta = load_project_identity(project_dir)
    now = utc_now_iso()
    inc_id = f"hc_inc_{uuid.uuid4().hex[:10]}"
    inc = {
        "schema_version": "1.0",
        "incident_id": inc_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "severity": severity,
        "state": "DETECTED",
        "defcon_level": "NONE",
        "committee": list(CANONICAL_COMMITTEE),
        "monitoring_mode": monitoring_mode,
        "shared_dependency_expansion": shared_dependency_expansion,
        "evidence_refs": list(evidence_refs or []),
        "temporary_containment": None,
        "permanent_remediation": None,
        "independent_verification": None,
        "transition_history": [
            {"from_state": None, "to_state": "DETECTED", "actor": "SecOps-Head", "reason": summary, "timestamp_utc": now}
        ],
        "created_utc": now,
        "updated_utc": now,
    }
    _save_incident(pdir, inc)
    _append_ledger(
        holocube_home, pdir, meta,
        event_type="SECOPS_INCIDENT_CREATED",
        summary=f"Created SecOps incident {inc_id} ({severity}): {summary}",
        payload={"incident_id": inc_id, "severity": severity, "monitoring_mode": monitoring_mode},
    )
    return inc


def secops_transition(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    incident_id: str,
    to_state: str,
    actor: str,
    reason: str,
    ceo_explicit_invoke_todd: bool = False,
    verified_by_qa: bool = False,
    verified_by_secops: bool = False,
    implementer_dept: str | None = None,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    ip = _inc_path(pdir, incident_id)
    if not ip.is_file():
        raise HolocubeError(
            error_code="SECOPS_INCIDENT_NOT_FOUND",
            message=f"Incident '{incident_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Incident '{incident_id}' does not exist in this project.",
                why_holocube_stopped="Cannot transition an unknown incident.",
                risk_if_ignored="Cross-project or invalid reference.",
                action_required="Check incident IDs via `holocube secops status`.",
            ),
        )
    inc = load_file_strict(ip)
    cur = inc["state"]
    if to_state not in VALID_INCIDENT_TRANSITIONS.get(cur, set()):
        raise HolocubeError(
            error_code="INVALID_INCIDENT_TRANSITION",
            message=f"Illegal SecOps transition '{cur}' -> '{to_state}'. Allowed: {sorted(VALID_INCIDENT_TRANSITIONS.get(cur, set()))}.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted illegal incident transition {cur} -> {to_state}.",
                why_holocube_stopped="SecOps incident stages cannot be skipped.",
                risk_if_ignored="Unverified security closure.",
                action_required="Follow the canonical 10-state SecOps lifecycle.",
            ),
        )

    now = utc_now_iso()
    if to_state == "CONTAINED":
        if actor == "Todd" and not ceo_explicit_invoke_todd:
            raise HolocubeError(
                error_code="TODD_EXPLICIT_CEO_INVOCATION_REQUIRED",
                message="Todd cannot execute emergency containment without explicit CEO invocation (`--ceo-explicit-invoke-todd`).",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Attempted Todd containment without explicit CEO invocation.",
                    why_holocube_stopped="Todd never self-activates even during security incidents.",
                    risk_if_ignored="Unauthorized emergency shortcuts.",
                    action_required="Pass `--ceo-explicit-invoke-todd` after CEO authorization.",
                ),
            )
        inc["defcon_level"] = "DEFCON1"
        inc["temporary_containment"] = {"actor": actor, "summary": reason, "timestamp_utc": now}
    elif to_state == "RECOVERED":
        owner = implementer_dept or actor
        if owner != "Development":
            raise HolocubeError(
                error_code="PERMANENT_REMEDIATION_MUST_BE_DEVELOPMENT",
                message=f"Permanent remediation must be owned by 'Development' (got '{owner}').",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"'{owner}' attempted to record permanent remediation.",
                    why_holocube_stopped="Temporary containment and permanent remediation are separate responsibilities; Development owns permanent fixes.",
                    risk_if_ignored="Unreviewed emergency patch left permanently.",
                    action_required="Route permanent remediation through Development.",
                ),
            )
        inc["permanent_remediation"] = {"owner": "Development", "summary": reason, "timestamp_utc": now}
    elif to_state == "VERIFIED":
        if actor == "SecOps" and (inc.get("permanent_remediation") or {}).get("owner") == "SecOps":
            raise HolocubeError(
                error_code="SECOPS_SELF_VERIFICATION_FORBIDDEN",
                message="SecOps cannot independently certify its own implementation.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="SecOps attempted to self-certify its own fix.",
                    why_holocube_stopped="Independent verification requires separation of duties.",
                    risk_if_ignored="Unchecked security fix.",
                    action_required="Use independent QA + SecOps verification.",
                ),
            )
        if not (verified_by_qa and verified_by_secops):
            raise HolocubeError(
                error_code="INDEPENDENT_VERIFICATION_REQUIRED",
                message="Transition to VERIFIED requires BOTH `--verified-by-qa` and `--verified-by-secops`.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Attempted to mark permanent remediation VERIFIED without both QA and SecOps sign-off.",
                    why_holocube_stopped="Both independent QA and SecOps must verify permanent security remediation.",
                    risk_if_ignored="Incomplete security verification.",
                    action_required="Complete both independent QA and SecOps verification.",
                ),
            )
        inc["independent_verification"] = {"verified_by_qa": True, "verified_by_secops": True, "summary": reason, "timestamp_utc": now}
    elif to_state == "CLOSED":
        inc["defcon_level"] = "DEFCON3"

    inc["state"] = to_state
    inc["updated_utc"] = now
    inc["transition_history"].append({"from_state": cur, "to_state": to_state, "actor": actor, "reason": reason, "timestamp_utc": now})
    _save_incident(pdir, inc)

    ev_type = "SECOPS_INCIDENT_CLOSED" if to_state == "CLOSED" else "SECOPS_INCIDENT_TRANSITIONED"
    _append_ledger(
        holocube_home, pdir, meta,
        event_type=ev_type,
        summary=f"SecOps incident {incident_id}: {cur} -> {to_state} (DEFCON={inc['defcon_level']}).",
        payload={"incident_id": incident_id, "from": cur, "to": to_state, "defcon_level": inc["defcon_level"]},
    )
    return inc


def secops_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    idir = _sec_dir(pdir) / "incidents"
    incs = [load_file_strict(p) for p in sorted(idir.glob("hc_inc_*.json"))]
    return {
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "incident_count": len(incs),
        "canonical_committee": list(CANONICAL_COMMITTEE),
        "incidents": incs,
    }
