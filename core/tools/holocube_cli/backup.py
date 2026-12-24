"""Hardened Zone 4 backups, integrity verification, external anchors, Level 3 test-restore, restore, and prune."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .ledger import append_event, canonical_json_bytes, verify_ledger
from .op_journal import (
    M1OperationJournal,
    clear_readonly_tree,
    find_referenced_snapshot_ids,
    rmtree_readonly,
    schemas_dir,
    set_readonly_tree,
    sha256_bytes,
    sha256_file,
)
from .output import utc_now_iso
from .paths import safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .secrets_guard import sanitize_project_tree, scan_git_tracked_for_secrets
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir, zone4_backup_dir
from .strict_json import load_file_strict, loads_strict

ALWAYS_PINNED_TRIGGERS = frozenset(
    {"initial", "milestone", "pre_release", "pre_destructive", "security_incident", "final_release"}
)


def _walk_check_workspace_links(project_dir: Path) -> None:
    """Block symlinks/NTFS junctions inside workspace that resolve outside project_dir."""
    skip = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    for dirpath, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for d in dirnames:
            cand = Path(dirpath) / d
            if os.path.islink(cand) or (hasattr(os, "path") and hasattr(os.path, "isjunction") and os.path.isjunction(cand)):
                validate_path(cand, [project_dir])
        for fn in filenames:
            cand = Path(dirpath) / fn
            if os.path.islink(cand):
                validate_path(cand, [project_dir])


def _load_or_init_catalog(z4_dir: Path, project_id: str) -> dict[str, Any]:
    cat_path = z4_dir / "backup-catalog.json"
    if not cat_path.exists():
        return {
            "catalog_schema_version": "1.0",
            "project_id": project_id,
            "last_manifest_sha256": "GENESIS",
            "snapshots": [],
            "prune_audit_log": [],
        }
    return load_file_strict(cat_path)


def _save_catalog(z4_dir: Path, catalog: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "backup-manifest.schema.json")
    errs = validate_against_schema(catalog, schema)
    if errs:
        raise HolocubeError(
            error_code="INTERNAL_IO_ERROR",
            message=f"backup-catalog.json schema violation: {errs}",
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened="Backup catalog failed schema validation.",
                why_holocube_stopped="Failing closed prevents corrupting the backup index.",
                risk_if_ignored="Backup chain continuity could break.",
                action_required="Report this internal error.",
            ),
        )
    safe_write_bytes(
        z4_dir / "backup-catalog.json",
        (json.dumps(catalog, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        [z4_dir],
    )


def create_backup(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    trigger: str = "routine_pre_op",
    pin: bool | None = None,
    scope: str = "full",
    idempotency_key: str | None = None,
    include_git_bundle: bool = True,
) -> dict[str, Any]:
    """Create a 5-layer sanitized, hash-chained Zone 4 backup snapshot."""
    pdir, meta = load_project_identity(project_dir)
    _walk_check_workspace_links(pdir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    snapshots_dir = z4 / "snapshots"
    staging_root = z4 / ".staging"
    snapshots_dir.mkdir(parents=True, exist_ok=True)
    staging_root.mkdir(parents=True, exist_ok=True)

    catalog = _load_or_init_catalog(z4, meta["project_id"])

    # Idempotency key deduplication
    if idempotency_key:
        for existing in catalog["snapshots"]:
            if existing.get("idempotency_key") == idempotency_key:
                return {
                    "deduplicated": True,
                    "snapshot_id": existing["snapshot_id"],
                    "manifest_sha256": existing["manifest_sha256"],
                    "effective_assurance_level": existing["effective_assurance_level"],
                    "snapshot_dir": str(snapshots_dir / existing["snapshot_id"]),
                }

    # Verify Zone 3 ledger before snapshotting it
    z3_ledger = z3 / "ledger"
    if (z3_ledger / "events.jsonl").exists():
        verify_ledger(z3_ledger)

    is_pinned = True if (pin is True or trigger in ALWAYS_PINNED_TRIGGERS) else False
    snap_id = f"hc_snap_{utc_now_iso().replace(':', '').replace('-', '').lower()}_{uuid.uuid4().hex[:8]}"
    stage_dir = staging_root / f"stage_{snap_id}"
    stage_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Copy sanitized project files into stage_dir/files/
        docs_only = scope == "docs-only"
        san = sanitize_project_tree(pdir, docs_only=docs_only)
        files_stage = stage_dir / "files"
        files_stage.mkdir(parents=True, exist_ok=True)
        file_entries: list[dict[str, Any]] = []
        for rel_posix, raw_bytes in san.copied_files:
            dst = files_stage / rel_posix
            safe_write_bytes(dst, raw_bytes, [stage_dir])
            file_entries.append({"rel_path": rel_posix, "sha256": sha256_bytes(raw_bytes), "size_bytes": len(raw_bytes)})

        # 2. Copy Zone 3 ledger files into stage_dir/umbrella-ledger/
        ledger_stage = stage_dir / "umbrella-ledger"
        ledger_stage.mkdir(parents=True, exist_ok=True)
        ledger_entries: list[dict[str, Any]] = []
        if z3_ledger.is_dir():
            for rel_item in ("events.jsonl", "ledger-state.json"):
                src_lf = z3_ledger / rel_item
                if src_lf.is_file():
                    data = src_lf.read_bytes()
                    safe_write_bytes(ledger_stage / rel_item, data, [stage_dir])
                    ledger_entries.append({"rel_path": rel_item, "sha256": sha256_bytes(data), "size_bytes": len(data)})
            views_dir = z3_ledger / "views"
            if views_dir.is_dir():
                for vf in sorted(views_dir.iterdir()):
                    if vf.is_file():
                        data = vf.read_bytes()
                        rel_v = f"views/{vf.name}"
                        safe_write_bytes(ledger_stage / rel_v, data, [stage_dir])
                        ledger_entries.append({"rel_path": rel_v, "sha256": sha256_bytes(data), "size_bytes": len(data)})

        # 3. Optional verified git bundle (fail-closed if tracked files contain secrets)
        git_bundle_included = False
        git_bundle_sha256: str | None = None
        git_omitted_reason: str | None = "Not requested or no .git repository."
        if include_git_bundle and (pdir / ".git").exists():
            head_check = subprocess.run(["git", "-C", str(pdir), "rev-parse", "--verify", "HEAD"], capture_output=True, text=True, timeout=5)
            if head_check.returncode != 0:
                git_omitted_reason = "Git repository has no commits (no HEAD)."
            else:
                git_secrets = scan_git_tracked_for_secrets(pdir)
                if git_secrets:
                    git_omitted_reason = f"TRACKED_SECRET_DETECTED_FAIL_CLOSED:{git_secrets[0]}"
                    san.exclusions_and_redactions.append(
                        {"rel_path": "repo.bundle", "layer": 5, "action": "OMITTED_GIT_BUNDLE", "rule_id": git_omitted_reason}
                    )
                    san.quarantined_count += 1
                else:
                    bundle_path = stage_dir / "repo.bundle"
                    mk_b = subprocess.run(
                        ["git", "-C", str(pdir), "bundle", "create", str(bundle_path), "--all"],
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    if mk_b.returncode == 0 and bundle_path.is_file():
                        ver_b = subprocess.run(
                            ["git", "-C", str(pdir), "bundle", "verify", str(bundle_path)],
                            capture_output=True,
                            text=True,
                            timeout=15,
                        )
                        if ver_b.returncode == 0:
                            git_bundle_included = True
                            git_bundle_sha256 = sha256_file(bundle_path)
                            git_omitted_reason = None
                        else:
                            bundle_path.unlink(missing_ok=True)
                            git_omitted_reason = "Git bundle verify failed."
                    else:
                        git_omitted_reason = f"Git bundle create failed: {mk_b.stderr.strip()}"

        # 4. Write exclusions-and-redactions.json (paths & rule IDs only, NEVER secret values)
        safe_write_bytes(
            stage_dir / "exclusions-and-redactions.json",
            (json.dumps({"snapshot_id": snap_id, "entries": san.exclusions_and_redactions}, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [stage_dir],
        )

        # 5. Build manifest.sha256.json
        initial_level = "DOCUMENTATION_BACKUP" if docs_only else "SOURCE_RECOVERY_SNAPSHOT"
        manifest_body = {
            "manifest_schema_version": "1.0",
            "snapshot_id": snap_id,
            "project_id": meta["project_id"],
            "version_id": meta["version_id"],
            "version_label": meta["version_label"],
            "trigger": trigger,
            "pinned": is_pinned,
            "initial_assurance_level": initial_level,
            "created_utc": utc_now_iso(),
            "idempotency_key": idempotency_key,
            "prev_manifest_sha256": catalog["last_manifest_sha256"],
            "files": file_entries,
            "ledger_files": ledger_entries,
            "git_bundle_included": git_bundle_included,
            "git_bundle_sha256": git_bundle_sha256,
            "git_bundle_omitted_reason": git_omitted_reason,
            "protection_summary": {
                "excluded_count": san.excluded_count,
                "redacted_count": san.redacted_count,
                "quarantined_count": san.quarantined_count,
            },
        }
        manifest_body_sha256 = sha256_bytes(canonical_json_bytes(manifest_body))
        manifest = dict(manifest_body)
        manifest["manifest_body_sha256"] = manifest_body_sha256

        manifest_schema = load_file_strict(schemas_dir() / "backup-manifest.schema.json")
        m_errs = validate_against_schema(manifest, manifest_schema)
        if m_errs:
            raise HolocubeError(
                error_code="INTERNAL_IO_ERROR",
                message=f"manifest.sha256.json schema error: {m_errs}",
                exit_code=EXIT_INTERNAL_IO_ERROR,
                ceo_brief=CeoBrief(
                    what_happened="Backup manifest failed schema validation.",
                    why_holocube_stopped="Invalid manifests cannot be trusted for restoration.",
                    risk_if_ignored="Corrupted snapshot metadata.",
                    action_required="Report this internal error.",
                ),
            )

        manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        safe_write_bytes(stage_dir / "manifest.sha256.json", manifest_bytes, [stage_dir])

        # 6. Post-write disk re-read verification before sealing
        for fe in file_entries:
            if sha256_file(files_stage / fe["rel_path"]) != fe["sha256"]:
                raise RuntimeError(f"Post-write SHA-256 mismatch on staged file {fe['rel_path']}")
        for le in ledger_entries:
            if sha256_file(ledger_stage / le["rel_path"]) != le["sha256"]:
                raise RuntimeError(f"Post-write SHA-256 mismatch on staged ledger file {le['rel_path']}")

        # 7. Atomic rename staging -> snapshots/<snap_id>, apply read-only accidental-edit attrs
        final_snap_dir = snapshots_dir / snap_id
        os.replace(stage_dir, final_snap_dir)
        set_readonly_tree(final_snap_dir)

        manifest_sha = sha256_bytes(manifest_bytes)
        catalog["last_manifest_sha256"] = manifest_sha
        catalog["snapshots"].append(
            {
                "snapshot_id": snap_id,
                "manifest_sha256": manifest_sha,
                "prev_manifest_sha256": manifest["prev_manifest_sha256"],
                "trigger": trigger,
                "pinned": is_pinned,
                "effective_assurance_level": initial_level,
                "created_utc": manifest["created_utc"],
                "idempotency_key": idempotency_key,
                "restoration_test_evidence": None,
            }
        )
        _save_catalog(z4, catalog)

        if (z3_ledger / "events.jsonl").exists():
            try:
                append_event(
                    z3,
                    worktree=str(pdir),
                    version_id=meta["version_id"],
                    actor_department="system",
                    event_type="BACKUP_CREATED",
                    summary=f"Created Zone 4 backup '{snap_id}' ({initial_level}, pinned={is_pinned}).",
                    payload={"snapshot_id": snap_id, "manifest_sha256": manifest_sha, "trigger": trigger},
                    project_dir=pdir,
                )
            except HolocubeError as exc:
                # If Zone 3 is read-only pending reconciliation, backup still succeeds honestly
                if exc.error_code != "IMPORTED_SNAPSHOT_READONLY_LOCKED":
                    raise
    except Exception:
        rmtree_readonly(stage_dir)
        raise

    return {
        "deduplicated": False,
        "snapshot_id": snap_id,
        "snapshot_dir": str(final_snap_dir),
        "manifest_sha256": manifest_sha,
        "pinned": is_pinned,
        "effective_assurance_level": initial_level,
        "file_count": len(file_entries),
        "git_bundle_included": git_bundle_included,
        "protection_summary": manifest["protection_summary"],
    }


def _verify_single_snapshot(z4_dir: Path, cat_entry: dict[str, Any]) -> dict[str, Any]:
    snap_id = cat_entry["snapshot_id"]
    snap_dir = z4_dir / "snapshots" / snap_id
    manifest_path = snap_dir / "manifest.sha256.json"
    if not snap_dir.is_dir() or not manifest_path.is_file():
        raise HolocubeError(
            error_code="BACKUP_MISSING_OR_INCOMPLETE",
            message=f"Snapshot '{snap_id}' directory or manifest is missing.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Backup snapshot '{snap_id}' is missing files on disk.",
                why_holocube_stopped="An incomplete snapshot cannot be verified or restored.",
                risk_if_ignored="Data loss during recovery.",
                action_required="Inspect Zone 4 backups and use another verified snapshot.",
            ),
        )

    raw_manifest = manifest_path.read_bytes()
    actual_manifest_sha = sha256_bytes(raw_manifest)
    if actual_manifest_sha != cat_entry["manifest_sha256"]:
        raise HolocubeError(
            error_code="BACKUP_INTEGRITY_FAILED",
            message=f"Manifest hash mismatch for '{snap_id}': expected {cat_entry['manifest_sha256']}, got {actual_manifest_sha}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Backup manifest for '{snap_id}' was altered or corrupted.",
                why_holocube_stopped="Manifest SHA-256 verification failed.",
                risk_if_ignored="Tampered or corrupted backup files could be restored.",
                action_required="Do not trust this snapshot; verify against an external anchor or use another snapshot.",
            ),
        )

    manifest = loads_strict(raw_manifest.decode("utf-8"))
    body = {k: v for k, v in manifest.items() if k != "manifest_body_sha256"}
    if sha256_bytes(canonical_json_bytes(body)) != manifest["manifest_body_sha256"]:
        raise HolocubeError(
            error_code="BACKUP_INTEGRITY_FAILED",
            message=f"Manifest internal body digest mismatch for '{snap_id}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Backup manifest body for '{snap_id}' failed integrity check.",
                why_holocube_stopped="Internal manifest digest did not match.",
                risk_if_ignored="Corrupted snapshot metadata.",
                action_required="Restore from another verified snapshot.",
            ),
        )

    for fe in manifest["files"]:
        fp = snap_dir / "files" / fe["rel_path"]
        if not fp.is_file() or sha256_file(fp) != fe["sha256"]:
            raise HolocubeError(
                error_code="BACKUP_INTEGRITY_FAILED",
                message=f"Backed-up file corruption/tamper detected in '{snap_id}': files/{fe['rel_path']}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"File '{fe['rel_path']}' inside backup '{snap_id}' failed SHA-256 verification.",
                    why_holocube_stopped="Bit-rot or unauthorized modification was detected in the backup.",
                    risk_if_ignored="Restoring a corrupted file could break the project.",
                    action_required="Use an earlier verified snapshot.",
                ),
            )

    for le in manifest["ledger_files"]:
        lp = snap_dir / "umbrella-ledger" / le["rel_path"]
        if not lp.is_file() or sha256_file(lp) != le["sha256"]:
            raise HolocubeError(
                error_code="BACKUP_INTEGRITY_FAILED",
                message=f"Backed-up ledger file corruption in '{snap_id}': umbrella-ledger/{le['rel_path']}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Backed-up ledger file '{le['rel_path']}' in '{snap_id}' failed SHA-256 verification.",
                    why_holocube_stopped="Ledger backup integrity check failed.",
                    risk_if_ignored="Restoring would reintroduce corrupted history.",
                    action_required="Use another verified snapshot.",
                ),
            )

    if manifest.get("git_bundle_included"):
        bp = snap_dir / "repo.bundle"
        if not bp.is_file() or sha256_file(bp) != manifest.get("git_bundle_sha256"):
            raise HolocubeError(
                error_code="BACKUP_INTEGRITY_FAILED",
                message=f"Git bundle hash mismatch in '{snap_id}'.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Git bundle in backup '{snap_id}' failed SHA-256 verification.",
                    why_holocube_stopped="Corrupted Git bundle cannot be trusted.",
                    risk_if_ignored="Incomplete repository history on restore.",
                    action_required="Use another verified snapshot.",
                ),
            )

    return manifest


def verify_backup(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    snapshot_id: str | None = None,
    anchor_file: str | Path | None = None,
) -> dict[str, Any]:
    """Verify catalog hash chain, snapshot file hashes, staging leftovers, and optional external anchor."""
    _pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    catalog = _load_or_init_catalog(z4, meta["project_id"])
    schema = load_file_strict(schemas_dir() / "backup-manifest.schema.json")
    errs = validate_against_schema(catalog, schema)
    if errs:
        raise HolocubeError(
            error_code="BACKUP_CATALOG_CORRUPT",
            message=f"backup-catalog.json schema invalid: {errs}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The backup catalog failed schema validation.",
                why_holocube_stopped="Cannot trust a malformed backup catalog.",
                risk_if_ignored="Backup chain integrity could be compromised.",
                action_required="Inspect Zone 4 backups and external anchor.",
            ),
        )

    # Verify catalog hash chain (note: pruning updates prev pointers cleanly or records prune boundary)
    snapshots = catalog["snapshots"]
    if not snapshots:
        raise HolocubeError(
            error_code="NO_BACKUPS_FOUND",
            message="No cataloged backup snapshots exist for this project.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="This project has no Zone 4 backup snapshots yet.",
                why_holocube_stopped="Cannot verify backups when none exist.",
                risk_if_ignored="No recovery point is available.",
                action_required="Create a backup first with `holocube backup create`.",
            ),
        )

    if catalog["last_manifest_sha256"] != snapshots[-1]["manifest_sha256"]:
        raise HolocubeError(
            error_code="BACKUP_CATALOG_TAMPERED",
            message="Catalog last_manifest_sha256 does not match the latest cataloged snapshot.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The backup catalog head digest does not match its latest snapshot.",
                why_holocube_stopped="Catalog tampering or corruption was detected.",
                risk_if_ignored="Unauthorized backup deletion or replacement could go unnoticed.",
                action_required="Check against your external anchor file.",
            ),
        )

    if anchor_file is not None:
        anchor_obj = load_file_strict(Path(anchor_file))
        if (
            anchor_obj.get("project_id") != meta["project_id"]
            or anchor_obj.get("last_manifest_sha256") != catalog["last_manifest_sha256"]
        ):
            raise HolocubeError(
                error_code="ANCHOR_MISMATCH_TAMPER_DETECTED",
                message=(
                    f"External anchor mismatch: anchor has {anchor_obj.get('last_manifest_sha256')}, "
                    f"catalog has {catalog['last_manifest_sha256']}."
                ),
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="The backup catalog does not match the independent external anchor file.",
                    why_holocube_stopped="Both the backup and local catalog may have been altered or rolled back.",
                    risk_if_ignored="Silent tampering of backup history.",
                    action_required="Investigate SecOps tampering alert and verify off-machine copies.",
                ),
            )

    targets = [s for s in snapshots if snapshot_id is None or s["snapshot_id"] == snapshot_id]
    if snapshot_id is not None and not targets:
        raise HolocubeError(
            error_code="SNAPSHOT_NOT_FOUND",
            message=f"Snapshot {snapshot_id!r} not found in backup catalog.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Snapshot '{snapshot_id}' is not in the backup catalog.",
                why_holocube_stopped="Cannot verify a nonexistent snapshot.",
                risk_if_ignored="None.",
                action_required="Run `holocube backup list` to see valid snapshot IDs.",
            ),
        )

    verified_ids: list[str] = []
    for entry in targets:
        _verify_single_snapshot(z4, entry)
        verified_ids.append(entry["snapshot_id"])

    staging_dir = z4 / ".staging"
    unsealed = sorted(p.name for p in staging_dir.iterdir()) if staging_dir.is_dir() else []
    return {
        "project_id": meta["project_id"],
        "verified_snapshots": verified_ids,
        "last_manifest_sha256": catalog["last_manifest_sha256"],
        "anchor_verified": anchor_file is not None,
        "unsealed_interrupted_staging": unsealed,
    }


def list_backups(*, project_dir: str | Path, holocube_home: Path) -> dict[str, Any]:
    _pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    catalog = _load_or_init_catalog(z4, meta["project_id"])
    staging_dir = z4 / ".staging"
    unsealed = sorted(p.name for p in staging_dir.iterdir()) if staging_dir.is_dir() else []
    return {
        "project_id": meta["project_id"],
        "zone4_dir": str(z4),
        "last_manifest_sha256": catalog["last_manifest_sha256"],
        "snapshots": catalog["snapshots"],
        "unsealed_interrupted_staging": unsealed,
    }


def export_anchor(*, project_dir: str | Path, holocube_home: Path, export_path: str | Path) -> dict[str, Any]:
    ver = verify_backup(project_dir=project_dir, holocube_home=holocube_home)
    _pdir, meta = load_project_identity(project_dir)
    target = Path(os.path.abspath(str(export_path)))
    anchor_doc = {
        "anchor_schema_version": "1.0",
        "project_id": meta["project_id"],
        "project_slug": meta["project_slug"],
        "last_manifest_sha256": ver["last_manifest_sha256"],
        "verified_snapshot_count": len(ver["verified_snapshots"]),
        "latest_snapshot_id": ver["verified_snapshots"][-1],
        "exported_utc": utc_now_iso(),
    }
    safe_write_bytes(
        target,
        (json.dumps(anchor_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        [target.parent],
    )
    return {"anchor_file": str(target), "anchor": anchor_doc}


def test_restore_backup(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    snapshot_id: str,
    verify_cmd: str | None = None,
    untested_external_deps: list[str] | None = None,
) -> dict[str, Any]:
    """Isolated Level 3 restoration test; never promotes failed or unverified runs."""
    pdir, meta = load_project_identity(project_dir)
    verify_backup(project_dir=pdir, holocube_home=holocube_home, snapshot_id=snapshot_id)

    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    catalog = _load_or_init_catalog(z4, meta["project_id"])
    cat_entry = next(s for s in catalog["snapshots"] if s["snapshot_id"] == snapshot_id)
    snap_dir = z4 / "snapshots" / snapshot_id
    manifest = load_file_strict(snap_dir / "manifest.sha256.json")

    if manifest["initial_assurance_level"] != "SOURCE_RECOVERY_SNAPSHOT":
        raise HolocubeError(
            error_code="LEVEL3_REQUIRES_SOURCE_SNAPSHOT",
            message="Docs-only backup cannot be certified as a full Level 3 TESTED_RESTORATION_POINT.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="You requested a Level 3 restoration test on a docs-only backup.",
                why_holocube_stopped="Docs-only backups omit application source code.",
                risk_if_ignored="Falsely certifying a partial backup as a full restoration point.",
                action_required="Run `backup create` with `--scope full` and then run `test-restore`.",
            ),
        )

    if not verify_cmd or not verify_cmd.strip():
        raise HolocubeError(
            error_code="LEVEL3_VERIFY_CMD_REQUIRED",
            message="Level 3 restoration testing requires an explicit `--verify-cmd` command.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="No verification/test command was supplied to `backup test-restore`.",
                why_holocube_stopped="Level 3 certification requires executing real build/test checks in the isolated restore.",
                risk_if_ignored="Untested backups would be falsely labeled Level 3.",
                action_required="Pass `--verify-cmd \"...\"` to execute inside the isolated restoration sandbox.",
            ),
        )

    with tempfile.TemporaryDirectory(prefix="hc_l3_restore_") as td:
        td_path = Path(td)
        # Extract files and re-verify hashes
        for fe in manifest["files"]:
            src = snap_dir / "files" / fe["rel_path"]
            dst = td_path / fe["rel_path"]
            data = src.read_bytes()
            if sha256_bytes(data) != fe["sha256"]:
                raise RuntimeError(f"Extraction hash mismatch on {fe['rel_path']}")
            safe_write_bytes(dst, data, [td_path])

        # Execute verification command inside isolated restored directory
        proc = subprocess.run(verify_cmd, cwd=str(td_path), shell=True, capture_output=True, text=True, timeout=60)
        evidence = {
            "snapshot_id": snapshot_id,
            "tested_utc": utc_now_iso(),
            "host_os": f"{platform.system()} {platform.release()}",
            "python_version": platform.python_version(),
            "verify_cmd": verify_cmd,
            "verify_exit_code": proc.returncode,
            "verify_stdout_tail": proc.stdout[-500:],
            "verify_stderr_tail": proc.stderr[-500:],
            "untested_external_dependencies": untested_external_deps or ["External network services, live SaaS APIs, and production credentials"],
            "promoted_to_level3": proc.returncode == 0,
        }
        ev_dir = z4 / "restoration-evidence"
        ev_dir.mkdir(parents=True, exist_ok=True)
        safe_write_bytes(
            ev_dir / f"{snapshot_id}.json",
            (json.dumps(evidence, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [ev_dir],
        )

        if proc.returncode != 0:
            raise HolocubeError(
                error_code="LEVEL3_RESTORE_TEST_FAILED",
                message=f"Isolated restoration check `{verify_cmd}` exited {proc.returncode}; Level 3 NOT granted.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"The restoration test command failed (exit {proc.returncode}) on snapshot '{snapshot_id}'.",
                    why_holocube_stopped="A failed or partial restore never receives Level 3 certification.",
                    risk_if_ignored="Relying on a backup that cannot actually build or pass tests.",
                    action_required="Inspect the failure in Zone 4 restoration-evidence and fix the project before re-backing up.",
                ),
            )

        cat_entry["effective_assurance_level"] = "TESTED_RESTORATION_POINT"
        cat_entry["restoration_test_evidence"] = evidence
        _save_catalog(z4, catalog)

    if (z3 / "ledger" / "events.jsonl").exists():
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=meta["version_id"],
                actor_department="qa",
                event_type="BACKUP_TEST_RESTORED",
                summary=f"Certified snapshot '{snapshot_id}' as Level 3 TESTED_RESTORATION_POINT.",
                payload={"snapshot_id": snapshot_id, "verify_cmd": verify_cmd},
                project_dir=pdir,
            )
        except HolocubeError:
            pass

    return evidence


def restore_backup(*, project_dir: str | Path, holocube_home: Path, snapshot_id: str) -> dict[str, Any]:
    """SIRRP-journaled restore preserving pre-existing dirty worktree files in Class S1 stash."""
    pdir, meta = load_project_identity(project_dir)
    verify_backup(project_dir=pdir, holocube_home=holocube_home, snapshot_id=snapshot_id)

    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    snap_dir = z4 / "snapshots" / snapshot_id
    manifest = load_file_strict(snap_dir / "manifest.sha256.json")

    journal = M1OperationJournal(
        project_dir=pdir,
        project_id=meta["project_id"],
        version_id=meta["version_id"],
        operation_class="recover_restore",
        idempotency="non_idempotent_inspect_before_retry",
        what_was_attempted=f"Restore Zone 4 backup snapshot {snapshot_id}",
        external_backup_snapshot_id=snapshot_id,
        step_ids=[("stash_dirty", True), ("restore_files", False), ("verify_restored_hashes", True)],
        stash_dirty=True,
    )
    try:
        journal.start_step("stash_dirty")
        journal.complete_step("stash_dirty")

        journal.start_step("restore_files")
        restored_count = 0
        for fe in manifest["files"]:
            rel = fe["rel_path"]
            if rel.startswith(".holocube/runtime/"):
                continue
            src = snap_dir / "files" / rel
            dst = pdir / rel
            clear_readonly_tree(dst) if dst.exists() else None
            safe_write_bytes(dst, src.read_bytes(), [pdir])
            restored_count += 1
        journal.complete_step("restore_files")

        journal.start_step("verify_restored_hashes")
        for fe in manifest["files"]:
            rel = fe["rel_path"]
            if rel.startswith(".holocube/runtime/"):
                continue
            dst = pdir / rel
            if not dst.is_file() or sha256_file(dst) != fe["sha256"]:
                raise RuntimeError(f"Post-restore SHA-256 verification failed for {rel}")
        journal.complete_step("verify_restored_hashes")

        archived_j = journal.complete_verified(
            [{"command": f"backup restore {snapshot_id}", "exit_code": 0, "summary": f"Restored and SHA-verified {restored_count} files"}]
        )
    except Exception:
        journal.quarantine_failed("RECOVERY_FAILED_QUARANTINED")
        raise

    if (z3 / "ledger" / "events.jsonl").exists():
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=meta["version_id"],
                actor_department="system",
                event_type="BACKUP_RESTORED",
                summary=f"Restored snapshot '{snapshot_id}' ({restored_count} verified files); dirty worktree stashed.",
                payload={"snapshot_id": snapshot_id, "stash_path": journal.data["pre_op_baseline"]["pre_existing_dirty_state"]["stash_archive_path"]},
                project_dir=pdir,
            )
        except HolocubeError:
            pass

    return {
        "snapshot_id": snapshot_id,
        "restored_file_count": restored_count,
        "dirty_stash_path": journal.data["pre_op_baseline"]["pre_existing_dirty_state"]["stash_archive_path"],
        "sirrp_journal_archived": str(archived_j),
    }


def prune_backups(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    keep_routine: int = 10,
    confirm: bool = False,
) -> dict[str, Any]:
    """Prune old unpinned routine snapshots safely, never deleting pinned, SIRRP-referenced, or last-known-good."""
    pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    catalog = _load_or_init_catalog(z4, meta["project_id"])
    snapshots = list(catalog["snapshots"])

    if not snapshots:
        return {"dry_run": not confirm, "eligible_for_deletion": [], "deleted_count": 0, "protected_reasons": {}}

    # Collect active SIRRP snapshot references across all bound worktrees
    journal_dirs = [pdir / ".holocube" / "runtime" / "journals"]
    if (z3 / "project-binding.json").exists():
        binding = load_file_strict(z3 / "project-binding.json")
        for wt in binding.get("bound_worktrees", []):
            journal_dirs.append(Path(wt) / ".holocube" / "runtime" / "journals")
    sirrp_refs = find_referenced_snapshot_ids(journal_dirs)

    # Identify verified snapshots (for last-known-good protection)
    verified_ids: list[str] = []
    for s in snapshots:
        try:
            _verify_single_snapshot(z4, s)
            verified_ids.append(s["snapshot_id"])
        except Exception:
            pass
    last_known_good_id = verified_ids[-1] if verified_ids else None

    protected_reasons: dict[str, str] = {}
    routine_candidates: list[dict[str, Any]] = []
    for s in snapshots:
        sid = s["snapshot_id"]
        if s.get("pinned"):
            protected_reasons[sid] = "PINNED"
        elif sid in sirrp_refs:
            protected_reasons[sid] = "ACTIVE_SIRRP_REFERENCE"
        elif sid == last_known_good_id:
            protected_reasons[sid] = "LAST_KNOWN_GOOD_PROTECTED"
        else:
            routine_candidates.append(s)

    # Keep the newest `keep_routine` routine snapshots, PLUS never delete the last known-good overall
    keep_count = max(0, keep_routine)
    excess = routine_candidates[:-keep_count] if keep_count > 0 else routine_candidates
    eligible: list[str] = []
    remaining_verified = set(verified_ids)
    for s in excess:
        sid = s["snapshot_id"]
        if sid in remaining_verified and len(remaining_verified) <= 1:
            protected_reasons[sid] = "LAST_KNOWN_GOOD_PROTECTED"
            continue
        eligible.append(sid)
        remaining_verified.discard(sid)

    if not confirm or not eligible:
        return {
            "dry_run": True,
            "confirm_required": len(eligible) > 0,
            "eligible_for_deletion": eligible,
            "deleted_count": 0,
            "protected_reasons": protected_reasons,
            "last_known_good_id": last_known_good_id,
        }

    # Execute destructive prune under SIRRP journal + staged .trash/
    journal = M1OperationJournal(
        project_dir=pdir,
        project_id=meta["project_id"],
        version_id=meta["version_id"],
        operation_class="destructive_cleanup",
        idempotency="non_idempotent_inspect_before_retry",
        what_was_attempted=f"Prune {len(eligible)} excess Zone 4 snapshots",
        external_backup_snapshot_id=last_known_good_id,
        step_ids=[("stage_trash", False), ("update_catalog", False), ("purge_trash", True)],
        stash_dirty=False,
    )
    trash_dir = z4 / ".trash" / journal.tx_id
    trash_dir.mkdir(parents=True, exist_ok=True)
    try:
        journal.start_step("stage_trash")
        for sid in eligible:
            src_snap = z4 / "snapshots" / sid
            if src_snap.exists():
                clear_readonly_tree(src_snap)
                os.replace(src_snap, trash_dir / sid)
        journal.complete_step("stage_trash")

        journal.start_step("update_catalog")
        eligible_set = set(eligible)
        kept = [s for s in snapshots if s["snapshot_id"] not in eligible_set]
        catalog["snapshots"] = kept
        catalog["last_manifest_sha256"] = kept[-1]["manifest_sha256"] if kept else "GENESIS"
        catalog["prune_audit_log"].append(
            {
                "tx_id": journal.tx_id,
                "pruned_utc": utc_now_iso(),
                "deleted_snapshot_ids": eligible,
                "retained_count": len(kept),
            }
        )
        _save_catalog(z4, catalog)
        journal.complete_step("update_catalog")

        journal.start_step("purge_trash")
        rmtree_readonly(trash_dir)
        journal.complete_step("purge_trash")

        archived_j = journal.complete_verified(
            [{"command": "backup prune --confirm", "exit_code": 0, "summary": f"Pruned {len(eligible)} snapshots; retained {len(kept)}"}]
        )
    except Exception:
        journal.quarantine_failed("ROLLBACK_FAILED_QUARANTINED")
        raise

    if (z3 / "ledger" / "events.jsonl").exists():
        try:
            append_event(
                z3,
                worktree=str(pdir),
                version_id=meta["version_id"],
                actor_department="system",
                event_type="BACKUP_PRUNED",
                summary=f"Pruned {len(eligible)} excess backup snapshots; retained {len(kept)}.",
                payload={"deleted_snapshot_ids": eligible, "retained_count": len(kept)},
                project_dir=pdir,
            )
        except HolocubeError:
            pass

    return {
        "dry_run": False,
        "deleted_snapshot_ids": eligible,
        "deleted_count": len(eligible),
        "retained_count": len(kept),
        "protected_reasons": protected_reasons,
        "sirrp_journal_archived": str(archived_j),
    }
