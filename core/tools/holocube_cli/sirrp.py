"""Operational SIRRP (Safe Interruption, Rollback & Recovery Protocol) engine (D-13, D-21)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .backup import create_backup, verify_backup
from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .ledger import append_event
from .op_journal import (
    _append_jsonl_fsync,
    compute_workspace_tree_sha256,
    detect_git_head,
    rmtree_readonly,
    schemas_dir,
    sha256_bytes,
    stash_dirty_worktree,
)
from .output import utc_now_iso
from .paths import revalidate_for_mutation, safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict, loads_strict

TX_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,63}$")

STEP_PHASE_ORDER = {
    "INTENT_RECORDED": 1,
    "EXECUTION_CONFIRMED_STARTED": 2,
    "EXECUTION_COMPLETED": 3,
    "COMPLETION_VERIFIED": 4,
}

BLOCKING_JOURNAL_STATES = frozenset(
    {
        "PREPARING",
        "CHECKPOINTED",
        "IN_FLIGHT",
        "VERIFYING_COMPLETION",
        "SAFE_STOPPING",
        "PAUSED_AT_SAFE_BOUNDARY",
        "INTERRUPTED_NEEDS_RECONCILIATION",
        "ROLLING_BACK",
        "VERIFYING_ROLLBACK",
        "RECOVERING_FORWARD",
        "VERIFYING_RECOVERY",
        "ROLLBACK_FAILED_QUARANTINED",
        "RECOVERY_FAILED_QUARANTINED",
        "ARCHIVING_TERMINAL",
    }
)


def validate_tx_id(tx_id: str) -> str:
    if not isinstance(tx_id, str) or not TX_ID_RE.match(tx_id):
        raise HolocubeError(
            error_code="INVALID_TX_ID",
            message=f"Transaction ID {tx_id!r} contains invalid characters or length.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid SIRRP transaction ID '{tx_id}'.",
                why_holocube_stopped="Transaction IDs must be alphanumeric/underscore/hyphen only to prevent path traversal.",
                risk_if_ignored="Crafted IDs could target files outside the journals directory.",
                action_required="Provide a valid transaction ID (4-64 safe characters).",
            ),
        )
    return tx_id


def runtime_dirs(project_dir: Path) -> dict[str, Path]:
    rt = project_dir / ".holocube" / "runtime"
    jdir = rt / "journals"
    qdir = jdir / "quarantined"
    cdir = jdir / "completed"
    sdir = rt / "stash"
    fdir = rt / "forensics"
    adir = rt / "recovery-audit"
    for d in (rt, jdir, qdir, cdir, sdir, fdir, adir):
        d.mkdir(parents=True, exist_ok=True)
    return {
        "runtime": rt,
        "journals": jdir,
        "quarantined": qdir,
        "completed": cdir,
        "stash": sdir,
        "forensics": fdir,
        "recovery_audit": adir,
    }


def _write_journal(jpath: Path, doc: dict[str, Any], authorized_root: Path) -> None:
    schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="SIRRP_JOURNAL_SCHEMA_INVALID",
            message=f"SIRRP journal failed schema validation: {errs}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="SIRRP journal failed schema validation.",
                why_holocube_stopped="Invalid transaction state cannot be persisted.",
                risk_if_ignored="Recovery tools could fail to parse the journal.",
                action_required="Inspect the reported schema error.",
            ),
        )
    safe_write_bytes(jpath, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [authorized_root])


def _load_active_journal(pdir: Path, tx_id: str) -> tuple[Path, dict[str, Any], dict[str, Path]]:
    validate_tx_id(tx_id)
    dirs = runtime_dirs(pdir)
    jpath = dirs["journals"] / f"{tx_id}.sirrp.json"
    if not jpath.is_file():
        qpath = dirs["quarantined"] / f"{tx_id}.sirrp.json"
        if qpath.is_file():
            raise HolocubeError(
                error_code="TX_QUARANTINED",
                message=f"Transaction '{tx_id}' is quarantined at {qpath} and cannot continue normally.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Transaction '{tx_id}' previously failed rollback or recovery and was quarantined.",
                    why_holocube_stopped="Quarantined failures require explicit inspection or checkpoint restore.",
                    risk_if_ignored="Unverified mutations could worsen damage.",
                    action_required="Run `holocube recover inspect` to review quarantine forensics.",
                ),
            )
        cpath = dirs["completed"] / f"{tx_id}.sirrp.json"
        if cpath.is_file():
            raise HolocubeError(
                error_code="TX_ALREADY_TERMINAL",
                message=f"Transaction '{tx_id}' is already terminal in {cpath}.",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Transaction '{tx_id}' has already completed.",
                    why_holocube_stopped="Terminal transactions cannot be re-executed or recovered repeatedly.",
                    risk_if_ignored="Re-running recovery could overwrite newer work.",
                    action_required="Start a new transaction if new changes are needed.",
                ),
            )
        raise HolocubeError(
            error_code="SIRRP_TX_NOT_FOUND",
            message=f"Active SIRRP journal not found for '{tx_id}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"No active SIRRP journal exists for '{tx_id}'.",
                why_holocube_stopped="Cannot operate on a missing transaction journal.",
                risk_if_ignored="None.",
                action_required="Run `holocube sirrp status` to see existing transactions.",
            ),
        )

    doc = load_file_strict(jpath)
    schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="SIRRP_JOURNAL_CORRUPT",
            message=f"Journal '{tx_id}' failed schema validation: {errs}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Journal '{tx_id}' is corrupted or schema-invalid.",
                why_holocube_stopped="Corrupted journals cannot be trusted.",
                risk_if_ignored="Unsafe recovery actions.",
                action_required="Run `holocube recover inspect` to quarantine and recover.",
            ),
        )
    return jpath, doc, dirs


def _find_orphaned_temps(project_dir: Path) -> list[Path]:
    found: list[Path] = []
    skip = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    for dp, dns, fns in os.walk(project_dir):
        dns[:] = [d for d in dns if d not in skip]
        for fn in fns:
            if fn.startswith(".hc_tmp_"):
                found.append(Path(dp) / fn)
    return sorted(found)


def _history_has_tx(history_path: Path, tx_id: str) -> bool:
    if not history_path.is_file():
        return False
    for line in history_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            obj = loads_strict(line)
            if isinstance(obj, dict) and obj.get("tx_id") == tx_id:
                return True
        except Exception:
            continue
    return False


def archive_terminal_journal(
    *,
    pdir: Path,
    holocube_home: Path,
    jpath: Path,
    doc: dict[str, Any],
    terminal_state: str,
    ledger_event_type: str,
    ledger_summary: str,
) -> Path:
    """5-Step Crash-Safe Archival (D-13, D-21)."""
    dirs = runtime_dirs(pdir)
    tx_id = doc["tx_id"]

    # Step 1: Write ARCHIVING_TERMINAL to active journal
    doc["state"] = "ARCHIVING_TERMINAL"
    _write_journal(jpath, doc, dirs["journals"])

    # Step 2: Write final terminal state to journals/completed/<tx_id>.sirrp.json
    completed_path = dirs["completed"] / f"{tx_id}.sirrp.json"
    final_doc = dict(doc)
    final_doc["state"] = terminal_state
    _write_journal(completed_path, final_doc, dirs["completed"])

    # Step 3: Idempotently append to journal-history.jsonl
    hist_path = dirs["journals"] / "journal-history.jsonl"
    if not _history_has_tx(hist_path, tx_id):
        _append_jsonl_fsync(
            hist_path,
            {
                "tx_id": tx_id,
                "project_id": doc["project_id"],
                "version_id": doc["version_id"],
                "operation_class": doc["operation_class"],
                "terminal_state": terminal_state,
                "archived_path": str(completed_path),
                "completed_utc": utc_now_iso(),
            },
        )

    # Step 4: Idempotently append to Zone 3 Umbrella Ledger
    zones = ensure_global_zones(holocube_home)
    meta = load_file_strict(pdir / ".holocube" / "project.json")
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=doc["version_id"],
                actor_department=doc["owning_department"] if doc["owning_department"] in {"system", "ceo", "planning", "resourcing", "design", "development", "qa", "deployment", "maintenance", "marketing", "secops", "todd", "arbitration"} else "system",
                event_type=ledger_event_type,
                summary=ledger_summary,
                payload={"tx_id": tx_id, "terminal_state": terminal_state},
                event_id=f"ev_sirrp_{tx_id}_{terminal_state.lower()}",
                project_dir=pdir,
            )
        except HolocubeError as exc:
            if exc.error_code != "IMPORTED_SNAPSHOT_READONLY_LOCKED":
                raise

    # Step 5: Remove active journal file
    jpath.unlink(missing_ok=True)
    return completed_path


def sirrp_begin(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    dept: str,
    op_class: str,
    summary: str,
    steps: list[str],
    idempotency: str = "retry_with_key",
    tx_id: str | None = None,
    snapshot_id: str | None = None,
    waive_external_backup: bool = False,
    waiver_reason: str | None = None,
) -> tuple[dict[str, Any], str]:
    pdir, meta = load_project_identity(project_dir)
    dirs = runtime_dirs(pdir)
    chosen_tx = validate_tx_id(tx_id) if tx_id else f"tx_{uuid.uuid4().hex[:12]}"

    # Idempotent retry check if exact tx_id already exists
    existing_active = dirs["journals"] / f"{chosen_tx}.sirrp.json"
    if existing_active.is_file():
        ex_doc = load_file_strict(existing_active)
        if ex_doc.get("state") == "CHECKPOINTED":
            cert = "WAIVED_BY_CEO_DISCLOSED" if ex_doc["safeguard_status"]["external_backup_waived_by_ceo"] else "NOT_APPLICABLE"
            return {"deduplicated": True, "journal": ex_doc}, cert

    # Block if any other active/interrupted/quarantined journal or partial stash exists
    for search_dir in (dirs["journals"], dirs["quarantined"]):
        for fp in sorted(search_dir.glob("*.json")):
            if fp.name == f"{chosen_tx}.sirrp.json":
                continue
            try:
                other = load_file_strict(fp)
                st = other.get("state", "UNKNOWN")
            except Exception:
                st = "CORRUPT"
            if st in BLOCKING_JOURNAL_STATES or st in {"CORRUPT", "UNKNOWN"}:
                raise HolocubeError(
                    error_code="ACTIVE_OR_QUARANTINED_SIRRP_EXISTS",
                    message=f"Cannot start new transaction while '{fp.name}' is in state '{st}'.",
                    exit_code=EXIT_PRECONDITION_BLOCKED,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened=f"An unresolved or quarantined SIRRP journal ('{fp.name}', state={st}) already exists.",
                        why_holocube_stopped="Starting a new risky operation over an unresolved crash risks compounding data loss.",
                        risk_if_ignored="Pre-op baselines could overwrite or mask earlier recovery states.",
                        action_required="Run `holocube sirrp reconcile` or `holocube recover inspect` first.",
                    ),
                )

    for prep in dirs["stash"].glob("*/.stash-prep-manifest.json"):
        raise HolocubeError(
            error_code="PARTIAL_STASH_RESIDUE_EXISTS",
            message=f"Incomplete stash preparation residue found at {prep}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="A previous pre-operation stash was interrupted mid-copy.",
                why_holocube_stopped="Must reconcile incomplete crash residue before starting new work.",
                risk_if_ignored="Partial stash data could be misread.",
                action_required="Run `holocube sirrp reconcile` first.",
            ),
        )

    if not steps:
        raise HolocubeError(
            error_code="MISSING_SIRRP_STEPS",
            message="At least one --step <step_id>:<true|false> is required.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="No operation steps were declared for sirrp begin.",
                why_holocube_stopped="SIRRP requires explicit step tracking.",
                risk_if_ignored="Progress cannot be reconciled on interruption.",
                action_required="Pass `--step step_name:true` (or `:false`).",
            ),
        )

    parsed_steps: list[tuple[str, bool]] = []
    for raw_s in steps:
        if ":" in raw_s:
            sid, flag = raw_s.split(":", 1)
            is_idem = flag.strip().lower() in {"true", "1", "yes"}
        else:
            sid, is_idem = raw_s, False
        parsed_steps.append((sid.strip(), is_idem))

    # Resolve external backup safeguard
    ext_snap_id: str | None = None
    waiver_note = "Zone 4 external backup verified."
    if waive_external_backup:
        if not waiver_reason or not waiver_reason.strip():
            raise HolocubeError(
                error_code="WAIVER_REASON_REQUIRED",
                message="--waiver-reason is mandatory when --waive-external-backup is specified.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="External backup waiver was requested without a reason.",
                    why_holocube_stopped="Gate 7 requires documented justification for any external backup waiver.",
                    risk_if_ignored="Undocumented risk acceptance.",
                    action_required="Provide `--waiver-reason \"...\"`.",
                ),
            )
        waiver_note = f"CEO waived external Zone 4 backup: {waiver_reason.strip()}"
    elif snapshot_id:
        verify_backup(project_dir=pdir, holocube_home=holocube_home, snapshot_id=snapshot_id)
        ext_snap_id = snapshot_id
    else:
        bak = create_backup(
            project_dir=pdir,
            holocube_home=holocube_home,
            trigger="pre_destructive",
            pin=True,
            idempotency_key=f"sirrp_{chosen_tx}",
        )
        ext_snap_id = bak["snapshot_id"]

    jpath = dirs["journals"] / f"{chosen_tx}.sirrp.json"
    now = utc_now_iso()
    pre_hash = compute_workspace_tree_sha256(pdir)
    doc: dict[str, Any] = {
        "sirrp_schema": "1.1",
        "tx_id": chosen_tx,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "owning_department": dept,
        "operation_class": op_class,
        "classification_source": "cli_detected",
        "idempotency": idempotency,
        "state": "PREPARING",
        "journal_durability": {
            "local_journal_fsynced": True,
            "parent_dir_fsynced": os.name != "nt",
            "filesystem_note": (
                "Windows NTFS file fsync applied; parent directory entry fsync unavailable natively on NTFS."
                if os.name == "nt"
                else "POSIX file and parent directory fsync applied."
            ),
        },
        "safeguard_status": {
            "external_backup_snapshot_id": ext_snap_id,
            "external_backup_waived_by_ceo": bool(waive_external_backup),
            "waiver_scope_note": waiver_note,
        },
        "next_session_brief": {
            "what_was_attempted": summary,
            "what_to_inspect_first": [str(jpath)],
            "safe_actions": ["Run `holocube recover inspect` before mutating files."],
            "prohibited_actions": ["Do not delete runtime/stash or bypass verification."],
        },
        "pre_op_baseline": {
            "git_head": detect_git_head(pdir),
            "clean_tracked_tree_sha256": pre_hash,
            "pre_existing_dirty_state": {
                "has_uncommitted_work": False,
                "stash_archive_path": None,
                "dirty_manifest_sha256": None,
            },
        },
        "steps": [
            {
                "idx": idx + 1,
                "id": sid,
                "idempotent": is_idem,
                "phase": "INTENT_RECORDED",
                "intent_utc": now,
                "started_utc": None,
                "completed_utc": None,
                "verified_utc": None,
            }
            for idx, (sid, is_idem) in enumerate(parsed_steps)
        ],
        "verification_evidence": None,
    }
    # Step A: write PREPARING journal first
    _write_journal(jpath, doc, dirs["journals"])
    # Step B: capture full Class S1 pre-op baseline & dirty-worktree stash
    dirty_state = stash_dirty_worktree(pdir, chosen_tx)
    doc["pre_op_baseline"]["pre_existing_dirty_state"] = dirty_state
    doc["state"] = "CHECKPOINTED"
    _write_journal(jpath, doc, dirs["journals"])

    cert_status = "WAIVED_BY_CEO_DISCLOSED" if waive_external_backup else "NOT_APPLICABLE"
    return {"deduplicated": False, "tx_id": chosen_tx, "journal_path": str(jpath), "journal": doc}, cert_status


def sirrp_step(
    *,
    project_dir: str | Path,
    tx_id: str,
    step_id: str,
    phase: str,
    irreversible_effects: list[str] | None = None,
) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    jpath, doc, dirs = _load_active_journal(pdir, tx_id)
    if doc["state"] not in {"CHECKPOINTED", "IN_FLIGHT"}:
        raise HolocubeError(
            error_code="INVALID_SIRRP_STATE_FOR_STEP",
            message=f"Cannot advance step while journal is in state '{doc['state']}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to update step '{step_id}' while transaction '{tx_id}' is '{doc['state']}'.",
                why_holocube_stopped="Steps can only progress from CHECKPOINTED or IN_FLIGHT.",
                risk_if_ignored="State machine corruption.",
                action_required="Resume or inspect the transaction first.",
            ),
        )

    target = next((s for s in doc["steps"] if s["id"] == step_id), None)
    if target is None:
        raise HolocubeError(
            error_code="UNKNOWN_SIRRP_STEP",
            message=f"Step {step_id!r} not declared in transaction '{tx_id}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Step '{step_id}' does not exist in '{tx_id}'.",
                why_holocube_stopped="Undeclared steps cannot be recorded.",
                risk_if_ignored="Untracked mutations.",
                action_required="Use a step ID declared in `sirrp begin`.",
            ),
        )

    cur_order = STEP_PHASE_ORDER[target["phase"]]
    new_order = STEP_PHASE_ORDER[phase]
    if new_order < cur_order:
        raise HolocubeError(
            error_code="INVALID_STEP_PHASE_REGRESSION",
            message=f"Cannot move step '{step_id}' backwards from {target['phase']} to {phase}.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"Step '{step_id}' tried to regress from {target['phase']} to {phase}.",
                why_holocube_stopped="SIRRP step phases are strictly monotonic.",
                risk_if_ignored="Execution timeline corruption.",
                action_required="Advance to the next phase or inspect recovery state.",
            ),
        )

    now = utc_now_iso()
    target["phase"] = phase
    if new_order >= 2 and target["started_utc"] is None:
        target["started_utc"] = now
    if new_order >= 3 and target["completed_utc"] is None:
        target["completed_utc"] = now
    if new_order == 4 and target["verified_utc"] is None:
        target["verified_utc"] = now

    if irreversible_effects:
        existing_eff = list(doc.get("irreversible_side_effects", []))
        for eff in irreversible_effects:
            if eff not in existing_eff:
                existing_eff.append(eff)
        doc["irreversible_side_effects"] = existing_eff

    doc["state"] = "IN_FLIGHT"
    _write_journal(jpath, doc, dirs["journals"])
    return {"tx_id": tx_id, "step_id": step_id, "phase": phase, "state": doc["state"]}


def sirrp_monitor(
    *,
    project_dir: str | Path,
    used_tokens: int | None = None,
    max_tokens: int | None = None,
    elapsed_sec: float | None = None,
    max_sec: float | None = None,
) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    dirs = runtime_dirs(pdir)

    active: list[dict[str, Any]] = []
    quarantined: list[str] = [p.name for p in sorted(dirs["quarantined"].glob("*.json"))]
    for fp in sorted(dirs["journals"].glob("*.json")):
        try:
            d = load_file_strict(fp)
            live_hash = compute_workspace_tree_sha256(pdir)
            active.append(
                {
                    "tx_id": d.get("tx_id"),
                    "state": d.get("state"),
                    "workspace_drifted_from_baseline": live_hash != d.get("pre_op_baseline", {}).get("clean_tracked_tree_sha256"),
                }
            )
        except Exception:
            active.append({"file": fp.name, "state": "CORRUPT"})

    orphaned_tmp = [str(p.relative_to(pdir)) for p in _find_orphaned_temps(pdir)]
    token_pct = (100.0 * used_tokens / max_tokens) if (used_tokens is not None and max_tokens and max_tokens > 0) else None
    time_pct = (100.0 * elapsed_sec / max_sec) if (elapsed_sec is not None and max_sec and max_sec > 0) else None

    recommendation = "NOMINAL_CONTINUE"
    if quarantined or any(a.get("state") in {"INTERRUPTED_NEEDS_RECONCILIATION", "CORRUPT"} for a in active):
        recommendation = "RECONCILE_OR_RECOVER_BEFORE_PROCEEDING"
    elif (token_pct is not None and token_pct >= 90.0) or (time_pct is not None and time_pct >= 90.0):
        recommendation = "CRITICAL_SAFE_STOP_NOW"
    elif (token_pct is not None and token_pct >= 75.0) or (time_pct is not None and time_pct >= 75.0):
        recommendation = "WARN_PREPARE_SAFE_STOP"

    return {
        "recommendation": recommendation,
        "token_utilization_pct": round(token_pct, 2) if token_pct is not None else None,
        "time_utilization_pct": round(time_pct, 2) if time_pct is not None else None,
        "active_journals": active,
        "quarantined_journals": quarantined,
        "orphaned_temp_files": orphaned_tmp,
    }


def sirrp_safe_stop(*, project_dir: str | Path, holocube_home: Path, tx_id: str, reason: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    jpath, doc, dirs = _load_active_journal(pdir, tx_id)
    if doc["state"] not in {"CHECKPOINTED", "IN_FLIGHT"}:
        raise HolocubeError(
            error_code="INVALID_STATE_FOR_SAFE_STOP",
            message=f"Cannot safe-stop transaction '{tx_id}' from state '{doc['state']}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Cannot safe-stop '{tx_id}' because it is '{doc['state']}'.",
                why_holocube_stopped="Safe-stop applies only to CHECKPOINTED or IN_FLIGHT transactions.",
                risk_if_ignored="State confusion.",
                action_required="Inspect status with `holocube sirrp status`.",
            ),
        )

    doc["state"] = "SAFE_STOPPING"
    _write_journal(jpath, doc, dirs["journals"])

    mid_flight = [
        s["id"]
        for s in doc["steps"]
        if s["phase"] in {"EXECUTION_CONFIRMED_STARTED", "EXECUTION_COMPLETED"}
    ]
    next_state = "INTERRUPTED_NEEDS_RECONCILIATION" if mid_flight else "PAUSED_AT_SAFE_BOUNDARY"

    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=doc["version_id"],
                actor_department="system",
                event_type="SIRRP_TX_PAUSED",
                summary=f"SIRRP '{tx_id}' stopped -> {next_state} ({reason}).",
                payload={"tx_id": tx_id, "state": next_state},
                project_dir=pdir,
            )
        except HolocubeError:
            pass

    live_hash = compute_workspace_tree_sha256(pdir)
    doc["state"] = next_state
    if mid_flight:
        doc["next_session_brief"]["what_was_attempted"] = f"Safe-stop requested during mid-flight step(s) {mid_flight}: {reason}"
        doc["next_session_brief"]["safe_actions"] = [
            f"Run `holocube recover inspect` for '{tx_id}'.",
            "Decide between `recover rollback` or `recover forward`.",
        ]
    else:
        doc["next_session_brief"]["what_was_attempted"] = f"Paused cleanly at step boundary ({live_hash[:12]}): {reason}"
        doc["next_session_brief"]["what_to_inspect_first"] = [
            str(jpath),
            f"boundary_sha256:{live_hash}",
        ]
    _write_journal(jpath, doc, dirs["journals"])

    return {
        "tx_id": tx_id,
        "state": doc["state"],
        "boundary_workspace_tree_sha256": live_hash,
        "mid_flight_steps": mid_flight,
    }


def sirrp_resume(*, project_dir: str | Path, tx_id: str) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    jpath, doc, dirs = _load_active_journal(pdir, tx_id)
    if doc["state"] != "PAUSED_AT_SAFE_BOUNDARY":
        raise HolocubeError(
            error_code="CANNOT_RESUME_NON_PAUSED_TX",
            message=f"Transaction '{tx_id}' is in state '{doc['state']}', not PAUSED_AT_SAFE_BOUNDARY.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Cannot resume '{tx_id}' because it was not paused at a clean boundary.",
                why_holocube_stopped="Resuming an interrupted or mid-step transaction blindly risks corruption.",
                risk_if_ignored="Silent divergence between recorded steps and workspace files.",
                action_required="Run `holocube recover inspect` to reconcile.",
            ),
        )

    expected_hash = None
    for item in doc["next_session_brief"]["what_to_inspect_first"]:
        if isinstance(item, str) and item.startswith("boundary_sha256:"):
            expected_hash = item.split(":", 1)[1]
    live_hash = compute_workspace_tree_sha256(pdir)
    if expected_hash and live_hash != expected_hash:
        raise HolocubeError(
            error_code="SAFE_BOUNDARY_DRIFT_DETECTED",
            message=f"Workspace modified while paused (expected {expected_hash[:12]}, live {live_hash[:12]}).",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Project files changed on disk while the transaction was paused.",
                why_holocube_stopped="Holocube refuses to blindly resume after unrecorded workspace edits.",
                risk_if_ignored="External edits could be overwritten or break assumptions.",
                action_required="Run `holocube recover inspect` to reconcile workspace drift before continuing.",
            ),
        )

    doc["state"] = "IN_FLIGHT"
    _write_journal(jpath, doc, dirs["journals"])
    return {"tx_id": tx_id, "state": "IN_FLIGHT", "verified_boundary_sha256": live_hash}


def sirrp_abort(*, project_dir: str | Path, holocube_home: Path, tx_id: str) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    jpath, doc, _dirs = _load_active_journal(pdir, tx_id)
    if doc["state"] not in {"PREPARING", "CHECKPOINTED"}:
        raise HolocubeError(
            error_code="ABORT_PRE_EXEC_ONLY",
            message=f"Cannot abort '{tx_id}' in state '{doc['state']}'; use `recover rollback`.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Transaction '{tx_id}' has already entered execution ({doc['state']}).",
                why_holocube_stopped="`sirrp abort` is only for pre-execution transactions.",
                risk_if_ignored="In-flight changes would be left unrolled.",
                action_required="Use `holocube recover rollback` instead.",
            ),
        )

    live_hash = compute_workspace_tree_sha256(pdir)
    base_hash = doc["pre_op_baseline"]["clean_tracked_tree_sha256"]
    if live_hash != base_hash:
        raise HolocubeError(
            error_code="ABORT_BASELINE_DRIFT",
            message="Workspace files changed since checkpoint; cannot claim clean ABORTED_PRE_EXEC.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="Workspace files changed after the pre-execution checkpoint.",
                why_holocube_stopped="Holocube refuses to mark a mutated workspace as ABORTED_PRE_EXEC.",
                risk_if_ignored="Silent unrecorded file modifications.",
                action_required="Run `holocube recover inspect` or `holocube recover rollback`.",
            ),
        )

    archived = archive_terminal_journal(
        pdir=pdir,
        holocube_home=holocube_home,
        jpath=jpath,
        doc=doc,
        terminal_state="ABORTED_PRE_EXEC",
        ledger_event_type="SIRRP_TX_ABORTED",
        ledger_summary=f"Aborted pre-execution SIRRP '{tx_id}' with clean baseline verified.",
    )
    return {"tx_id": tx_id, "terminal_state": "ABORTED_PRE_EXEC", "archived_path": str(archived)}


def sirrp_end(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    tx_id: str,
    verify_cmd: str | None = None,
) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    jpath, doc, dirs = _load_active_journal(pdir, tx_id)

    incomplete = [s["id"] for s in doc["steps"] if s["phase"] != "COMPLETION_VERIFIED"]
    if incomplete:
        raise HolocubeError(
            error_code="INCOMPLETE_SIRRP_STEPS",
            message=f"Cannot complete '{tx_id}'; incomplete step(s): {incomplete}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Steps {incomplete} have not reached COMPLETION_VERIFIED.",
                why_holocube_stopped="Holocube never certifies an operation with unverified steps.",
                risk_if_ignored="Partial changes could be marked complete.",
                action_required="Complete and verify all steps or run `recover rollback`.",
            ),
        )

    doc["state"] = "VERIFYING_COMPLETION"
    _write_journal(jpath, doc, dirs["journals"])

    checks: list[dict[str, Any]] = []
    if verify_cmd and verify_cmd.strip():
        proc = subprocess.run(verify_cmd, cwd=str(pdir), shell=True, capture_output=True, text=True, timeout=60)
        checks.append(
            {
                "command": verify_cmd,
                "exit_code": proc.returncode,
                "summary": f"exit={proc.returncode}",
            }
        )
        if proc.returncode != 0:
            doc["state"] = "INTERRUPTED_NEEDS_RECONCILIATION"
            _write_journal(jpath, doc, dirs["journals"])
            raise HolocubeError(
                error_code="SIRRP_COMPLETION_VERIFY_FAILED",
                message=f"Completion check `{verify_cmd}` exited {proc.returncode}; transitioned to INTERRUPTED_NEEDS_RECONCILIATION.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Final verification command failed (exit {proc.returncode}).",
                    why_holocube_stopped="Holocube refuses to mark a transaction COMPLETED_VERIFIED when verification fails.",
                    risk_if_ignored="Broken code could be treated as healthy.",
                    action_required="Run `holocube recover inspect` to roll back or fix and recover forward.",
                ),
            )
    else:
        checks.append({"command": "sirrp end (structural)", "exit_code": 0, "summary": "All steps COMPLETION_VERIFIED"})

    doc["verification_evidence"] = {
        "verified_utc": utc_now_iso(),
        "workspace_tree_sha256": compute_workspace_tree_sha256(pdir),
        "checks_executed": checks,
    }
    archived = archive_terminal_journal(
        pdir=pdir,
        holocube_home=holocube_home,
        jpath=jpath,
        doc=doc,
        terminal_state="COMPLETED_VERIFIED",
        ledger_event_type="SIRRP_TX_COMPLETED",
        ledger_summary=f"Completed & verified SIRRP '{tx_id}'.",
    )
    return {"tx_id": tx_id, "terminal_state": "COMPLETED_VERIFIED", "archived_path": str(archived)}


def sirrp_reconcile(*, project_dir: str | Path, holocube_home: Path) -> dict[str, Any]:
    """Startup & post-crash reconciler: quarantines orphaned temps, partial stashes, corrupt journals, and finishes ARCHIVING_TERMINAL."""
    pdir, meta = load_project_identity(project_dir)
    dirs = runtime_dirs(pdir)
    recon_id = f"recon_{uuid.uuid4().hex[:8]}"
    forensics_root = dirs["forensics"] / recon_id

    quarantined_temps: list[str] = []
    for tmp in _find_orphaned_temps(pdir):
        rel = tmp.relative_to(pdir).as_posix()
        dst = forensics_root / "orphaned-tmp" / rel
        safe_write_bytes(dst, tmp.read_bytes(), [forensics_root])
        tmp.unlink(missing_ok=True)
        quarantined_temps.append(rel)

    # Window 1: partial stash copy crash
    reconciled_partial_stashes: list[str] = []
    for prep in sorted(dirs["stash"].glob("*/.stash-prep-manifest.json")):
        stash_tx_dir = prep.parent
        tx_id = stash_tx_dir.name
        dst_f = forensics_root / "partial-stash" / tx_id
        dst_f.mkdir(parents=True, exist_ok=True)
        for item in stash_tx_dir.rglob("*"):
            if item.is_file():
                safe_write_bytes(dst_f / item.relative_to(stash_tx_dir), item.read_bytes(), [forensics_root])
        rmtree_readonly(stash_tx_dir)
        jpath = dirs["journals"] / f"{tx_id}.sirrp.json"
        if jpath.is_file():
            try:
                jdoc = load_file_strict(jpath)
                if jdoc.get("state") == "PREPARING":
                    archive_terminal_journal(
                        pdir=pdir,
                        holocube_home=holocube_home,
                        jpath=jpath,
                        doc=jdoc,
                        terminal_state="ABORTED_PRE_EXEC",
                        ledger_event_type="SIRRP_TX_ABORTED",
                        ledger_summary=f"Reconciled partial-stash crash for '{tx_id}' -> ABORTED_PRE_EXEC.",
                    )
            except Exception:
                pass
        reconciled_partial_stashes.append(tx_id)

    corrupted_journals: list[str] = []
    completed_archivals: list[str] = []
    interrupted_txs: list[dict[str, Any]] = []
    schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")

    for jpath in sorted(dirs["journals"].glob("*.json")):
        try:
            doc = load_file_strict(jpath)
            errs = validate_against_schema(doc, schema)
            if errs:
                raise ValueError("; ".join(errs))
        except Exception:
            dst_c = forensics_root / "corrupt-journals" / jpath.name
            safe_write_bytes(dst_c, jpath.read_bytes(), [forensics_root])
            corrupted_journals.append(jpath.name)
            continue

        tx_id = doc["tx_id"]
        st = doc["state"]
        if st == "ARCHIVING_TERMINAL":
            # Window 7: finish idempotent archival cleanly
            term = "COMPLETED_VERIFIED"
            if doc.get("irreversible_side_effects"):
                term = "RECOVERED_COMPENSATED_DISCLOSED"
            archive_terminal_journal(
                pdir=pdir,
                holocube_home=holocube_home,
                jpath=jpath,
                doc=doc,
                terminal_state=term,
                ledger_event_type="SIRRP_TX_RECONCILED",
                ledger_summary=f"Finished interrupted terminal archival for '{tx_id}' -> {term}.",
            )
            completed_archivals.append(tx_id)
        elif st in {"ROLLING_BACK", "VERIFYING_ROLLBACK"}:
            doc["state"] = "ROLLBACK_FAILED_QUARANTINED"
            qpath = dirs["quarantined"] / jpath.name
            _write_journal(qpath, doc, dirs["quarantined"])
            jpath.unlink(missing_ok=True)
            interrupted_txs.append({"tx_id": tx_id, "new_state": "ROLLBACK_FAILED_QUARANTINED"})
        elif st in {"RECOVERING_FORWARD", "VERIFYING_RECOVERY"}:
            doc["state"] = "RECOVERY_FAILED_QUARANTINED"
            qpath = dirs["quarantined"] / jpath.name
            _write_journal(qpath, doc, dirs["quarantined"])
            jpath.unlink(missing_ok=True)
            interrupted_txs.append({"tx_id": tx_id, "new_state": "RECOVERY_FAILED_QUARANTINED"})
        elif st in {"PREPARING", "CHECKPOINTED", "IN_FLIGHT", "SAFE_STOPPING", "VERIFYING_COMPLETION"}:
            ambiguous = [
                s["id"]
                for s in doc["steps"]
                if not s["idempotent"] and s["phase"] == "INTENT_RECORDED"
            ]
            doc["state"] = "INTERRUPTED_NEEDS_RECONCILIATION"
            doc["next_session_brief"]["what_to_inspect_first"] = [str(jpath)]
            if ambiguous:
                doc["next_session_brief"]["what_was_attempted"] = (
                    f"{doc['next_session_brief']['what_was_attempted']} "
                    f"[SPAWN_AMBIGUITY: non-idempotent step(s) {ambiguous} crashed at INTENT_RECORDED]"
                )
            _write_journal(jpath, doc, dirs["journals"])
            interrupted_txs.append({"tx_id": tx_id, "new_state": "INTERRUPTED_NEEDS_RECONCILIATION", "ambiguous_steps": ambiguous})

    return {
        "reconcile_id": recon_id,
        "quarantined_orphaned_temps": quarantined_temps,
        "reconciled_partial_stashes": reconciled_partial_stashes,
        "corrupted_journals_preserved": corrupted_journals,
        "completed_interrupted_archivals": completed_archivals,
        "transitioned_transactions": interrupted_txs,
    }


def sirrp_status(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dirs = runtime_dirs(pdir)
    live_hash = compute_workspace_tree_sha256(pdir)
    active: list[dict[str, Any]] = []
    corrupt: list[str] = []
    schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")

    for fp in sorted(dirs["journals"].glob("*.json")):
        try:
            d = load_file_strict(fp)
            if validate_against_schema(d, schema):
                raise ValueError("schema invalid")
            active.append({"tx_id": d["tx_id"], "state": d["state"], "op_class": d["operation_class"]})
        except Exception:
            corrupt.append(fp.name)

    quarantined = [p.name for p in sorted(dirs["quarantined"].glob("*.json"))]
    completed = [p.name for p in sorted(dirs["completed"].glob("*.json"))]
    return {
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "live_workspace_tree_sha256": live_hash,
        "active_or_interrupted": active,
        "corrupted_journals": corrupt,
        "quarantined": quarantined,
        "completed_count": len(completed),
    }
