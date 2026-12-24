"""Version-aware project branching and lifecycle management (M4).

Enforces:
- Independent major project versions (no implicit decision inheritance).
- Git repository identity, clean/dirty working-tree checks, and safe SIRRP checkpoints.
- Version-specific documentation, development, QA, deployment, maintenance, and security directories.
- Non-destructive deprecation/archival and security maintenance lineage on older versions.
- Never force-resets, force-pushes, discards changes, or creates remote branches.
"""

from __future__ import annotations

import json
import re
import subprocess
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
from .ledger import append_event
from .op_journal import schemas_dir
from .output import utc_now_iso
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .sirrp import sirrp_begin, sirrp_end, sirrp_step
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict

VALID_VERSION_STATUSES = ("active", "maintenance", "security_only", "deprecated", "archived")
_SAFE_LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")


def _versions_dir(pdir: Path) -> Path:
    vd = pdir / ".holocube" / "versions"
    vd.mkdir(parents=True, exist_ok=True)
    return vd


def _registry_path(pdir: Path) -> Path:
    return _versions_dir(pdir) / "registry.json"


def _load_or_init_registry(pdir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    rp = _registry_path(pdir)
    if rp.is_file():
        return load_file_strict(rp)
    now = utc_now_iso()
    branch = _git_current_branch(pdir)
    v_id = meta["version_id"]
    docs_root = _ensure_version_docs_dirs(pdir, v_id, meta["version_label"])
    rec = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "version_id": v_id,
        "version_label": meta["version_label"],
        "parent_version_id": meta.get("parent_version_id"),
        "git_branch": branch,
        "worktree_path": str(pdir) if branch else None,
        "status": meta.get("version_status", "active"),
        "inherit_prior_decisions_by_default": False,
        "inherited_decision_ids": list(meta.get("inherited_decision_ids", [])),
        "relationships": [],
        "docs_root": docs_root,
        "security_maintenance_history": [],
        "created_utc": meta.get("created_utc", now),
        "updated_utc": now,
    }
    _validate_version_record(rec)
    reg = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "active_version_id": v_id,
        "versions": {v_id: rec},
        "updated_utc": now,
    }
    safe_write_bytes(rp, (json.dumps(reg, indent=2) + "\n").encode("utf-8"), [_versions_dir(pdir)])
    return reg


def _save_registry(pdir: Path, reg: dict[str, Any]) -> None:
    reg["updated_utc"] = utc_now_iso()
    safe_write_bytes(_registry_path(pdir), (json.dumps(reg, indent=2) + "\n").encode("utf-8"), [_versions_dir(pdir)])


def _validate_version_record(rec: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "version-branch.schema.json")
    errs = validate_against_schema(rec, schema)
    if errs:
        raise HolocubeError(
            error_code="VERSION_RECORD_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="A version record failed schema validation.",
                why_holocube_stopped="Invalid version records cannot be persisted.",
                risk_if_ignored="Version history and branch tracking could diverge.",
                action_required="Fix the version parameters and retry.",
            ),
        )


def _ensure_version_docs_dirs(pdir: Path, version_id: str, version_label: str) -> str:
    vroot = _versions_dir(pdir) / version_id
    for sub in ("specs", "development", "qa", "deployment", "maintenance", "security"):
        (vroot / sub).mkdir(parents=True, exist_ok=True)
    vh = vroot / "VERSION-HISTORY.md"
    if not vh.is_file():
        safe_write_bytes(
            vh,
            (
                f"# Version History — v{version_label} (`{version_id}`)\n\n"
                f"- `{utc_now_iso()}` | Version record initialized.\n"
            ).encode("utf-8"),
            [vroot],
        )
    return vroot.relative_to(pdir).as_posix()


def _run_git(pdir: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(pdir),
        capture_output=True,
        text=True,
        check=False,
    )


def _is_git_repo(pdir: Path) -> bool:
    if not (pdir / ".git").exists():
        return False
    res = _run_git(pdir, ["rev-parse", "--is-inside-work-tree"])
    return res.returncode == 0 and res.stdout.strip() == "true"


def _git_current_branch(pdir: Path) -> str | None:
    if not _is_git_repo(pdir):
        return None
    res = _run_git(pdir, ["rev-parse", "--abbrev-ref", "HEAD"])
    if res.returncode != 0:
        return None
    return res.stdout.strip() or None


def _git_dirty_entries(pdir: Path) -> list[str]:
    """Return uncommitted changes excluding Holocube runtime/version tracking files."""
    if not _is_git_repo(pdir):
        return []
    res = _run_git(pdir, ["status", "--porcelain"])
    if res.returncode != 0:
        return []
    dirty: list[str] = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        path_part = line[3:].strip().replace("\\", "/")
        if path_part.startswith(".holocube/"):
            continue
        dirty.append(path_part)
    return dirty


def _append_ledger_if_present(
    holocube_home: Path,
    pdir: Path,
    meta: dict[str, Any],
    *,
    version_id: str,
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
            version_id=version_id,
            actor_department=actor,
            event_type=event_type,
            summary=summary,
            payload=payload,
            project_dir=pdir,
        )


def _slug_label(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")


def version_branch_create(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    version_label: str,
    parent_version_id: str | None = None,
    branch_name: str | None = None,
    inherit_decisions: list[str] | None = None,
    create_git_branch: bool = True,
    checkout_branch: bool = False,
    worktree_path: str | None = None,
) -> dict[str, Any]:
    """Create an independent major project version record and optional Git branch under SIRRP."""
    if not _SAFE_LABEL_RE.match(version_label):
        raise HolocubeError(
            error_code="INVALID_VERSION_LABEL",
            message=f"Invalid version label {version_label!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Version label '{version_label}' contains unsafe or invalid characters.",
                why_holocube_stopped="Version labels must be safe for filenames and Git branch names.",
                risk_if_ignored="Broken branch references or path issues.",
                action_required="Use alphanumeric characters, dots, underscores, or hyphens (e.g. '2.0').",
            ),
        )

    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)

    # Check duplicate version label
    for existing in reg["versions"].values():
        if existing["version_label"] == version_label:
            raise HolocubeError(
                error_code="VERSION_ALREADY_EXISTS",
                message=f"Version '{version_label}' already exists ({existing['version_id']}).",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened=f"Requested version '{version_label}' is already registered.",
                    why_holocube_stopped="Overwriting an existing major version would destroy its history.",
                    risk_if_ignored="Loss of independent version history.",
                    action_required="Choose a new version label or switch to the existing version.",
                ),
            )

    parent_id = parent_version_id or reg["active_version_id"]
    if parent_id and parent_id not in reg["versions"]:
        raise HolocubeError(
            error_code="PARENT_VERSION_NOT_FOUND",
            message=f"Parent version '{parent_id}' is not registered.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Parent version '{parent_id}' could not be found.",
                why_holocube_stopped="Version lineage must reference an existing version.",
                risk_if_ignored="Broken version relationship graph.",
                action_required="Pass a valid parent version ID or omit it to branch from the active version.",
            ),
        )

    git_repo = _is_git_repo(pdir)
    target_branch: str | None = None
    if create_git_branch and git_repo:
        dirty = _git_dirty_entries(pdir)
        if dirty:
            raise HolocubeError(
                error_code="DIRTY_WORKTREE_BLOCKED",
                message=f"Uncommitted changes detected before branch creation: {dirty}",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="There are uncommitted changes in the project repository.",
                    why_holocube_stopped="Creating or switching branches over dirty files risks mixing or losing work.",
                    risk_if_ignored="Unintended changes could leak across major versions.",
                    action_required="Commit or stash your changes, then retry creating the version branch.",
                ),
            )
        target_branch = branch_name or f"holocube/v{version_label}"
        chk = _run_git(pdir, ["rev-parse", "--verify", f"refs/heads/{target_branch}"])
        if chk.returncode == 0:
            raise HolocubeError(
                error_code="GIT_BRANCH_ALREADY_EXISTS",
                message=f"Git branch '{target_branch}' already exists.",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened=f"Git branch '{target_branch}' already exists.",
                    why_holocube_stopped="Holocube never overwrites or force-resets existing branches.",
                    risk_if_ignored="Loss of existing branch history.",
                    action_required="Provide a different `--branch-name`.",
                ),
            )

    new_vid = f"hc_ver_{_slug_label(version_label)}_{uuid.uuid4().hex[:6]}"
    now = utc_now_iso()
    explicit_inherited = list(inherit_decisions or [])

    tx, _cert = sirrp_begin(
        project_dir=pdir,
        holocube_home=holocube_home,
        dept="development",
        op_class="version_create",
        summary=f"Create version branch v{version_label} ({new_vid})",
        steps=["create_branch_or_worktree", "register_version_record"],
        waive_external_backup=True,
        waiver_reason="Local non-destructive version branch creation with SIRRP checkpoint.",
    )
    tx_id = tx["tx_id"]

    wt_final: str | None = None
    try:
        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="create_branch_or_worktree", phase="EXECUTION_CONFIRMED_STARTED")
        if target_branch and git_repo:
            if worktree_path:
                wt_res = _run_git(pdir, ["worktree", "add", "-b", target_branch, worktree_path])
                if wt_res.returncode != 0:
                    raise HolocubeError(
                        error_code="GIT_WORKTREE_CREATE_FAILED",
                        message=f"git worktree add failed: {wt_res.stderr.strip()}",
                        exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                        ceo_brief=CeoBrief(
                            what_happened=f"Could not create Git worktree at '{worktree_path}'.",
                            why_holocube_stopped=wt_res.stderr.strip() or "Git returned non-zero.",
                            risk_if_ignored="Version branch would be unlinked.",
                            action_required="Resolve the Git worktree issue and retry.",
                        ),
                    )
                wt_final = str(Path(worktree_path).resolve())
            elif checkout_branch:
                br_res = _run_git(pdir, ["checkout", "-b", target_branch])
                if br_res.returncode != 0:
                    raise HolocubeError(
                        error_code="GIT_BRANCH_CREATE_FAILED",
                        message=f"git checkout -b failed: {br_res.stderr.strip()}",
                        exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                        ceo_brief=CeoBrief(
                            what_happened=f"Could not create and switch to Git branch '{target_branch}'.",
                            why_holocube_stopped=br_res.stderr.strip() or "Git returned non-zero.",
                            risk_if_ignored="Version branch not created.",
                            action_required="Inspect Git status and retry.",
                        ),
                    )
                wt_final = str(pdir)
            else:
                br_res = _run_git(pdir, ["branch", target_branch])
                if br_res.returncode != 0:
                    raise HolocubeError(
                        error_code="GIT_BRANCH_CREATE_FAILED",
                        message=f"git branch failed: {br_res.stderr.strip()}",
                        exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                        ceo_brief=CeoBrief(
                            what_happened=f"Could not create Git branch '{target_branch}'.",
                            why_holocube_stopped=br_res.stderr.strip() or "Git returned non-zero.",
                            risk_if_ignored="Version branch not created.",
                            action_required="Inspect Git status and retry.",
                        ),
                    )
        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="create_branch_or_worktree", phase="COMPLETION_VERIFIED")

        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="register_version_record", phase="EXECUTION_CONFIRMED_STARTED")
        docs_root = _ensure_version_docs_dirs(pdir, new_vid, version_label)
        relationships = []
        if parent_id:
            relationships.append(
                {
                    "relation": "branched_from",
                    "target_version_id": parent_id,
                    "note": f"Created v{version_label} from {parent_id} without implicit decision inheritance.",
                }
            )
        rec = {
            "schema_version": "1.0",
            "project_id": meta["project_id"],
            "version_id": new_vid,
            "version_label": version_label,
            "parent_version_id": parent_id,
            "git_branch": target_branch,
            "worktree_path": wt_final,
            "status": "active",
            "inherit_prior_decisions_by_default": False,
            "inherited_decision_ids": explicit_inherited,
            "relationships": relationships,
            "docs_root": docs_root,
            "security_maintenance_history": [],
            "created_utc": now,
            "updated_utc": now,
        }
        _validate_version_record(rec)
        reg["versions"][new_vid] = rec
        if checkout_branch:
            reg["active_version_id"] = new_vid
            meta["version_id"] = new_vid
            meta["version_label"] = version_label
            meta["parent_version_id"] = parent_id
            meta["inherited_decision_ids"] = explicit_inherited
            meta["updated_utc"] = now
            safe_write_bytes(
                pdir / ".holocube" / "project.json",
                (json.dumps(meta, indent=2) + "\n").encode("utf-8"),
                [pdir / ".holocube"],
            )
        _save_registry(pdir, reg)
        sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="register_version_record", phase="COMPLETION_VERIFIED")
        sirrp_end(project_dir=pdir, holocube_home=holocube_home, tx_id=tx_id)
    except Exception:
        # Leave SIRRP journal intact so recovery engine can inspect/reconcile it cleanly.
        raise

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        version_id=new_vid,
        actor="development",
        event_type="VERSION_BRANCH_CREATED",
        summary=f"Created version branch v{version_label} ({new_vid}, git_branch={target_branch}).",
        payload={
            "version_id": new_vid,
            "version_label": version_label,
            "parent_version_id": parent_id,
            "git_branch": target_branch,
            "inherited_decision_ids": explicit_inherited,
            "sirrp_tx_id": tx_id,
        },
    )
    return {"version": rec, "sirrp_tx_id": tx_id, "checked_out": checkout_branch}


def version_branch_list(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)
    return {
        "project_id": meta["project_id"],
        "active_version_id": reg["active_version_id"],
        "git_branch_head": _git_current_branch(pdir),
        "version_count": len(reg["versions"]),
        "versions": list(reg["versions"].values()),
    }


def version_branch_switch(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    version_id: str,
) -> dict[str, Any]:
    """Safely switch active version (and its Git branch if linked), blocking dirty working trees."""
    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)
    if version_id not in reg["versions"]:
        raise HolocubeError(
            error_code="VERSION_NOT_FOUND",
            message=f"Version '{version_id}' is not registered.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Version '{version_id}' does not exist in this project.",
                why_holocube_stopped="Cannot switch to an unknown version.",
                risk_if_ignored="Broken version pointer.",
                action_required="Run `holocube version-branch list` to see valid version IDs.",
            ),
        )
    target = reg["versions"][version_id]
    if target["status"] == "archived":
        raise HolocubeError(
            error_code="VERSION_ARCHIVED_READONLY",
            message=f"Version '{version_id}' is archived and cannot be activated without explicit unarchival.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to switch to archived version '{target['version_label']}'.",
                why_holocube_stopped="Archived versions are preserved as read-only historical records.",
                risk_if_ignored="Accidental modification of retired release lines.",
                action_required="Create a new version or change status explicitly first.",
            ),
        )
    dirty = _git_dirty_entries(pdir)
    if dirty:
        raise HolocubeError(
            error_code="DIRTY_WORKTREE_BLOCKED",
            message=f"Uncommitted changes detected before switching version: {dirty}",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Cannot switch versions while uncommitted files exist.",
                why_holocube_stopped="Switching branches on a dirty worktree risks losing or contaminating work.",
                risk_if_ignored="Cross-version file pollution.",
                action_required="Commit or stash changes, then retry switching.",
            ),
        )

    old_vid = reg["active_version_id"]
    tx, _cert = sirrp_begin(
        project_dir=pdir,
        holocube_home=holocube_home,
        dept="development",
        op_class="version_create",
        summary=f"Switch active version {old_vid} -> {version_id}",
        steps=["switch_branch_and_pointer"],
        waive_external_backup=True,
        waiver_reason="Clean-worktree version switch protected by SIRRP checkpoint.",
    )
    tx_id = tx["tx_id"]
    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="switch_branch_and_pointer", phase="EXECUTION_CONFIRMED_STARTED")
    if target.get("git_branch") and _is_git_repo(pdir):
        chk = _run_git(pdir, ["checkout", target["git_branch"]])
        if chk.returncode != 0:
            raise HolocubeError(
                error_code="GIT_SWITCH_FAILED",
                message=f"git checkout {target['git_branch']} failed: {chk.stderr.strip()}",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened=f"Failed to switch to Git branch '{target['git_branch']}'.",
                    why_holocube_stopped=chk.stderr.strip() or "Git returned non-zero.",
                    risk_if_ignored="Active version pointer could diverge from Git HEAD.",
                    action_required="Inspect Git state and reconcile the SIRRP journal.",
                ),
            )
    now = utc_now_iso()
    reg["active_version_id"] = version_id
    _save_registry(pdir, reg)

    meta["version_id"] = version_id
    meta["version_label"] = target["version_label"]
    meta["parent_version_id"] = target["parent_version_id"]
    meta["version_status"] = target["status"]
    meta["inherited_decision_ids"] = list(target["inherited_decision_ids"])
    meta["updated_utc"] = now
    safe_write_bytes(pdir / ".holocube" / "project.json", (json.dumps(meta, indent=2) + "\n").encode("utf-8"), [pdir / ".holocube"])

    sirrp_step(project_dir=pdir, tx_id=tx_id, step_id="switch_branch_and_pointer", phase="COMPLETION_VERIFIED")
    sirrp_end(project_dir=pdir, holocube_home=holocube_home, tx_id=tx_id)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        version_id=version_id,
        actor="development",
        event_type="VERSION_BRANCH_SWITCHED",
        summary=f"Switched active version from {old_vid} to {version_id} (branch={target.get('git_branch')}).",
        payload={"old_version_id": old_vid, "new_version_id": version_id, "git_branch": target.get("git_branch"), "sirrp_tx_id": tx_id},
    )
    return {
        "old_version_id": old_vid,
        "active_version_id": version_id,
        "version_label": target["version_label"],
        "git_branch": _git_current_branch(pdir),
        "sirrp_tx_id": tx_id,
    }


def version_branch_set_status(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    version_id: str,
    status: str,
    reason: str,
) -> dict[str, Any]:
    if status not in VALID_VERSION_STATUSES:
        raise HolocubeError(
            error_code="INVALID_VERSION_STATUS",
            message=f"Unknown version status {status!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid version status '{status}'.",
                why_holocube_stopped=f"Valid statuses: {', '.join(VALID_VERSION_STATUSES)}.",
                risk_if_ignored="Ambiguous lifecycle state.",
                action_required="Pass a valid lifecycle status.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)
    if version_id not in reg["versions"]:
        raise HolocubeError(
            error_code="VERSION_NOT_FOUND",
            message=f"Version '{version_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Version '{version_id}' is not registered.",
                why_holocube_stopped="Cannot update status of an unknown version.",
                risk_if_ignored="None.",
                action_required="Run `holocube version-branch list`.",
            ),
        )
    rec = reg["versions"][version_id]
    old_status = rec["status"]
    rec["status"] = status
    rec["updated_utc"] = utc_now_iso()
    _validate_version_record(rec)
    _save_registry(pdir, reg)

    vh = pdir / rec["docs_root"] / "VERSION-HISTORY.md"
    if vh.is_file():
        prev_txt = vh.read_text(encoding="utf-8")
        safe_write_bytes(
            vh,
            (prev_txt + f"- `{rec['updated_utc']}` | Status `{old_status}` -> `{status}`: {reason}\n").encode("utf-8"),
            [vh.parent],
        )

    ev_type = (
        "VERSION_BRANCH_ARCHIVED"
        if status == "archived"
        else "VERSION_BRANCH_DEPRECATED"
        if status == "deprecated"
        else "VERSION_STATUS_CHANGED"
    )
    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        version_id=version_id,
        actor="ceo",
        event_type=ev_type,
        summary=f"Version {rec['version_label']} ({version_id}) status: {old_status} -> {status} ({reason}).",
        payload={"version_id": version_id, "old_status": old_status, "new_status": status, "reason": reason},
    )
    return {"version_id": version_id, "old_status": old_status, "new_status": status, "preserved_docs_root": rec["docs_root"]}


def version_branch_compare(
    *,
    project_dir: str | Path,
    from_version_id: str,
    to_version_id: str,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)
    for vid in (from_version_id, to_version_id):
        if vid not in reg["versions"]:
            raise HolocubeError(
                error_code="VERSION_NOT_FOUND",
                message=f"Version '{vid}' not found.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Version '{vid}' is not registered.",
                    why_holocube_stopped="Comparison requires two existing version records.",
                    risk_if_ignored="None.",
                    action_required="Pass valid version IDs from `version-branch list`.",
                ),
            )
    a = reg["versions"][from_version_id]
    b = reg["versions"][to_version_id]
    diff_stat: str | None = None
    if a.get("git_branch") and b.get("git_branch") and _is_git_repo(pdir):
        dr = _run_git(pdir, ["diff", "--stat", a["git_branch"], b["git_branch"]])
        if dr.returncode == 0:
            diff_stat = dr.stdout.strip()
    return {
        "from_version": {"version_id": a["version_id"], "label": a["version_label"], "status": a["status"], "branch": a["git_branch"]},
        "to_version": {"version_id": b["version_id"], "label": b["version_label"], "status": b["status"], "branch": b["git_branch"]},
        "to_inherits_from_decisions": b["inherited_decision_ids"],
        "implicit_inheritance_enabled": False,
        "git_diff_stat": diff_stat,
        "security_maint_counts": {
            from_version_id: len(a["security_maintenance_history"]),
            to_version_id: len(b["security_maintenance_history"]),
        },
    }


def version_branch_security_maint(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    version_id: str,
    summary: str,
    severity: str,
    backport_of_version_id: str | None = None,
) -> dict[str, Any]:
    if severity not in ("low", "medium", "high", "critical"):
        raise HolocubeError(
            error_code="INVALID_SEVERITY",
            message=f"Invalid severity {severity!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown severity '{severity}'.",
                why_holocube_stopped="Severity must be low, medium, high, or critical.",
                risk_if_ignored="Inconsistent security reporting.",
                action_required="Pass a valid severity level.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    reg = _load_or_init_registry(pdir, meta)
    if version_id not in reg["versions"]:
        raise HolocubeError(
            error_code="VERSION_NOT_FOUND",
            message=f"Version '{version_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Version '{version_id}' is not registered.",
                why_holocube_stopped="Cannot log security maintenance on an unknown version.",
                risk_if_ignored="Missing audit trail.",
                action_required="Pass a valid version ID.",
            ),
        )
    rec = reg["versions"][version_id]
    if rec["status"] == "archived":
        raise HolocubeError(
            error_code="VERSION_ARCHIVED_READONLY",
            message=f"Cannot record maintenance against archived version '{version_id}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Version '{rec['version_label']}' is archived.",
                why_holocube_stopped="Archived versions are read-only.",
                risk_if_ignored="Misleading maintenance status.",
                action_required="Reactivate to `security_only` if security patches are resumed.",
            ),
        )
    now = utc_now_iso()
    entry = {
        "entry_id": f"secmaint_{uuid.uuid4().hex[:8]}",
        "timestamp_utc": now,
        "summary": summary,
        "severity": severity,
        "backport_of_version_id": backport_of_version_id,
    }
    rec["security_maintenance_history"].append(entry)
    if backport_of_version_id:
        rec["relationships"].append(
            {
                "relation": "security_backport_of",
                "target_version_id": backport_of_version_id,
                "note": summary,
            }
        )
    rec["updated_utc"] = now
    _validate_version_record(rec)
    _save_registry(pdir, reg)

    _append_ledger_if_present(
        holocube_home,
        pdir,
        meta,
        version_id=version_id,
        actor="secops",
        event_type="VERSION_SECURITY_MAINTENANCE_RECORDED",
        summary=f"Security maintenance ({severity}) on v{rec['version_label']}: {summary}",
        payload={"version_id": version_id, "entry": entry},
    )
    return {"version_id": version_id, "entry": entry}
