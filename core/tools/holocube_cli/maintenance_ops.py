"""Maintenance Department Operational Engine (M9).

Dormant-by-default operational evidence consolidation:
- Remains DORMANT across project init, project open, version switch, workflow pause/resume,
  deployment completion, and security incident closure.
- Activates ONLY via explicit CEO reopen (`maint open --ceo-reopen-maintenance`).
- Consolidates Deployment, QA, SecOps, user complaints, and recurring defect evidence
  with duplicate event_id rejection and cross-version tracking.
- Forwards consolidated findings to Planning via handover; NEVER prioritizes features
  or authorizes code edits.
- Restores DORMANT state cleanly on `maint close`.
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

VALID_SOURCES = ("deployment", "qa", "secops", "user_complaint", "recurring_defect", "monitoring")


def _maint_dir(pdir: Path) -> Path:
    md = pdir / ".holocube" / "maintenance"
    md.mkdir(parents=True, exist_ok=True)
    return md


def _logbook_path(pdir: Path) -> Path:
    return _maint_dir(pdir) / "logbook.json"


def _load_or_init_logbook(pdir: Path, meta: dict[str, Any], *, create_if_missing: bool = False) -> dict[str, Any]:
    lp = _logbook_path(pdir)
    if lp.is_file():
        return load_file_strict(lp)
    doc = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "state": "DORMANT",
        "reopen_count": 0,
        "entries": [],
        "planning_handovers": [],
        "updated_utc": utc_now_iso(),
    }
    if create_if_missing:
        _save_logbook(pdir, doc)
    return doc


def _save_logbook(pdir: Path, doc: dict[str, Any]) -> None:
    doc["updated_utc"] = utc_now_iso()
    schema = load_file_strict(schemas_dir() / "maintenance-logbook.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="MAINTENANCE_LOGBOOK_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Maintenance logbook failed schema validation.",
                why_holocube_stopped="Malformed maintenance records cannot be persisted.",
                risk_if_ignored="Corrupted operational history.",
                action_required="Inspect logbook parameters.",
            ),
        )
    safe_write_bytes(_logbook_path(pdir), (json.dumps(doc, indent=2) + "\n").encode("utf-8"), [_maint_dir(pdir)])


def _append_ledger(holocube_home: Path, pdir: Path, meta: dict[str, Any], *, actor: str, event_type: str, summary: str, payload: dict[str, Any]) -> None:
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


def maint_status(*, project_dir: str | Path) -> dict[str, Any]:
    """Read-only inspection of Maintenance state (NEVER activates Maintenance!)."""
    pdir, meta = load_project_identity(project_dir)
    doc = _load_or_init_logbook(pdir, meta, create_if_missing=False)
    cross_ver = [e for e in doc["entries"] if len(e["affected_versions"]) > 1]
    sec_links = [e for e in doc["entries"] if e.get("security_ref")]
    return {
        "project_id": meta["project_id"],
        "state": doc["state"],
        "reopen_count": doc["reopen_count"],
        "entry_count": len(doc["entries"]),
        "cross_version_issue_count": len(cross_ver),
        "security_logbook_links": len(sec_links),
        "planning_handover_count": len(doc["planning_handovers"]),
    }


def maint_open(*, project_dir: str | Path, holocube_home: Path, ceo_reopen_maintenance: bool, reason: str) -> dict[str, Any]:
    if not ceo_reopen_maintenance:
        raise HolocubeError(
            error_code="MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN",
            message="Maintenance remains DORMANT by default and requires explicit `--ceo-reopen-maintenance`.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted to open Maintenance without explicit CEO reopen authorization.",
                why_holocube_stopped="Maintenance never activates automatically on project open, version switch, or deployment.",
                risk_if_ignored="Unrequested background maintenance activity.",
                action_required="Pass `--ceo-reopen-maintenance` as CEO to reopen Maintenance.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    doc = _load_or_init_logbook(pdir, meta, create_if_missing=True)
    doc["state"] = "ACTIVE"
    doc["reopen_count"] += 1
    _save_logbook(pdir, doc)
    _append_ledger(
        holocube_home, pdir, meta,
        actor="ceo", event_type="MAINTENANCE_REOPENED_BY_CEO",
        summary=f"CEO reopened Maintenance (reopen #{doc['reopen_count']}): {reason}",
        payload={"reopen_count": doc["reopen_count"], "reason": reason},
    )
    return {"state": "ACTIVE", "reopen_count": doc["reopen_count"], "reason": reason}


def maint_log(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    event_id: str,
    source: str,
    summary: str,
    affected_versions: list[str] | None = None,
    security_ref: str | None = None,
) -> dict[str, Any]:
    if source not in VALID_SOURCES:
        raise HolocubeError(
            error_code="INVALID_MAINTENANCE_SOURCE",
            message=f"Unknown maintenance source '{source}'. Allowed: {VALID_SOURCES}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid evidence source '{source}'.",
                why_holocube_stopped="Only canonical operational evidence sources are accepted.",
                risk_if_ignored="Untraceable logbook entries.",
                action_required=f"Use one of: {', '.join(VALID_SOURCES)}.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    doc = _load_or_init_logbook(pdir, meta, create_if_missing=False)
    if doc["state"] != "ACTIVE":
        raise HolocubeError(
            error_code="MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN",
            message="Maintenance is DORMANT; reopen explicitly via `maint open --ceo-reopen-maintenance` before logging.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted to record maintenance evidence while Maintenance is DORMANT.",
                why_holocube_stopped="Dormant Maintenance does not accept operational writes.",
                risk_if_ignored="Silent background activation.",
                action_required="Reopen Maintenance explicitly first.",
            ),
        )
    if any(e["event_id"] == event_id for e in doc["entries"]):
        raise HolocubeError(
            error_code="DUPLICATE_MAINTENANCE_EVENT",
            message=f"Maintenance event_id '{event_id}' already exists in logbook.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"Duplicate maintenance event '{event_id}' rejected.",
                why_holocube_stopped="Deduplication prevents inflating recurring issue counts.",
                risk_if_ignored="Skewed operational triage.",
                action_required="Use a unique event_id for a new observation.",
            ),
        )
    versions = sorted({meta["version_id"], *(affected_versions or [])})
    entry = {
        "event_id": event_id,
        "source": source,
        "version_id": meta["version_id"],
        "affected_versions": versions,
        "summary": summary,
        "security_ref": security_ref,
        "recorded_utc": utc_now_iso(),
    }
    doc["entries"].append(entry)
    _save_logbook(pdir, doc)
    _append_ledger(
        holocube_home, pdir, meta,
        actor="maintenance", event_type="MAINTENANCE_LOGBOOK_RECORDED",
        summary=f"Maintenance consolidated [{source}] ({event_id}): {summary}",
        payload=entry,
    )
    return {"entry": entry, "cross_version": len(versions) > 1}


def maint_handover_planning(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    summary: str,
    authorizes_implementation: bool = False,
    prioritizes_features: bool = False,
) -> dict[str, Any]:
    if authorizes_implementation or prioritizes_features:
        raise HolocubeError(
            error_code="MAINTENANCE_AUTHORITY_EXCEEDED",
            message="Maintenance cannot independently prioritize features or authorize implementation; forward evidence to Planning only.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Maintenance attempted to prioritize features or authorize code edits.",
                why_holocube_stopped="Planning owns requirements and product direction; Maintenance consolidates evidence only.",
                risk_if_ignored="Bypass of Planning/Resourcing governance.",
                action_required="Forward consolidated evidence to Planning without authorizing implementation.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    doc = _load_or_init_logbook(pdir, meta, create_if_missing=False)
    if doc["state"] != "ACTIVE":
        raise HolocubeError(
            error_code="MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN",
            message="Maintenance is DORMANT; reopen explicitly before generating a Planning handover.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Attempted Maintenance handover while DORMANT.",
                why_holocube_stopped="Dormant Maintenance cannot initiate handovers.",
                risk_if_ignored="Unrequested Planning escalation.",
                action_required="Reopen Maintenance explicitly first.",
            ),
        )
    ho = {
        "handover_id": f"ho_maint_plan_{uuid.uuid4().hex[:8]}",
        "recipient": "Planning",
        "summary": summary,
        "consolidated_event_ids": [e["event_id"] for e in doc["entries"]],
        "created_utc": utc_now_iso(),
    }
    doc["planning_handovers"].append(ho)
    _save_logbook(pdir, doc)
    _append_ledger(
        holocube_home, pdir, meta,
        actor="maintenance", event_type="MAINTENANCE_HANDOVER_TO_PLANNING",
        summary=f"Maintenance handed over {len(ho['consolidated_event_ids'])} consolidated items to Planning ({ho['handover_id']}).",
        payload=ho,
    )
    return ho


def maint_close(*, project_dir: str | Path, holocube_home: Path, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    doc = _load_or_init_logbook(pdir, meta, create_if_missing=True)
    doc["state"] = "DORMANT"
    _save_logbook(pdir, doc)
    _append_ledger(
        holocube_home, pdir, meta,
        actor="maintenance", event_type="MAINTENANCE_CLOSED_DORMANT",
        summary=f"Maintenance closed and returned to DORMANT: {reason}",
        payload={"state": "DORMANT", "reason": reason},
    )
    return {"state": "DORMANT", "reason": reason}
