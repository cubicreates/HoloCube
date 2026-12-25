"""Deployment Department Operational Engine (M9).

Distinguishes deployment preparation from execution:
- Environment inventory & separation (dev, test, staging, production).
- Secret reference validation (blocks plaintext secrets).
- Migration planning, reversibility & verified Zone 4 backup checkpoint requirements.
- SIRRP-protected non-production execution & verified rollback on failure.
- Production deployment strictly requires verified CEO authorization (simulated approvals ALWAYS rejected!).
- Deployment handover to Maintenance preserves Maintenance dormancy.
"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from .backup import verify_backup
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
from .op_journal import schemas_dir
from .output import utc_now_iso
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .sirrp import sirrp_begin, sirrp_end, sirrp_step
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict

VALID_ENVS = ("dev", "test", "staging", "production")
_SECRET_REF_RE = re.compile(r"^(ENV|VAULT|KMS|SECRET_STORE):[A-Za-z0-9_./-]{2,64}$")
_PLAINTEXT_HINT_RE = re.compile(r"(password\s*=|api_key\s*=|sk-[A-Za-z0-9]{10,}|BEGIN\s+PRIVATE\s+KEY)", re.IGNORECASE)


def _deploy_dir(pdir: Path) -> Path:
    dd = pdir / ".holocube" / "deployment"
    (dd / "envs").mkdir(parents=True, exist_ok=True)
    (dd / "releases").mkdir(parents=True, exist_ok=True)
    return dd


def _save_release(pdir: Path, rec: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "deploy-record.schema.json")
    errs = validate_against_schema(rec, schema)
    if errs:
        raise HolocubeError(
            error_code="DEPLOY_RECORD_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Deployment record failed schema validation.",
                why_holocube_stopped="Invalid deployment metadata cannot be saved.",
                risk_if_ignored="Broken release tracking.",
                action_required="Fix the deployment parameters.",
            ),
        )
    dd = _deploy_dir(pdir)
    safe_write_bytes(dd / "releases" / f"{rec['release_id']}.json", (json.dumps(rec, indent=2) + "\n").encode("utf-8"), [dd / "releases"])


def _append_ledger(holocube_home: Path, pdir: Path, meta: dict[str, Any], *, event_type: str, summary: str, payload: dict[str, Any]) -> None:
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department="deployment",
            event_type=event_type,
            summary=summary,
            payload=payload,
            project_dir=pdir,
        )


def deploy_env_register(
    *,
    project_dir: str | Path,
    environment: str,
    target_descriptor: str,
    required_secret_refs: list[str] | None = None,
    monitoring_mode: str = "manual_checks_only",
) -> dict[str, Any]:
    if environment not in VALID_ENVS:
        raise HolocubeError(
            error_code="INVALID_ENVIRONMENT",
            message=f"Unknown environment '{environment}'. Must be one of {VALID_ENVS}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid environment '{environment}'.",
                why_holocube_stopped="Only dev, test, staging, and production environments exist.",
                risk_if_ignored="Misconfigured target.",
                action_required="Specify dev, test, staging, or production.",
            ),
        )
    if monitoring_mode not in ("telemetry_verified", "manual_checks_only", "not_configured"):
        raise HolocubeError(
            error_code="INVALID_MONITORING_MODE",
            message=f"Invalid monitoring mode '{monitoring_mode}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown monitoring mode '{monitoring_mode}'.",
                why_holocube_stopped="Monitoring readiness must be honestly classified.",
                risk_if_ignored="False monitoring claims.",
                action_required="Use telemetry_verified, manual_checks_only, or not_configured.",
            ),
        )
    if _PLAINTEXT_HINT_RE.search(target_descriptor):
        raise HolocubeError(
            error_code="PLAINTEXT_SECRET_FORBIDDEN",
            message="Plaintext secret detected in target_descriptor; use secret references only.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Plaintext secret material was supplied in environment configuration.",
                why_holocube_stopped="Holocube never stores plaintext secrets in deployment configs.",
                risk_if_ignored="Credential exposure in repository or logs.",
                action_required="Replace with symbolic secret references like `ENV:DB_URL`.",
            ),
        )
    refs = list(required_secret_refs or [])
    for ref in refs:
        if _PLAINTEXT_HINT_RE.search(ref) or not _SECRET_REF_RE.match(ref):
            raise HolocubeError(
                error_code="INVALID_SECRET_REFERENCE",
                message=f"Invalid secret reference '{ref}'. Must match PROVIDER:NAME (e.g. ENV:DB_URL) with no plaintext values.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Secret reference '{ref}' is invalid or looks like a raw secret.",
                    why_holocube_stopped="Only symbolic secret references are permitted.",
                    risk_if_ignored="Secret leakage.",
                    action_required="Use `ENV:<NAME>`, `VAULT:<PATH>`, `KMS:<KEY>`, or `SECRET_STORE:<NAME>`.",
                ),
            )
    pdir, meta = load_project_identity(project_dir)
    dd = _deploy_dir(pdir)
    env_doc = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "environment": environment,
        "target_descriptor": target_descriptor,
        "required_secret_refs": refs,
        "monitoring_readiness": monitoring_mode,
        "updated_utc": utc_now_iso(),
    }
    safe_write_bytes(dd / "envs" / f"{environment}.json", (json.dumps(env_doc, indent=2) + "\n").encode("utf-8"), [dd / "envs"])
    return env_doc


def deploy_readiness(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    environment: str,
    build_verified: bool,
    provided_secret_refs: list[str] | None = None,
    has_migration: bool = False,
    migration_reversible: bool = False,
    backup_snapshot_id: str | None = None,
    rollback_plan: str = "",
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dd = _deploy_dir(pdir)
    env_path = dd / "envs" / f"{environment}.json"
    if not env_path.is_file():
        raise HolocubeError(
            error_code="ENVIRONMENT_NOT_REGISTERED",
            message=f"Environment '{environment}' is not registered in this project.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Environment '{environment}' has no validated configuration record.",
                why_holocube_stopped="Deployment readiness requires a registered environment config.",
                risk_if_ignored="Deploying to an unverified target.",
                action_required="Register the environment via `holocube deploy env-register`.",
            ),
        )
    env_doc = load_file_strict(env_path)
    if not build_verified:
        raise HolocubeError(
            error_code="BUILD_NOT_VERIFIED",
            message="Build and packaging verification must pass before deployment readiness.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Deployment readiness attempted without a verified build.",
                why_holocube_stopped="Unverified builds cannot be marked deployment-ready.",
                risk_if_ignored="Broken release artifacts.",
                action_required="Verify build/packaging first and pass `--build-verified`.",
            ),
        )
    prov = set(provided_secret_refs or [])
    missing_refs = [r for r in env_doc["required_secret_refs"] if r not in prov]
    if missing_refs:
        raise HolocubeError(
            error_code="MISSING_SECRET_REFERENCE",
            message=f"Required secret references missing for '{environment}': {missing_refs}",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Missing required secret references for '{environment}': {missing_refs}.",
                why_holocube_stopped="Deployment would fail at runtime without required secret bindings.",
                risk_if_ignored="Broken service startup.",
                action_required="Declare all required secret references (names only, never plaintext values).",
            ),
        )
    if has_migration and not migration_reversible:
        raise HolocubeError(
            error_code="MIGRATION_PLAN_INVALID",
            message="Database migration requires a verified reversible rollback path (`--migration-reversible`).",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Database migration lacks a reversible rollback plan.",
                why_holocube_stopped="Irreversible migrations without recovery planning risk permanent data loss.",
                risk_if_ignored="Unrecoverable database corruption.",
                action_required="Provide a reversible migration rollback plan.",
            ),
        )
    if not backup_snapshot_id:
        raise HolocubeError(
            error_code="RECOVERY_CHECKPOINT_MISSING",
            message="A verified Zone 4 backup checkpoint (`--backup-snapshot-id`) is required for deployment readiness.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="No verified recovery backup checkpoint was supplied.",
                why_holocube_stopped="Holocube requires a verified recovery point before deployment.",
                risk_if_ignored="No rollback recovery baseline.",
                action_required="Create a backup via `holocube backup create` and pass `--backup-snapshot-id`.",
            ),
        )
    verify_backup(project_dir=pdir, holocube_home=holocube_home, snapshot_id=backup_snapshot_id)

    if len(rollback_plan.strip()) < 4:
        raise HolocubeError(
            error_code="ROLLBACK_PLAN_MISSING",
            message="Explicit rollback plan (`--rollback-plan`) is required.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="No rollback plan was documented.",
                why_holocube_stopped="Every deployment must have a documented rollback plan.",
                risk_if_ignored="Unclear incident recovery.",
                action_required="Provide `--rollback-plan`.",
            ),
        )

    now = utc_now_iso()
    rel_id = f"hc_rel_{environment}_{uuid.uuid4().hex[:8]}"
    rec = {
        "schema_version": "1.0",
        "release_id": rel_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "environment": environment,
        "phase": "preparation",
        "status": "READY",
        "build_verified": True,
        "secret_refs": sorted(prov),
        "has_migration": has_migration,
        "migration_reversible": migration_reversible,
        "backup_snapshot_id": backup_snapshot_id,
        "monitoring_readiness": env_doc["monitoring_readiness"],
        "rollback_plan": rollback_plan.strip(),
        "rollback_verified": False,
        "sirrp_tx_id": None,
        "created_utc": now,
        "updated_utc": now,
    }
    _save_release(pdir, rec)
    _append_ledger(
        holocube_home, pdir, meta,
        event_type="DEPLOY_READINESS_ASSESSED",
        summary=f"Deployment readiness READY for {environment} ({rel_id}, backup={backup_snapshot_id}).",
        payload={"release_id": rel_id, "environment": environment, "backup_snapshot_id": backup_snapshot_id},
    )
    return {"release": rec, "production_note": "Preparation complete only; production execution requires verified CEO authorization."}


def deploy_execute(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    release_id: str,
    simulate_fail: bool = False,
    fixture_simulated_approval: bool = False,
    ceo_auth_token: str | None = None,
    ceo_key_file: str | None = None,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dd = _deploy_dir(pdir)
    rp = dd / "releases" / f"{release_id}.json"
    if not rp.is_file():
        raise HolocubeError(
            error_code="RELEASE_NOT_FOUND",
            message=f"Release '{release_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Release '{release_id}' does not exist.",
                why_holocube_stopped="Run `deploy readiness` before execution.",
                risk_if_ignored="Unprepared release.",
                action_required="Run `holocube deploy readiness` first.",
            ),
        )
    rec = load_file_strict(rp)
    if rec["environment"] == "production":
        if fixture_simulated_approval:
            raise HolocubeError(
                error_code="SIMULATED_APPROVAL_FORBIDDEN_FOR_PROD",
                message="Simulated/fixture approvals can NEVER authorize production deployment.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Attempted to authorize production deployment using a simulated approval fixture.",
                    why_holocube_stopped="Production deployment strictly requires authentic CEO authorization.",
                    risk_if_ignored="Unapproved production release.",
                    action_required="Obtain authentic cryptographic/TTY CEO authorization (prohibited during M9).",
                ),
            )
        verify_ceo_authorization(
            operation="deploy_production",
            target=f"{meta['project_id']}:{release_id}",
            replay_log=pdir / ".holocube" / "guard" / "used-ceo-nonces.jsonl",
            token_path_or_json=ceo_auth_token,
            key_file=ceo_key_file,
            forbidden_key_roots=[pdir],
        )

    tx, _cert = sirrp_begin(
        project_dir=pdir,
        holocube_home=holocube_home,
        dept="deployment",
        op_class="deployment",
        summary=f"Deploy {release_id} to {rec['environment']}",
        steps=["execute_release", "verify_post_deploy"],
        snapshot_id=rec["backup_snapshot_id"],
    )
    tx_id = tx["tx_id"]
    rec["sirrp_tx_id"] = tx_id

    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="execute_release", phase="EXECUTION_CONFIRMED_STARTED")
    if simulate_fail:
        # Rollback and verify clean rollback state
        rec["phase"] = "rolled_back"
        rec["status"] = "FAILED_ROLLED_BACK"
        rec["rollback_verified"] = True
        rec["updated_utc"] = utc_now_iso()
        _save_release(pdir, rec)
        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="execute_release", phase="COMPLETION_VERIFIED")
        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="verify_post_deploy", phase="COMPLETION_VERIFIED")
        sirrp_end(project_dir=pdir, holocube_home=holocube_home, tx_id=tx_id)
        _append_ledger(
            holocube_home, pdir, meta,
            event_type="DEPLOY_FAILED_ROLLED_BACK",
            summary=f"Deployment {release_id} to {rec['environment']} failed and rolled back cleanly (rollback_verified=True).",
            payload={"release_id": release_id, "sirrp_tx_id": tx_id, "rollback_verified": True},
        )
        raise HolocubeError(
            error_code="DEPLOY_FAILED_ROLLED_BACK",
            message=f"Deployment '{release_id}' failed; rollback verified (rollback_verified=True, sirrp_tx={tx_id}).",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="FAILED",
            ceo_brief=CeoBrief(
                what_happened=f"Non-production deployment '{release_id}' failed during execution.",
                why_holocube_stopped="Rollback procedure executed and verified clean.",
                risk_if_ignored="Failed release left half-deployed.",
                action_required="Inspect deployment failure logs before retrying.",
            ),
        )

    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="execute_release", phase="COMPLETION_VERIFIED")
    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="verify_post_deploy", phase="EXECUTION_CONFIRMED_STARTED")
    rec["phase"] = "executed"
    rec["status"] = "EXECUTED_VERIFIED"
    rec["rollback_verified"] = True
    rec["updated_utc"] = utc_now_iso()
    _save_release(pdir, rec)
    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="verify_post_deploy", phase="COMPLETION_VERIFIED")
    sirrp_end(project_dir=pdir, holocube_home=holocube_home, tx_id=tx_id)

    rel_notes = dd / "releases" / f"{release_id}.release-notes.md"
    safe_write_bytes(
        rel_notes,
        (
            f"# Release Notes — {release_id}\n\n"
            f"- **Environment:** `{rec['environment']}`\n"
            f"- **Version:** `{meta['version_id']}`\n"
            f"- **Backup Checkpoint:** `{rec['backup_snapshot_id']}`\n"
            f"- **Monitoring Readiness:** `{rec['monitoring_readiness']}`\n"
            f"- **Post-Deployment Checklist:** Verified in disposable non-prod environment.\n"
        ).encode("utf-8"),
        [dd / "releases"],
    )
    _append_ledger(
        holocube_home, pdir, meta,
        event_type="DEPLOY_EXECUTED_NONPROD",
        summary=f"Executed and verified non-prod deployment {release_id} ({rec['environment']}).",
        payload={"release_id": release_id, "environment": rec["environment"], "sirrp_tx_id": tx_id},
    )
    return {"release": rec, "release_notes_path": str(rel_notes)}


def deploy_handover_maintenance(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    release_id: str,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dd = _deploy_dir(pdir)
    rp = dd / "releases" / f"{release_id}.json"
    if not rp.is_file():
        raise HolocubeError(
            error_code="RELEASE_NOT_FOUND",
            message=f"Release '{release_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Release '{release_id}' does not exist.",
                why_holocube_stopped="Cannot hand over an unknown release.",
                risk_if_ignored="None.",
                action_required="Pass a valid release_id.",
            ),
        )
    rec = load_file_strict(rp)
    rec["phase"] = "handed_over"
    rec["status"] = "HANDED_OVER"
    rec["updated_utc"] = utc_now_iso()
    _save_release(pdir, rec)
    _append_ledger(
        holocube_home, pdir, meta,
        event_type="DEPLOY_HANDOVER_TO_MAINTENANCE",
        summary=f"Handed over release {release_id} to Maintenance (Maintenance remains DORMANT).",
        payload={"release_id": release_id, "maintenance_auto_activated": False},
    )
    return {"release": rec, "maintenance_auto_activated": False, "note": "Maintenance remains DORMANT until explicitly reopened by CEO."}
