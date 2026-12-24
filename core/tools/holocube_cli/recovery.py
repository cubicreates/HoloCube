"""Holocube M2 Recovery Engine: reality inspection, evidence-preserving rollback, forward recovery, and checkpoint restore."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .backup import _load_or_init_catalog, _verify_single_snapshot, _walk_check_workspace_links
from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .ledger import append_event, verify_ledger
from .op_journal import (
    clear_readonly_tree,
    compute_workspace_tree_sha256,
    detect_git_head,
    schemas_dir,
    sha256_bytes,
    sha256_file,
    stash_dirty_worktree,
)
from .output import utc_now_iso
from .paths import safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .sirrp import (
    _find_orphaned_temps,
    _write_journal,
    archive_terminal_journal,
    runtime_dirs,
    validate_tx_id,
)
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir, zone4_backup_dir
from .strict_json import load_file_strict


def _git_is_dirty(pdir: Path) -> bool:
    if not (pdir / ".git").exists():
        return False
    try:
        proc = subprocess.run(["git", "-C", str(pdir), "status", "--porcelain"], capture_output=True, text=True, timeout=5)
        return proc.returncode == 0 and bool(proc.stdout.strip())
    except Exception:
        return False


def _verify_stash_integrity(stash_dir: Path) -> tuple[bool, list[str], dict[str, dict[str, Any]]]:
    """Verify every file in stash/<tx_id>/files/ against dirty-manifest.sha256.json."""
    if not stash_dir.is_dir():
        return False, ["Stash directory missing"], {}
    if (stash_dir / ".stash-prep-manifest.json").exists():
        return False, ["Incomplete .stash-prep-manifest.json residue detected"], {}
    man_path = stash_dir / "dirty-manifest.sha256.json"
    if not man_path.is_file():
        return False, ["dirty-manifest.sha256.json missing"], {}
    try:
        man = load_file_strict(man_path)
    except Exception as exc:
        return False, [f"dirty-manifest.sha256.json unreadable: {exc}"], {}

    entries: dict[str, dict[str, Any]] = {}
    errs: list[str] = []
    for fe in man.get("files", []):
        rel = fe["rel_path"]
        fp = stash_dir / "files" / rel
        if not fp.is_file():
            errs.append(f"Missing stashed file: {rel}")
        elif sha256_file(fp) != fe["sha256"]:
            errs.append(f"Corrupt stashed file hash: {rel}")
        else:
            entries[rel] = fe
    return len(errs) == 0, errs, entries


def _list_live_workspace_files(pdir: Path) -> dict[str, str]:
    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    files: dict[str, str] = {}
    for dp, dns, fns in os.walk(pdir):
        dns[:] = sorted(d for d in dns if d not in skip_dirs)
        rel_dir = Path(dp).relative_to(pdir)
        if rel_dir.parts[:2] == (".holocube", "runtime"):
            dns[:] = []
            continue
        for fn in sorted(fns):
            fp = Path(dp) / fn
            if os.path.islink(fp) or fn.startswith(".hc_tmp_"):
                continue
            rel = fp.relative_to(pdir).as_posix()
            files[rel] = sha256_file(fp)
    return files


def _inspect_external_planes(
    *,
    db_sqlite: str | Path | None,
    deployment_state: str | Path | None,
) -> list[str]:
    findings: list[str] = []
    if db_sqlite is not None:
        dbp = Path(db_sqlite)
        if dbp.is_file():
            try:
                conn = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True)
                try:
                    tables = [
                        r[0]
                        for r in conn.execute(
                            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                        ).fetchall()
                    ]
                    if tables:
                        findings.append(f"SQLITE_NON_TRANSACTIONAL_TABLES:{','.join(tables)}")
                    if "schema_migrations" in tables:
                        rows = conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()
                        findings.append(f"SQLITE_MIGRATIONS_APPLIED:{rows[0] if rows else 0}")
                finally:
                    conn.close()
            except Exception as exc:
                findings.append(f"SQLITE_INSPECT_ERROR:{exc}")
        else:
            findings.append(f"SQLITE_DB_MISSING:{dbp}")

    if deployment_state is not None:
        dep_obj = load_file_strict(Path(deployment_state))
        for plane, status in sorted(dep_obj.items()):
            if isinstance(status, str) and status.lower() in {"applied", "live", "active", "deployed", "partially_deployed"}:
                findings.append(f"EXTERNAL_DEPLOYMENT_PLANE_ACTIVE:{plane}={status}")
    return findings


def _find_latest_verified_backup(pdir: Path, meta: dict[str, Any], holocube_home: Path) -> dict[str, Any] | None:
    zones = ensure_global_zones(holocube_home)
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    cat_path = z4 / "backup-catalog.json"
    if not cat_path.is_file():
        return None
    try:
        cat = _load_or_init_catalog(z4, meta["project_id"])
    except Exception:
        return None
    for entry in reversed(cat.get("snapshots", [])):
        try:
            _verify_single_snapshot(z4, entry)
            return {
                "snapshot_id": entry["snapshot_id"],
                "assurance_level": entry["effective_assurance_level"],
                "created_utc": entry["created_utc"],
                "pinned": entry["pinned"],
            }
        except Exception:
            continue
    return None


def _preserve_forensics(pdir: Path, dirs: dict[str, Path], tag: str, extra_journal: Path | None = None) -> Path:
    fdir = dirs["forensics"] / f"{tag}_{uuid.uuid4().hex[:8]}"
    files_dir = fdir / "workspace"
    files_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(fdir, 0o700)
        except OSError:
            pass
    manifest_entries: list[dict[str, Any]] = []
    live = _list_live_workspace_files(pdir)
    for rel, digest in live.items():
        src = pdir / rel
        safe_write_bytes(files_dir / rel, src.read_bytes(), [fdir])
        manifest_entries.append({"rel_path": rel, "sha256": digest})
    if extra_journal and extra_journal.is_file():
        safe_write_bytes(fdir / "journal_snapshot.json", extra_journal.read_bytes(), [fdir])
    safe_write_bytes(
        fdir / "forensics-manifest.sha256.json",
        (json.dumps({"created_utc": utc_now_iso(), "tag": tag, "files": manifest_entries}, indent=2) + "\n").encode("utf-8"),
        [fdir],
    )
    return fdir


def _save_audit_report(dirs: dict[str, Path], report: dict[str, Any]) -> Path:
    schema = load_file_strict(schemas_dir() / "recovery-report.schema.json")
    errs = validate_against_schema(report, schema)
    if errs:
        raise HolocubeError(
            error_code="RECOVERY_REPORT_SCHEMA_INVALID",
            message=f"Recovery report failed schema validation: {errs}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Generated recovery audit report failed schema validation.",
                why_holocube_stopped="Failing closed protects audit integrity.",
                risk_if_ignored="Invalid recovery records.",
                action_required="Report this internal validation error.",
            ),
        )
    out_path = dirs["recovery_audit"] / f"{report['report_kind']}_{utc_now_iso().replace(':', '').replace('-', '').lower()}_{uuid.uuid4().hex[:6]}.json"
    safe_write_bytes(out_path, (json.dumps(report, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [dirs["recovery_audit"]])
    return out_path


def recover_inspect(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    tx_id: str | None = None,
    db_sqlite: str | Path | None = None,
    deployment_state: str | Path | None = None,
    write_audit: bool = True,
) -> dict[str, Any]:
    """Three-way reality inspection across journals, stashes, workspace files, Git, Zone 4 backups, and external planes."""
    pdir, meta = load_project_identity(project_dir)
    if tx_id is not None:
        validate_tx_id(tx_id)
    dirs = runtime_dirs(pdir)
    live_hash = compute_workspace_tree_sha256(pdir)
    git_head = detect_git_head(pdir)
    git_dirty = _git_is_dirty(pdir)
    orphaned_tmp = [str(p.relative_to(pdir)) for p in _find_orphaned_temps(pdir)]
    ext_findings = _inspect_external_planes(db_sqlite=db_sqlite, deployment_state=deployment_state)
    safe_ckpt = _find_latest_verified_backup(pdir, meta, holocube_home)

    schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")
    active_journals: list[dict[str, Any]] = []
    quarantined_journals: list[dict[str, Any]] = []
    corrupted_journals: list[dict[str, Any]] = []
    divergences: list[str] = []

    for fp in sorted(dirs["journals"].glob("*.json")):
        try:
            d = load_file_strict(fp)
            errs = validate_against_schema(d, schema)
            if errs:
                raise ValueError("; ".join(errs))
            if tx_id and d["tx_id"] != tx_id:
                continue
            stash_ok, stash_errs, _ = _verify_stash_integrity(dirs["stash"] / d["tx_id"])
            if not stash_ok and d["state"] != "PREPARING":
                divergences.append(f"{d['tx_id']}:STASH_INVALID:{';'.join(stash_errs)}")
            if d["state"] == "CHECKPOINTED" and live_hash != d["pre_op_baseline"]["clean_tracked_tree_sha256"]:
                divergences.append(f"{d['tx_id']}:JOURNAL_CLAIMS_CHECKPOINTED_BUT_WORKSPACE_DRIFTED")
            ambiguous_steps = [s["id"] for s in d["steps"] if not s["idempotent"] and s["phase"] == "INTENT_RECORDED"]
            if d["state"] in {"INTERRUPTED_NEEDS_RECONCILIATION", "IN_FLIGHT"} and ambiguous_steps:
                divergences.append(f"{d['tx_id']}:SPAWN_AMBIGUITY_INTENT_RECORDED:{','.join(ambiguous_steps)}")
            active_journals.append(
                {
                    "tx_id": d["tx_id"],
                    "state": d["state"],
                    "stash_verified": stash_ok,
                    "irreversible_side_effects": d.get("irreversible_side_effects", []),
                    "ambiguous_steps": ambiguous_steps,
                }
            )
        except Exception as exc:
            corrupted_journals.append({"file": fp.name, "error": str(exc)})

    for fp in sorted(dirs["quarantined"].glob("*.json")):
        try:
            d = load_file_strict(fp)
            quarantined_journals.append({"tx_id": d.get("tx_id", fp.stem), "state": d.get("state", "QUARANTINED")})
        except Exception as exc:
            corrupted_journals.append({"file": f"quarantined/{fp.name}", "error": str(exc)})

    # Determine recoverability_status truthfully
    actions: list[str] = []
    if corrupted_journals or any("STASH_INVALID" in dv for dv in divergences):
        status = "CORRUPTED_STATE_DETECTED"
        actions.append("Preserve forensics and restore from verified Zone 4 checkpoint via `holocube recover restore --clear-quarantine`.")
    elif quarantined_journals:
        status = "UNRECOVERABLE_QUARANTINED"
        actions.append("Inspect runtime/forensics/ and quarantined journals; use `holocube recover restore --clear-quarantine` if restoring from Zone 4 backup.")
    elif not active_journals and not orphaned_tmp:
        status = "CLEAN_NO_RECOVERY_NEEDED"
        actions.append("Workspace and SIRRP runtime are clean.")
    elif any("SPAWN_AMBIGUITY" in dv or "WORKSPACE_DRIFTED" in dv for dv in divergences) or len(active_journals) > 1:
        status = "UNCERTAIN_MANUAL_DECISION_REQUIRED"
        actions.append("Inspect divergences and run `recover rollback --confirm-uncertain` or `recover forward --confirm-uncertain` after manual verification.")
    else:
        target = active_journals[0] if active_journals else None
        if target and (target["irreversible_side_effects"] or ext_findings):
            status = "RECOVERABLE_COMPENSATED"
            actions.append("Run `holocube recover rollback` (will record RECOVERED_COMPENSATED_DISCLOSED for external side effects).")
        elif target and target["stash_verified"]:
            status = "RECOVERABLE_EXACT_ROLLBACK"
            actions.append(f"Run `holocube recover rollback --tx-id {target['tx_id']}` for exact verified restoration.")
        elif safe_ckpt:
            status = "RECOVERABLE_EXACT_ROLLBACK"
            actions.append(f"Run `holocube recover restore --snapshot-id {safe_ckpt['snapshot_id']}`.")
        else:
            status = "UNRECOVERABLE_QUARANTINED"
            actions.append("No verified local stash or Zone 4 backup checkpoint found.")

    report = {
        "report_schema_version": "1.0",
        "report_kind": "inspection",
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "generated_utc": utc_now_iso(),
        "recoverability_status": status,
        "reality_checks": {
            "workspace_tree_sha256": live_hash,
            "git_head": git_head,
            "git_is_dirty": git_dirty,
            "orphaned_temp_files": orphaned_tmp,
            "active_journals": active_journals,
            "quarantined_journals": quarantined_journals,
            "corrupted_journals": corrupted_journals,
            "journal_reality_divergences": divergences,
            "last_verified_safe_checkpoint": safe_ckpt,
            "external_plane_findings": ext_findings,
        },
        "recommended_actions": actions,
        "forensics_archive_path": None,
        "terminal_sirrp_state": None,
        "verification_evidence": None,
    }
    if write_audit:
        audit_path = _save_audit_report(dirs, report)
        report_out = dict(report)
        report_out["audit_report_path"] = str(audit_path)
        return report_out
    return report


def recover_rollback(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    tx_id: str,
    verify_cmd: str | None = None,
    db_sqlite: str | Path | None = None,
    deployment_state: str | Path | None = None,
    confirm_uncertain: bool = False,
    simulate_fail: bool = False,
) -> dict[str, Any]:
    """Evidence-preserving verified rollback (ROLLED_BACK_EXACT_VERIFIED or RECOVERED_COMPENSATED_DISCLOSED)."""
    pdir, meta = load_project_identity(project_dir)
    _walk_check_workspace_links(pdir)
    validate_tx_id(tx_id)
    dirs = runtime_dirs(pdir)

    # Block repeated recovery on terminal transactions
    if (dirs["completed"] / f"{tx_id}.sirrp.json").is_file():
        raise HolocubeError(
            error_code="TX_ALREADY_TERMINAL",
            message=f"Transaction '{tx_id}' is already terminal in completed/; refusing repeated rollback.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Rollback was requested again for already-finished transaction '{tx_id}'.",
                why_holocube_stopped="Repeated recovery could overwrite newer work with an outdated stash.",
                risk_if_ignored="Silent loss of post-recovery changes.",
                action_required="Inspect `sirrp status` and start a new transaction if needed.",
            ),
        )
    if (dirs["quarantined"] / f"{tx_id}.sirrp.json").is_file():
        raise HolocubeError(
            error_code="QUARANTINED_MANUAL_INTERVENTION_REQUIRED",
            message=f"Transaction '{tx_id}' is already quarantined in journals/quarantined/.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Transaction '{tx_id}' is in quarantine.",
                why_holocube_stopped="Automated rollback cannot re-run on a quarantined failure.",
                risk_if_ignored="Repeated failures could mask root cause.",
                action_required="Inspect forensics or run `holocube recover restore --clear-quarantine`.",
            ),
        )

    jpath = dirs["journals"] / f"{tx_id}.sirrp.json"
    if not jpath.is_file():
        raise HolocubeError(
            error_code="SIRRP_TX_NOT_FOUND",
            message=f"Active/interrupted journal not found for '{tx_id}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"No recoverable journal found for '{tx_id}'.",
                why_holocube_stopped="Cannot roll back without a transaction journal.",
                risk_if_ignored="None.",
                action_required="Run `holocube recover inspect`.",
            ),
        )

    insp = recover_inspect(
        project_dir=pdir,
        holocube_home=holocube_home,
        tx_id=tx_id,
        db_sqlite=db_sqlite,
        deployment_state=deployment_state,
        write_audit=False,
    )
    if insp["recoverability_status"] == "UNCERTAIN_MANUAL_DECISION_REQUIRED" and not confirm_uncertain:
        raise HolocubeError(
            error_code="RECOVERY_UNCERTAIN_CONFIRM_REQUIRED",
            message=f"Recovery state for '{tx_id}' is UNCERTAIN_MANUAL_DECISION_REQUIRED ({insp['reality_checks']['journal_reality_divergences']}).",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Holocube detected ambiguity or divergence for '{tx_id}' and will not auto-delete/overwrite files.",
                why_holocube_stopped="Automatic destructive recovery is forbidden when the state is uncertain.",
                risk_if_ignored="Irreversible work or unrecorded edits could be lost.",
                action_required="Review `recover inspect` output and pass `--confirm-uncertain` if rollback is confirmed.",
            ),
        )

    doc = load_file_strict(jpath)
    # 1. Preserve pre-rollback forensics FIRST
    forensics_dir = _preserve_forensics(pdir, dirs, f"rollback_{tx_id}", extra_journal=jpath)

    def _quarantine(reason: str) -> None:
        doc["state"] = "ROLLBACK_FAILED_QUARANTINED"
        doc["next_session_brief"]["what_was_attempted"] = f"Rollback failed & quarantined: {reason}"
        qpath = dirs["quarantined"] / jpath.name
        _write_journal(qpath, doc, dirs["quarantined"])
        jpath.unlink(missing_ok=True)
        zones = ensure_global_zones(holocube_home)
        z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
        if (z3 / "ledger" / "events.jsonl").exists():
            try:
                append_event(
                    z3,
                    worktree=str(pdir),
                    version_id=doc["version_id"],
                    actor_department="system",
                    event_type="SIRRP_TX_QUARANTINED",
                    summary=f"Rollback failed & quarantined for '{tx_id}': {reason}",
                    payload={"tx_id": tx_id, "forensics_dir": str(forensics_dir)},
                    event_id=f"ev_sirrp_{tx_id}_rb_quarantined",
                    project_dir=pdir,
                )
            except HolocubeError:
                pass

    # 2. Verify Class S1 stash before mutating anything
    stash_dir = dirs["stash"] / tx_id
    stash_ok, stash_errs, stash_entries = _verify_stash_integrity(stash_dir)
    if not stash_ok:
        _quarantine(f"Baseline stash verification failed: {stash_errs}")
        raise HolocubeError(
            error_code="ROLLBACK_FAILED_QUARANTINED",
            message=f"Rollback quarantined because baseline stash failed verification: {stash_errs}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Baseline stash for '{tx_id}' was missing or corrupted.",
                why_holocube_stopped="Restoring from a corrupted stash could destroy the project; transaction quarantined.",
                risk_if_ignored="Workspace remains in its pre-rollback state (forensics preserved).",
                action_required="Restore from a verified Zone 4 backup using `holocube recover restore --clear-quarantine`.",
            ),
        )

    # 3. Rollback files
    doc["state"] = "ROLLING_BACK"
    _write_journal(jpath, doc, dirs["journals"])
    try:
        if simulate_fail:
            raise RuntimeError("Simulated rollback failure injected via --simulate-fail")

        # Remove mid-transaction files not present in baseline (already preserved in forensics_dir!)
        live_now = _list_live_workspace_files(pdir)
        for rel in live_now:
            if rel not in stash_entries:
                target = pdir / rel
                clear_readonly_tree(target)
                target.unlink(missing_ok=True)

        # Restore exact baseline files
        for rel, fe in stash_entries.items():
            src = stash_dir / "files" / rel
            dst = pdir / rel
            if dst.exists():
                clear_readonly_tree(dst)
            safe_write_bytes(dst, src.read_bytes(), [pdir])
            if os.name != "nt" and "mode" in fe:
                try:
                    os.chmod(dst, int(fe["mode"]))
                except OSError:
                    pass

        # 4. Verify rollback
        doc["state"] = "VERIFYING_ROLLBACK"
        _write_journal(jpath, doc, dirs["journals"])

        post_hash = compute_workspace_tree_sha256(pdir)
        expected_hash = doc["pre_op_baseline"]["clean_tracked_tree_sha256"]
        if post_hash != expected_hash:
            raise RuntimeError(f"Post-rollback workspace hash {post_hash[:12]} != baseline {expected_hash[:12]}")

        checks = [{"command": "workspace_tree_sha256 == pre_op_baseline", "exit_code": 0, "summary": f"Matched {expected_hash[:12]}"}]
        if verify_cmd and verify_cmd.strip():
            proc = subprocess.run(verify_cmd, cwd=str(pdir), shell=True, capture_output=True, text=True, timeout=60)
            checks.append({"command": verify_cmd, "exit_code": proc.returncode, "summary": f"exit={proc.returncode}"})
            if proc.returncode != 0:
                raise RuntimeError(f"Post-rollback verify command exited {proc.returncode}")

        # 5. Determine exact vs compensated terminal state
        ext_findings = insp["reality_checks"]["external_plane_findings"]
        all_irrev = list(doc.get("irreversible_side_effects", []))
        for ef in ext_findings:
            if ef not in all_irrev:
                all_irrev.append(ef)
        if all_irrev:
            doc["irreversible_side_effects"] = all_irrev
            terminal_state = "RECOVERED_COMPENSATED_DISCLOSED"
            rec_status = "RECOVERABLE_COMPENSATED"
        else:
            terminal_state = "ROLLED_BACK_EXACT_VERIFIED"
            rec_status = "RECOVERABLE_EXACT_ROLLBACK"

        doc["verification_evidence"] = {
            "verified_utc": utc_now_iso(),
            "workspace_tree_sha256": post_hash,
            "checks_executed": checks,
        }
        completed_path = archive_terminal_journal(
            pdir=pdir,
            holocube_home=holocube_home,
            jpath=jpath,
            doc=doc,
            terminal_state=terminal_state,
            ledger_event_type="SIRRP_TX_ROLLED_BACK",
            ledger_summary=f"Rolled back '{tx_id}' -> {terminal_state}.",
        )
    except Exception as exc:
        _quarantine(str(exc))
        raise HolocubeError(
            error_code="ROLLBACK_FAILED_QUARANTINED",
            message=f"Rollback failed and was quarantined: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Rollback verification failed for '{tx_id}': {exc}",
                why_holocube_stopped="Holocube refuses to claim rollback succeeded without verification; quarantined.",
                risk_if_ignored="Workspace may require manual review or Zone 4 checkpoint restore.",
                action_required="Inspect forensics or run `holocube recover restore --clear-quarantine`.",
            ),
        ) from exc

    audit = {
        "report_schema_version": "1.0",
        "report_kind": "rollback",
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "generated_utc": utc_now_iso(),
        "recoverability_status": rec_status,
        "reality_checks": insp["reality_checks"],
        "recommended_actions": ["Rollback verified and archived."],
        "forensics_archive_path": str(forensics_dir),
        "terminal_sirrp_state": terminal_state,
        "verification_evidence": doc["verification_evidence"],
    }
    audit_path = _save_audit_report(dirs, audit)
    return {
        "tx_id": tx_id,
        "terminal_state": terminal_state,
        "irreversible_side_effects": doc.get("irreversible_side_effects", []),
        "forensics_archive_path": str(forensics_dir),
        "archived_journal_path": str(completed_path),
        "audit_report_path": str(audit_path),
    }


def recover_forward(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    tx_id: str,
    verify_cmd: str,
    confirm_uncertain: bool = False,
    simulate_fail: bool = False,
) -> dict[str, Any]:
    """Preserve forensics and execute verified forward recovery (RECOVERED_FORWARD_VERIFIED or RECOVERY_FAILED_QUARANTINED)."""
    pdir, meta = load_project_identity(project_dir)
    validate_tx_id(tx_id)
    dirs = runtime_dirs(pdir)

    if (dirs["completed"] / f"{tx_id}.sirrp.json").is_file():
        raise HolocubeError(
            error_code="TX_ALREADY_TERMINAL",
            message=f"Transaction '{tx_id}' is already terminal in completed/.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Forward recovery requested on already-terminal '{tx_id}'.",
                why_holocube_stopped="Terminal transactions cannot be re-recovered.",
                risk_if_ignored="Duplicate side effects.",
                action_required="Inspect `sirrp status`.",
            ),
        )
    if (dirs["quarantined"] / f"{tx_id}.sirrp.json").is_file():
        raise HolocubeError(
            error_code="QUARANTINED_MANUAL_INTERVENTION_REQUIRED",
            message=f"Transaction '{tx_id}' is quarantined.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Transaction '{tx_id}' is quarantined.",
                why_holocube_stopped="Quarantined failures require manual review or checkpoint restore.",
                risk_if_ignored="Further damage.",
                action_required="Run `holocube recover restore --clear-quarantine`.",
            ),
        )

    jpath = dirs["journals"] / f"{tx_id}.sirrp.json"
    if not jpath.is_file():
        raise HolocubeError(
            error_code="SIRRP_TX_NOT_FOUND",
            message=f"Active/interrupted journal not found for '{tx_id}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"No journal found for '{tx_id}'.",
                why_holocube_stopped="Cannot forward-recover a missing journal.",
                risk_if_ignored="None.",
                action_required="Run `holocube recover inspect`.",
            ),
        )

    insp = recover_inspect(project_dir=pdir, holocube_home=holocube_home, tx_id=tx_id, write_audit=False)
    if insp["recoverability_status"] == "UNCERTAIN_MANUAL_DECISION_REQUIRED" and not confirm_uncertain:
        raise HolocubeError(
            error_code="RECOVERY_UNCERTAIN_CONFIRM_REQUIRED",
            message=f"Recovery state for '{tx_id}' is UNCERTAIN_MANUAL_DECISION_REQUIRED.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Forward recovery for '{tx_id}' requires explicit confirmation due to uncertainty.",
                why_holocube_stopped="Refusing unconfirmed forward recovery.",
                risk_if_ignored="Partial or unsafe state could be certified.",
                action_required="Verify workspace state and pass `--confirm-uncertain`.",
            ),
        )

    doc = load_file_strict(jpath)
    forensics_dir = _preserve_forensics(pdir, dirs, f"forward_{tx_id}", extra_journal=jpath)
    doc["state"] = "RECOVERING_FORWARD"
    _write_journal(jpath, doc, dirs["journals"])

    try:
        if simulate_fail:
            raise RuntimeError("Simulated forward recovery failure injected via --simulate-fail")

        doc["state"] = "VERIFYING_RECOVERY"
        _write_journal(jpath, doc, dirs["journals"])
        proc = subprocess.run(verify_cmd, cwd=str(pdir), shell=True, capture_output=True, text=True, timeout=60)
        checks = [{"command": verify_cmd, "exit_code": proc.returncode, "summary": f"exit={proc.returncode}"}]
        if proc.returncode != 0:
            raise RuntimeError(f"Forward verification `{verify_cmd}` exited {proc.returncode}")

        now = utc_now_iso()
        for st in doc["steps"]:
            st["phase"] = "COMPLETION_VERIFIED"
            st["started_utc"] = st["started_utc"] or now
            st["completed_utc"] = st["completed_utc"] or now
            st["verified_utc"] = st["verified_utc"] or now

        doc["verification_evidence"] = {
            "verified_utc": now,
            "workspace_tree_sha256": compute_workspace_tree_sha256(pdir),
            "checks_executed": checks,
        }
        completed_path = archive_terminal_journal(
            pdir=pdir,
            holocube_home=holocube_home,
            jpath=jpath,
            doc=doc,
            terminal_state="RECOVERED_FORWARD_VERIFIED",
            ledger_event_type="SIRRP_TX_RECOVERED",
            ledger_summary=f"Forward-recovered and verified '{tx_id}'.",
        )
    except Exception as exc:
        doc["state"] = "RECOVERY_FAILED_QUARANTINED"
        doc["next_session_brief"]["what_was_attempted"] = f"Forward recovery failed & quarantined: {exc}"
        qpath = dirs["quarantined"] / jpath.name
        _write_journal(qpath, doc, dirs["quarantined"])
        jpath.unlink(missing_ok=True)
        zones = ensure_global_zones(holocube_home)
        z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
        if (z3 / "ledger" / "events.jsonl").exists():
            try:
                append_event(
                    z3,
                    worktree=str(pdir),
                    version_id=doc["version_id"],
                    actor_department="system",
                    event_type="SIRRP_TX_QUARANTINED",
                    summary=f"Forward recovery failed & quarantined for '{tx_id}': {exc}",
                    payload={"tx_id": tx_id, "forensics_dir": str(forensics_dir)},
                    event_id=f"ev_sirrp_{tx_id}_fwd_quarantined",
                    project_dir=pdir,
                )
            except HolocubeError:
                pass
        raise HolocubeError(
            error_code="RECOVERY_FAILED_QUARANTINED",
            message=f"Forward recovery failed and was quarantined: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Forward recovery verification failed for '{tx_id}': {exc}",
                why_holocube_stopped="Holocube refuses to claim forward recovery succeeded without passing verification.",
                risk_if_ignored="Broken state could be treated as healthy.",
                action_required="Inspect forensics or restore from a verified Zone 4 backup.",
            ),
        ) from exc

    audit = {
        "report_schema_version": "1.0",
        "report_kind": "forward_recovery",
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "generated_utc": utc_now_iso(),
        "recoverability_status": "RECOVERABLE_FORWARD",
        "reality_checks": insp["reality_checks"],
        "recommended_actions": ["Forward recovery verified and archived."],
        "forensics_archive_path": str(forensics_dir),
        "terminal_sirrp_state": "RECOVERED_FORWARD_VERIFIED",
        "verification_evidence": doc["verification_evidence"],
    }
    audit_path = _save_audit_report(dirs, audit)
    return {
        "tx_id": tx_id,
        "terminal_state": "RECOVERED_FORWARD_VERIFIED",
        "forensics_archive_path": str(forensics_dir),
        "archived_journal_path": str(completed_path),
        "audit_report_path": str(audit_path),
    }


def recover_restore(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    snapshot_id: str | None = None,
    verify_cmd: str | None = None,
    clear_quarantine: bool = False,
) -> dict[str, Any]:
    """Discover latest verified Zone 4 safe checkpoint (or explicit snapshot_id), preserve forensics, restore, and verify."""
    pdir, meta = load_project_identity(project_dir)
    _walk_check_workspace_links(pdir)
    dirs = runtime_dirs(pdir)

    insp = recover_inspect(project_dir=pdir, holocube_home=holocube_home, write_audit=False)
    has_q_or_c = bool(insp["reality_checks"]["quarantined_journals"] or insp["reality_checks"]["corrupted_journals"] or insp["reality_checks"]["active_journals"])
    if has_q_or_c and not clear_quarantine:
        raise HolocubeError(
            error_code="CLEAR_QUARANTINE_REQUIRED",
            message="Active, corrupted, or quarantined journals exist; pass --clear-quarantine to archive them and restore from backup.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Unresolved or quarantined SIRRP journals are present.",
                why_holocube_stopped="Restoring over unresolved journals without explicit confirmation could hide crash forensics.",
                risk_if_ignored="Loss of diagnostic trail.",
                action_required="Pass `--clear-quarantine` to preserve forensics and proceed with checkpoint restore.",
            ),
        )

    chosen_snap = snapshot_id
    if not chosen_snap:
        ckpt = insp["reality_checks"]["last_verified_safe_checkpoint"]
        if not ckpt:
            raise HolocubeError(
                error_code="NO_VERIFIED_CHECKPOINT_FOUND",
                message="No integrity-verified Zone 4 backup snapshot found to restore from.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened="No verified Zone 4 backup checkpoint exists for this project.",
                    why_holocube_stopped="Cannot restore without a verified checkpoint.",
                    risk_if_ignored="Unverified restoration could corrupt data.",
                    action_required="Check Zone 4 backups manually.",
                ),
            )
        chosen_snap = ckpt["snapshot_id"]

    zones = ensure_global_zones(holocube_home)
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    cat = _load_or_init_catalog(z4, meta["project_id"])
    cat_entry = next((s for s in cat["snapshots"] if s["snapshot_id"] == chosen_snap), None)
    if cat_entry is None:
        raise HolocubeError(
            error_code="SNAPSHOT_NOT_FOUND",
            message=f"Snapshot {chosen_snap!r} not found in backup catalog.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Snapshot '{chosen_snap}' is not in Zone 4 backup catalog.",
                why_holocube_stopped="Cannot restore an unknown snapshot.",
                risk_if_ignored="None.",
                action_required="Run `holocube backup list`.",
            ),
        )
    manifest = _verify_single_snapshot(z4, cat_entry)
    snap_dir = z4 / "snapshots" / chosen_snap

    # Preserve full workspace & any active/corrupt/quarantined journals into forensics FIRST
    forensics_dir = _preserve_forensics(pdir, dirs, f"restore_{chosen_snap}")
    for jsrc_dir_name, jsrc_dir in (("active", dirs["journals"]), ("quarantined", dirs["quarantined"])):
        for fp in sorted(jsrc_dir.glob("*.json")):
            safe_write_bytes(forensics_dir / "journals" / jsrc_dir_name / fp.name, fp.read_bytes(), [forensics_dir])
            if clear_quarantine:
                fp.unlink(missing_ok=True)

    restored_count = 0
    for fe in manifest["files"]:
        rel = fe["rel_path"]
        if rel.startswith(".holocube/runtime/"):
            continue
        dst = pdir / rel
        if dst.exists():
            clear_readonly_tree(dst)
        safe_write_bytes(dst, (snap_dir / "files" / rel).read_bytes(), [pdir])
        restored_count += 1

    # Verify restored hashes
    for fe in manifest["files"]:
        rel = fe["rel_path"]
        if rel.startswith(".holocube/runtime/"):
            continue
        dst = pdir / rel
        if not dst.is_file() or sha256_file(dst) != fe["sha256"]:
            raise RuntimeError(f"Post-restore SHA-256 mismatch on {rel}")

    checks = [{"command": f"restore SHA-256 verify ({chosen_snap})", "exit_code": 0, "summary": f"Verified {restored_count} files"}]
    if verify_cmd and verify_cmd.strip():
        proc = subprocess.run(verify_cmd, cwd=str(pdir), shell=True, capture_output=True, text=True, timeout=60)
        checks.append({"command": verify_cmd, "exit_code": proc.returncode, "summary": f"exit={proc.returncode}"})
        if proc.returncode != 0:
            raise HolocubeError(
                error_code="RECOVERY_FAILED_QUARANTINED",
                message=f"Post-restore verify command exited {proc.returncode}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Restored snapshot '{chosen_snap}' failed post-restore verification.",
                    why_holocube_stopped="Holocube refuses to claim restoration succeeded when verification fails.",
                    risk_if_ignored="Broken workspace state.",
                    action_required="Inspect forensics or try an earlier verified snapshot.",
                ),
            )

    audit = {
        "report_schema_version": "1.0",
        "report_kind": "snapshot_restore",
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "generated_utc": utc_now_iso(),
        "recoverability_status": "RECOVERABLE_EXACT_ROLLBACK",
        "reality_checks": insp["reality_checks"],
        "recommended_actions": [f"Restored & verified snapshot '{chosen_snap}' ({restored_count} files)."],
        "forensics_archive_path": str(forensics_dir),
        "terminal_sirrp_state": "RECOVERED_FORWARD_VERIFIED",
        "verification_evidence": {
            "verified_utc": utc_now_iso(),
            "workspace_tree_sha256": compute_workspace_tree_sha256(pdir),
            "checks_executed": checks,
        },
    }
    audit_path = _save_audit_report(dirs, audit)
    return {
        "snapshot_id": chosen_snap,
        "restored_file_count": restored_count,
        "forensics_archive_path": str(forensics_dir),
        "audit_report_path": str(audit_path),
    }
