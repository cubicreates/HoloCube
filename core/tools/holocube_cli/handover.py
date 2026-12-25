"""Departmental Handover System, strict 2-stage validation, revision history, and external Mega Prompt generation."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .guard import guard_check, load_departments_registry
from .ledger import append_event
from .op_journal import repo_root, schemas_dir, sha256_bytes, sha256_file
from .output import utc_now_iso
from .paths import safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict, loads_strict

HANDOVER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,63}$")

STAGE_ALLOWED_SENDERS: dict[str, set[str]] = {
    "idea_discovery": {"Holocube-HQ", "Planning"},
    "feasibility_and_srs": {"Planning", "Holocube-HQ", "Resourcing"},
    "architecture_and_design": {"Resourcing", "Holocube-HQ", "Design"},
    "implementation": {"Design", "Development"},
    "independent_qa": {"Development", "Todd", "QA"},
    "deployment_and_release": {"QA", "Deployment"},
    "maintenance": {"Deployment", "Maintenance"},
    "marketing": {"Holocube-HQ", "Marketing", "Planning"},
    "security_incident": {"SecOps", "Development", "QA", "Holocube-HQ"},
    "emergency_todd": {"Holocube-HQ", "Todd", "SecOps"},
    "mediation": {"Holocube-HQ", "Mediator", "Planning", "Resourcing", "Design"},
}

EXTERNAL_DEPARTMENTS = frozenset({"Planning", "Resourcing", "Marketing", "Mediator"})


def _validate_handover_id(hid: str) -> str:
    if not isinstance(hid, str) or not HANDOVER_ID_RE.match(hid):
        raise HolocubeError(
            error_code="INVALID_HANDOVER_ID",
            message=f"Invalid handover_id {hid!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid handover ID '{hid}'.",
                why_holocube_stopped="Handover IDs must be safe alphanumeric/underscore/hyphen strings.",
                risk_if_ignored="Path traversal.",
                action_required="Provide a valid handover ID.",
            ),
        )
    return hid


def _handover_dir(pdir: Path) -> Path:
    hd = pdir / ".holocube" / "handovers"
    (hd / "records").mkdir(parents=True, exist_ok=True)
    (hd / "outbound").mkdir(parents=True, exist_ok=True)
    (hd / "inbound").mkdir(parents=True, exist_ok=True)
    return hd


def _record_path(hd: Path, hid: str, rev: int) -> Path:
    return hd / "records" / f"{hid}.r{rev}.json"


def _latest_revision_path(hd: Path, hid: str) -> Path | None:
    matches = sorted((hd / "records").glob(f"{hid}.r*.json"))
    if not matches:
        return None
    # Sort numerically by revision suffix
    def _rev_num(p: Path) -> int:
        m = re.search(r"\.r(\d+)\.json$", p.name)
        return int(m.group(1)) if m else 0

    return max(matches, key=_rev_num)


def _log_handover_event(
    pdir: Path,
    holocube_home: Path,
    meta: dict[str, Any],
    *,
    event_type: str,
    dept: str,
    summary: str,
    payload: dict[str, Any],
) -> None:
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    actor = dept.lower() if dept.lower() in {
        "planning", "resourcing", "design", "development", "qa",
        "deployment", "maintenance", "marketing", "secops", "todd",
    } else ("arbitration" if dept == "Mediator" else "system")
    if (z3 / "ledger" / "events.jsonl").exists():
        try:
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
        except HolocubeError:
            pass


def handover_create(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    input_json_path: str | Path,
) -> dict[str, Any]:
    """Create and validate revision 1 of a structured departmental handover record."""
    pdir, meta = load_project_identity(project_dir)
    hd = _handover_dir(pdir)
    raw_doc = load_file_strict(Path(input_json_path))
    if not isinstance(raw_doc, dict):
        raise HolocubeError(
            error_code="INVALID_HANDOVER_PAYLOAD",
            message="Handover input must be a JSON object.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Handover file was not a JSON object.",
                why_holocube_stopped="Structured handovers require a key-value JSON object.",
                risk_if_ignored="Malformed workflow state.",
                action_required="Provide a valid handover JSON file.",
            ),
        )

    hid = _validate_handover_id(str(raw_doc.get("handover_id", "")))
    if _latest_revision_path(hd, hid) is not None:
        raise HolocubeError(
            error_code="HANDOVER_ALREADY_EXISTS",
            message=f"Handover '{hid}' already exists; use `handover revise` to preserve history.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{hid}' already exists.",
                why_holocube_stopped="Holocube never silently overwrites earlier handovers.",
                risk_if_ignored="Audit trail loss.",
                action_required="Use `holocube handover revise` to submit a new revision.",
            ),
        )

    # Compute sha256 for existing local attachments without claiming external inspection
    attachments = []
    for att in raw_doc.get("recommended_attachments", []):
        if isinstance(att, dict) and "path" in att:
            rel = str(att["path"])
            cand = pdir / rel
            computed_sha = None
            if cand.is_file():
                validate_path(cand, [pdir])
                computed_sha = sha256_file(cand)
            attachments.append(
                {
                    "path": rel,
                    "tier": att.get("tier", "recommended"),
                    "sha256": att.get("sha256") or computed_sha,
                    "inspected": bool(att.get("inspected", False)),
                }
            )

    doc = dict(raw_doc)
    doc["handover_schema_version"] = "1.0"
    doc["revision"] = 1
    doc["parent_handover_id"] = doc.get("parent_handover_id", None)
    doc["status"] = "DRAFT"
    doc["recommended_attachments"] = attachments
    doc.setdefault("created_utc", utc_now_iso())

    schema = load_file_strict(schemas_dir() / "handover-record.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="HANDOVER_SCHEMA_VALIDATION_FAILED",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{hid}' failed schema validation.",
                why_holocube_stopped="Missing or invalid required handover fields.",
                risk_if_ignored="Incomplete context would confuse downstream departments.",
                action_required="Supply all required handover fields and retry.",
            ),
        )

    rpath = _record_path(hd, hid, 1)
    safe_write_bytes(rpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
    _log_handover_event(
        pdir,
        holocube_home,
        meta,
        event_type="HANDOVER_CREATED",
        dept=doc["sender_department"],
        summary=f"Created handover '{hid}' r1 ({doc['sender_department']} -> {doc['recipient_department']}).",
        payload={"handover_id": hid, "revision": 1, "stage": doc["workflow_stage"]},
    )
    return {"handover_id": hid, "revision": 1, "path": str(rpath), "status": doc["status"]}


def handover_validate(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    handover_id: str | None = None,
    input_path: str | Path | None = None,
) -> dict[str, Any]:
    """Strictly validate handover schema, sender/recipient, project/version, attachments, workflow, and guard permissions."""
    pdir, meta = load_project_identity(project_dir)
    hd = _handover_dir(pdir)

    rpath: Path | None = None
    if input_path is not None:
        doc = load_file_strict(Path(input_path))
        hid = str(doc.get("handover_id", "<unknown>"))
    elif handover_id is not None:
        _validate_handover_id(handover_id)
        rpath = _latest_revision_path(hd, handover_id)
        if rpath is None:
            raise HolocubeError(
                error_code="HANDOVER_NOT_FOUND",
                message=f"Handover '{handover_id}' not found.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Handover '{handover_id}' does not exist.",
                    why_holocube_stopped="Cannot validate a missing handover.",
                    risk_if_ignored="None.",
                    action_required="Create the handover first.",
                ),
            )
        doc = load_file_strict(rpath)
        hid = handover_id
    else:
        raise HolocubeError(
            error_code="MISSING_HANDOVER_TARGET",
            message="Pass --handover-id or --input.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="No handover target was provided.",
                why_holocube_stopped="Need either --handover-id or --input.",
                risk_if_ignored="None.",
                action_required="Specify --handover-id or --input.",
            ),
        )

    issues: list[str] = []
    schema = load_file_strict(schemas_dir() / "handover-record.schema.json")
    s_errs = validate_against_schema(doc, schema)
    if s_errs:
        issues.extend([f"SCHEMA:{e}" for e in s_errs])

    if doc.get("project_id") != meta["project_id"]:
        issues.append(f"PROJECT_ID_MISMATCH: expected {meta['project_id']}, got {doc.get('project_id')}")
    if doc.get("version_id") != meta["version_id"]:
        issues.append(f"VERSION_ID_MISMATCH: expected {meta['version_id']}, got {doc.get('version_id')}")

    sender = doc.get("sender_department")
    recip = doc.get("recipient_department")
    if sender == recip:
        issues.append(f"SELF_HANDOVER_FORBIDDEN: sender and recipient cannot both be '{sender}'")

    stage = doc.get("workflow_stage", "")
    if stage in STAGE_ALLOWED_SENDERS and sender not in STAGE_ALLOWED_SENDERS[stage]:
        issues.append(f"WORKFLOW_STAGE_INCOMPATIBLE: sender '{sender}' is not valid for stage '{stage}'")

    # Previous handovers reference check
    for prev_id in doc.get("previous_handovers", []):
        if _latest_revision_path(hd, prev_id) is None:
            issues.append(f"MISSING_PREVIOUS_HANDOVER_REF:{prev_id}")

    # Evidence & attachment checks (never pretend uninspected or missing files were inspected)
    for ev_ref in doc.get("evidence_refs", []):
        cand = pdir / ev_ref
        if not cand.exists():
            issues.append(f"MISSING_EVIDENCE_REF:{ev_ref}")

    for att in doc.get("recommended_attachments", []):
        if not isinstance(att, dict):
            continue
        apath = att.get("path", "")
        tier = att.get("tier", "recommended")
        cand = pdir / apath
        if tier == "essential" and not cand.is_file():
            issues.append(f"MISSING_ESSENTIAL_ATTACHMENT:{apath}")
        elif cand.is_file():
            validate_path(cand, [pdir])
            if att.get("sha256") and sha256_file(cand) != att["sha256"]:
                issues.append(f"ATTACHMENT_HASH_MISMATCH:{apath}")

    # Permission & scope compatibility check via Guard
    ps_req = doc.get("permission_and_scope_requirements", {})
    depts = load_departments_registry()
    if recip in depts:
        allowed_perms = set(depts[recip]["allowed_permissions"])
        for rp in ps_req.get("required_permissions", []):
            if rp not in allowed_perms:
                issues.append(f"PERMISSION_INCOMPATIBLE:{recip} lacks required permission '{rp}'")
    if ps_req.get("scope") == "GLOBAL" and recip != "Holocube-HQ":
        issues.append(f"SCOPE_INCOMPATIBLE:GLOBAL handover target '{recip}' requires CEO/Holocube-HQ")

    if issues:
        if rpath is not None and rpath.is_file():
            doc["status"] = "RETURNED_FOR_REVISION"
            doc["validation_notes"] = issues
            safe_write_bytes(rpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
            _log_handover_event(
                pdir,
                holocube_home,
                meta,
                event_type="HANDOVER_RETURNED_FOR_REVISION",
                dept=str(recip),
                summary=f"Handover '{hid}' returned for revision: {len(issues)} issue(s).",
                payload={"handover_id": hid, "issues": issues},
            )
        raise HolocubeError(
            error_code="HANDOVER_VALIDATION_FAILED",
            message=f"Handover '{hid}' returned for revision: {'; '.join(issues)}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{hid}' failed validation ({len(issues)} issue(s)).",
                why_holocube_stopped="; ".join(issues[:3]),
                risk_if_ignored="Incomplete or mismatched context would cause downstream engineering errors.",
                action_required="Revise the handover via `holocube handover revise` addressing all reported issues.",
            ),
        )

    if rpath is not None and rpath.is_file():
        doc["status"] = "STRUCTURALLY_VALID_PENDING_REVIEW"
        doc["validation_notes"] = ["Validated cleanly."]
        safe_write_bytes(rpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
        _log_handover_event(
            pdir,
            holocube_home,
            meta,
            event_type="HANDOVER_VALIDATED",
            dept=str(recip),
            summary=f"Validated handover '{hid}' r{doc['revision']}.",
            payload={"handover_id": hid, "revision": doc["revision"]},
        )
    return {"valid": True, "handover_id": hid, "status": "STRUCTURALLY_VALID_PENDING_REVIEW", "issues": []}


def handover_revise(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    handover_id: str,
    input_json_path: str | Path,
) -> dict[str, Any]:
    """Create next revision of a handover while preserving all earlier revisions untouched."""
    pdir, meta = load_project_identity(project_dir)
    _validate_handover_id(handover_id)
    hd = _handover_dir(pdir)
    prev_path = _latest_revision_path(hd, handover_id)
    if prev_path is None:
        raise HolocubeError(
            error_code="HANDOVER_NOT_FOUND",
            message=f"Cannot revise unknown handover '{handover_id}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' does not exist.",
                why_holocube_stopped="Cannot revise a missing handover.",
                risk_if_ignored="None.",
                action_required="Run `handover create` first.",
            ),
        )
    prev_doc = load_file_strict(prev_path)
    new_rev = int(prev_doc["revision"]) + 1
    raw_doc = load_file_strict(Path(input_json_path))
    doc = dict(raw_doc)
    doc["handover_schema_version"] = "1.0"
    doc["handover_id"] = handover_id
    doc["revision"] = new_rev
    doc["parent_handover_id"] = f"{handover_id}.r{prev_doc['revision']}"
    doc["status"] = "DRAFT"
    doc["created_utc"] = utc_now_iso()

    schema = load_file_strict(schemas_dir() / "handover-record.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="HANDOVER_SCHEMA_VALIDATION_FAILED",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Revised handover '{handover_id}' r{new_rev} failed schema validation.",
                why_holocube_stopped="Invalid fields.",
                risk_if_ignored="Broken revision.",
                action_required="Fix schema errors.",
            ),
        )
    new_path = _record_path(hd, handover_id, new_rev)
    safe_write_bytes(new_path, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
    _log_handover_event(
        pdir,
        holocube_home,
        meta,
        event_type="HANDOVER_REVISED",
        dept=doc["sender_department"],
        summary=f"Revised handover '{handover_id}' -> r{new_rev} (prior r{prev_doc['revision']} preserved).",
        payload={"handover_id": handover_id, "revision": new_rev, "parent": doc["parent_handover_id"]},
    )
    return {"handover_id": handover_id, "revision": new_rev, "path": str(new_path), "prior_preserved": str(prev_path)}


def handover_accept(*, project_dir: str | Path, holocube_home: Path, handover_id: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    _validate_handover_id(handover_id)
    hd = _handover_dir(pdir)
    rpath = _latest_revision_path(hd, handover_id)
    if rpath is None:
        raise HolocubeError(
            error_code="HANDOVER_NOT_FOUND",
            message=f"Handover '{handover_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' does not exist.",
                why_holocube_stopped="Missing handover.",
                risk_if_ignored="None.",
                action_required="Create handover first.",
            ),
        )
    handover_validate(project_dir=pdir, holocube_home=holocube_home, handover_id=handover_id)
    doc = load_file_strict(rpath)
    doc["status"] = "ACCEPTED"
    safe_write_bytes(rpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
    _log_handover_event(
        pdir,
        holocube_home,
        meta,
        event_type="HANDOVER_ACCEPTED",
        dept=doc["recipient_department"],
        summary=f"Accepted handover '{handover_id}' r{doc['revision']}.",
        payload={"handover_id": handover_id, "revision": doc["revision"]},
    )
    return {"handover_id": handover_id, "revision": doc["revision"], "status": "ACCEPTED"}


def handover_acknowledge(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    handover_id: str,
    note: str,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    _validate_handover_id(handover_id)
    hd = _handover_dir(pdir)
    rpath = _latest_revision_path(hd, handover_id)
    if rpath is None:
        raise HolocubeError(
            error_code="HANDOVER_NOT_FOUND",
            message=f"Handover '{handover_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' not found.",
                why_holocube_stopped="Missing handover.",
                risk_if_ignored="None.",
                action_required="Create and accept handover first.",
            ),
        )
    doc = load_file_strict(rpath)
    if doc["status"] != "ACCEPTED":
        raise HolocubeError(
            error_code="HANDOVER_NOT_ACCEPTED",
            message=f"Cannot acknowledge handover '{handover_id}' in status '{doc['status']}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' is '{doc['status']}', not ACCEPTED.",
                why_holocube_stopped="Only accepted handovers can be acknowledged.",
                risk_if_ignored="Premature acknowledgement.",
                action_required="Run `handover accept` first.",
            ),
        )
    doc["status"] = "ACKNOWLEDGED"
    doc["acknowledgement_note"] = note
    safe_write_bytes(rpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
    _log_handover_event(
        pdir,
        holocube_home,
        meta,
        event_type="HANDOVER_ACKNOWLEDGED",
        dept=doc["recipient_department"],
        summary=f"Recipient {doc['recipient_department']} acknowledged '{handover_id}' r{doc['revision']}: {note}",
        payload={"handover_id": handover_id, "revision": doc["revision"], "note": note},
    )
    return {"handover_id": handover_id, "revision": doc["revision"], "status": "ACKNOWLEDGED", "note": note}


def handover_mega_prompt(
    *,
    project_dir: str | Path,
    handover_id: str,
    handover_type: str = "hq_to_planning",
    assumptions: list[str] | None = None,
    recommendations: list[str] | None = None,
) -> dict[str, Any]:
    """Generate a self-contained external AI Mega Prompt with Fenced Strict JSON envelope (holocube_envelope_v1)."""
    pdir, meta = load_project_identity(project_dir)
    _validate_handover_id(handover_id)
    hd = _handover_dir(pdir)
    rpath = _latest_revision_path(hd, handover_id)
    if rpath is None:
        raise HolocubeError(
            error_code="HANDOVER_NOT_FOUND",
            message=f"Handover '{handover_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Handover '{handover_id}' does not exist.",
                why_holocube_stopped="Cannot render Mega Prompt without handover record.",
                risk_if_ignored="None.",
                action_required="Run `handover create` first.",
            ),
        )
    doc = load_file_strict(rpath)

    expected_atts = []
    required_atts = []
    optional_atts = []
    missing_atts = []
    for att in doc.get("recommended_attachments", []):
        ap = att["path"]
        tier = att["tier"]
        tok = att.get("sha256") or "NOT_ON_DISK"
        expected_atts.append({"path": ap, "tier": tier, "expected_revision_token": tok})
        if tier == "essential":
            required_atts.append(ap)
        else:
            optional_atts.append(ap)
        if not (pdir / ap).is_file():
            missing_atts.append(ap)

    envelope = {
        "protocol": "holocube_envelope_v1",
        "schema_version": "1.0",
        "envelope_kind": "outbound_mega_prompt",
        "handover_id": handover_id,
        "handover_type": handover_type,
        "project_id": meta["project_id"],
        "project_slug": meta["project_slug"],
        "version_id": meta["version_id"],
        "version_label": meta["version_label"],
        "project_classification": meta.get("classification", "TBD"),
        "sender_department": doc["sender_department"],
        "recipient_department": doc["recipient_department"],
        "expected_attachments": expected_atts,
    }
    env_schema = load_file_strict(schemas_dir() / "handover-envelope.schema.json")
    errs = validate_against_schema(envelope, env_schema)
    if errs:
        raise HolocubeError(
            error_code="MEGA_PROMPT_ENVELOPE_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Generated Mega Prompt envelope failed schema validation.",
                why_holocube_stopped="External AI prompts must conform strictly to holocube_envelope_v1.",
                risk_if_ignored="External AI handover parsing could fail.",
                action_required="Check handover_type and recipient_department.",
            ),
        )

    dept_slug = doc["recipient_department"].strip().lower()
    tpl_path = repo_root() / "core" / "templates" / "mega-prompts" / f"{dept_slug}.md"
    rubric_block = ""
    if tpl_path.is_file():
        rubric_block = tpl_path.read_text(encoding="utf-8").strip()

    _inbound_type_map = {
        "hq_to_planning": "planning_to_hq",
        "hq_to_resourcing": "resourcing_to_hq",
        "hq_to_marketing": "marketing_to_hq",
        "hq_to_mediator": "mediator_to_hq",
    }
    return_envelope_template = {
        "protocol": "holocube_envelope_v1",
        "schema_version": "1.0",
        "envelope_kind": "inbound_handover",
        "handover_id": handover_id,
        "handover_type": _inbound_type_map.get(handover_type, "planning_to_hq"),
        "project_id": meta["project_id"],
        "project_slug": meta["project_slug"],
        "version_id": meta["version_id"],
        "version_label": meta["version_label"],
        "project_classification": meta.get("classification", "TBD"),
        "sender_department": doc["recipient_department"],
        "recipient_department": "Holocube-HQ",
        "part": 1,
        "total_parts": 1,
        "completeness_status": "complete",
        "attachment_attestations": [],
        "decisions_count": 0,
        "open_questions_blocking": False,
    }

    md_lines = [
        f"# HOLOCUBE EXTERNAL AI MEGA PROMPT — {doc['recipient_department']}",
        "",
        "```holocube-envelope",
        json.dumps(envelope, indent=2, ensure_ascii=False),
        "```",
        "",
        "## 1. Courier Notice (External-First Workflow — D-07)",
        "The CEO acts as manual courier between Holocube IDE and this external conversation so IDE sidebar tokens stay reserved for coding, design, QA, and deployment.",
        "",
    ]
    if rubric_block:
        md_lines.extend([rubric_block, ""])
    md_lines.extend(
        [
            "## 2. Verified Facts & Completed Work",
            *[f"- {w}" for w in doc["completed_work"]],
            "",
            "## 3. CEO Decisions Already Made",
            *([f"- {d}" for d in doc["decisions_made"]] or ["- None recorded yet."]),
            "",
            "## 4. Department Recommendations",
            *([f"- {r}" for r in (recommendations or [])] or ["- None."]),
            "",
            "## 5. Explicit Assumptions",
            *([f"- {a}" for a in (assumptions or [])] or ["- None declared."]),
            "",
            "## 6. Unresolved Questions",
            *([f"- {q}" for q in doc["open_questions"]] or ["- None."]),
            "",
            "## 7. Attachments Guide for CEO",
            f"- **Required (Essential):** {required_atts or ['None']}",
            f"- **Optional (Recommended):** {optional_atts or ['None']}",
            f"- **Missing on Disk:** {missing_atts or ['None']}",
            "",
            "## 8. Required Deliverables",
            *[f"- {o}" for o in doc["required_outputs"]],
            "",
            "## 9. Mandatory Return Envelope Instructions",
            "When your final deliverable is ready for Holocube IDE, include this exact fenced JSON block at the end of your reply (updating `project_classification` if determined):",
            "",
            "```holocube-envelope",
            json.dumps(return_envelope_template, indent=2, ensure_ascii=False),
            "```",
            "",
            f"<!-- HOLOCUBE_HANDOVER_END id={handover_id} rev={doc['revision']} -->",
        ]
    )
    out_path = hd / "outbound" / f"{handover_id}.r{doc['revision']}.mega-prompt.md"
    safe_write_bytes(out_path, ("\n".join(md_lines) + "\n").encode("utf-8"), [hd])
    return {
        "handover_id": handover_id,
        "revision": doc["revision"],
        "mega_prompt_path": str(out_path),
        "rubric_included": bool(rubric_block),
        "required_attachments": required_atts,
        "optional_attachments": optional_atts,
        "missing_attachments": missing_atts,
    }


_FENCED_ENVELOPE_RE = re.compile(
    r"```(?:holocube-envelope|json)\s*\r?\n(.*?)\r?\n```",
    re.DOTALL | re.IGNORECASE,
)


def handover_parse_inbound(
    *,
    project_dir: str | Path,
    markdown_path: str | Path,
) -> dict[str, Any]:
    """Extract and strictly validate a fenced `holocube_envelope_v1` block from a pasted external chatbot reply."""
    pdir, meta = load_project_identity(project_dir)
    md_file = Path(markdown_path)
    if not md_file.is_file():
        raise HolocubeError(
            error_code="INBOUND_FILE_NOT_FOUND",
            message=f"Inbound reply file not found: '{md_file}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Could not find inbound reply file '{md_file}'.",
                why_holocube_stopped="Cannot parse missing external chatbot reply.",
                risk_if_ignored="None.",
                action_required="Save the external AI reply as a Markdown file and pass --reply-file.",
            ),
        )
    text = md_file.read_text(encoding="utf-8")
    matches = _FENCED_ENVELOPE_RE.findall(text)
    if not matches:
        raise HolocubeError(
            error_code="INBOUND_ENVELOPE_MISSING",
            message="No fenced ```holocube-envelope or ```json block found in the external reply.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The pasted external chatbot reply did not contain a fenced holocube-envelope JSON block.",
                why_holocube_stopped="Structured handovers require a valid holocube_envelope_v1 header.",
                risk_if_ignored="Unverified or misrouted handover.",
                action_required="Ask the external chatbot to append the fenced ```holocube-envelope JSON block from Section 9 of the Mega Prompt.",
            ),
        )

    env_schema = load_file_strict(schemas_dir() / "handover-envelope.schema.json")
    parsed_env: dict[str, Any] | None = None
    last_err = ""
    for candidate in reversed(matches):
        try:
            obj = loads_strict(candidate.strip())
            if isinstance(obj, dict) and obj.get("protocol") == "holocube_envelope_v1":
                errs = validate_against_schema(obj, env_schema)
                if not errs:
                    parsed_env = obj
                    break
                last_err = "; ".join(errs)
        except Exception as exc:
            last_err = str(exc)

    if parsed_env is None:
        raise HolocubeError(
            error_code="INBOUND_ENVELOPE_INVALID",
            message=f"No valid holocube_envelope_v1 block found ({last_err}).",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The fenced JSON block in the external reply failed strict holocube_envelope_v1 validation.",
                why_holocube_stopped="Malformed or duplicate-key JSON envelopes are rejected fail-closed.",
                risk_if_ignored="Corrupted handover state.",
                action_required="Inspect the JSON block and fix schema errors before re-importing.",
            ),
        )

    if parsed_env["project_id"] != meta["project_id"]:
        raise HolocubeError(
            error_code="CROSS_PROJECT_INBOUND_DENIED",
            message=f"Inbound envelope project_id '{parsed_env['project_id']}' does not match active project '{meta['project_id']}'.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="Attempted to import an external handover belonging to a different project.",
                why_holocube_stopped="Cross-project handover injection is blocked.",
                risk_if_ignored="Project state contamination.",
                action_required="Import this reply into the matching project workspace.",
            ),
        )

    hid = _validate_handover_id(str(parsed_env["handover_id"]))
    hd = _handover_dir(pdir)
    saved_path = hd / "inbound" / f"{hid}.inbound-envelope.json"
    safe_write_bytes(saved_path, (json.dumps(parsed_env, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hd])
    return {
        "handover_id": hid,
        "sender_department": parsed_env["sender_department"],
        "recipient_department": parsed_env["recipient_department"],
        "project_classification": parsed_env["project_classification"],
        "saved_envelope_path": str(saved_path),
        "envelope": parsed_env,
    }


def handover_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    hd = _handover_dir(pdir)
    records = []
    for fp in sorted((hd / "records").glob("*.json")):
        d = load_file_strict(fp)
        records.append(
            {
                "handover_id": d["handover_id"],
                "revision": d["revision"],
                "sender": d["sender_department"],
                "recipient": d["recipient_department"],
                "stage": d["workflow_stage"],
                "status": d["status"],
            }
        )
    return {"project_id": meta["project_id"], "record_count": len(records), "records": records}
