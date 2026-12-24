"""Four-zone global storage, project-local .holocube/ lifecycle, and Multiverse version management."""

from __future__ import annotations

import json
import os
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
from .ledger import (
    _render_views,
    _write_ledger_state,
    append_event,
    check_snapshot_divergence,
    import_snapshot,
    sync_snapshot,
    verify_ledger,
)
from .op_journal import (
    M1OperationJournal,
    repo_root,
    schemas_dir,
    set_readonly_tree,
)
from .output import utc_now_iso
from .paths import _check_segment_safety, _walk_check_reparse_points, safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .strict_json import load_file_strict

SLUG_RE = re.compile(r"[^a-z0-9-]+")


def slugify(name: str) -> str:
    s = SLUG_RE.sub("-", name.strip().lower()).strip("-")
    if not s:
        s = "project"
    return s[:50].strip("-") or "project"


def resolve_holocube_home(override: str | Path | None = None, *, allow_unc: bool = False) -> Path:
    """Resolve <HOLOCUBE_HOME> respecting CLI override -> env HOLOCUBE_HOME -> OS default."""
    if override is not None and str(override).strip():
        raw = str(override).strip()
    elif os.environ.get("HOLOCUBE_HOME", "").strip():
        raw = os.environ["HOLOCUBE_HOME"].strip()
    elif os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA", "").strip()
        raw = str(Path(local_app) / "holocube") if local_app else str(Path.home() / ".holocube")
    else:
        raw = str(Path.home() / ".holocube")

    _check_segment_safety(raw, allow_unc=allow_unc)
    abs_p = Path(os.path.abspath(raw))
    _walk_check_reparse_points(abs_p)
    real_p = Path(os.path.realpath(abs_p))
    # Prevent placing HOLOCUBE_HOME inside the holocube engine source repo
    validate_path(real_p, [real_p], allow_unc=allow_unc, forbid_engine_repo=True)
    return real_p


def ensure_global_zones(holocube_home: Path) -> dict[str, Path]:
    """Create the four isolated global zones under <HOLOCUBE_HOME> without overwriting company/."""
    zones = {
        "home": holocube_home,
        "core": holocube_home / "core",
        "company": holocube_home / "company",
        "projects": holocube_home / "projects",
        "backups": holocube_home / "backups",
    }
    for z in zones.values():
        z.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            try:
                os.chmod(z, 0o700)
            except OSError:
                pass

    for sub in ("departments", "skills", "platform-adapters", "workflows", "tools"):
        (zones["core"] / sub).mkdir(parents=True, exist_ok=True)

    for sub in ("constitution-overrides", "global-preferences", "custom-policies", "promoted-lessons"):
        (zones["company"] / sub).mkdir(parents=True, exist_ok=True)

    company_manifest = zones["company"] / "company-manifest.json"
    if not company_manifest.exists():
        safe_write_bytes(
            company_manifest,
            (
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "owner": "CEO",
                        "note": "CEO-owned global policies and preferences; updater must never overwrite.",
                        "created_utc": utc_now_iso(),
                    },
                    indent=2,
                )
                + "\n"
            ).encode("utf-8"),
            [zones["company"]],
        )

    layout_file = holocube_home / "storage-layout.json"
    if not layout_file.exists():
        safe_write_bytes(
            layout_file,
            (
                json.dumps(
                    {
                        "schema_version": "1.0",
                        "identity": "holocube",
                        "zones": ["core", "company", "projects", "backups"],
                        "created_utc": utc_now_iso(),
                    },
                    indent=2,
                )
                + "\n"
            ).encode("utf-8"),
            [holocube_home],
        )
    return zones


def zone3_project_dir(holocube_home: Path, project_slug: str, project_id: str) -> Path:
    return holocube_home / "projects" / f"{project_slug}--{project_id}"


def zone4_backup_dir(holocube_home: Path, project_slug: str, project_id: str) -> Path:
    return holocube_home / "backups" / f"{project_slug}--{project_id}"


def _core_version_str() -> str:
    return load_file_strict(repo_root() / "core" / "version.json")["engine_version"]


def _validate_project_dir(project_dir: str | Path) -> Path:
    raw = str(project_dir)
    _check_segment_safety(raw, allow_unc=False)
    abs_p = Path(os.path.abspath(raw))
    _walk_check_reparse_points(abs_p)
    real_p = Path(os.path.realpath(abs_p))
    validate_path(real_p, [real_p], forbid_engine_repo=True)
    return real_p


def _create_version_dirs(hc_dir: Path) -> None:
    for rel in (
        "docs",
        "specs",
        "handovers/outbound",
        "handovers/inbound",
        "development",
        "qa/reports",
        "qa/evidence",
        "deployment",
        "maintenance",
        "emergency",
        "security",
        "runtime/journals",
        "runtime/locks",
        "runtime/stash",
        "ledger-snapshot",
    ):
        (hc_dir / rel).mkdir(parents=True, exist_ok=True)


def init_project(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    project_name: str,
    version_label: str = "1.0",
    classification: str = "TBD",
) -> dict[str, Any]:
    """Initialize <project>/.holocube/ and register immutable project_id in Zone 3."""
    pdir = _validate_project_dir(project_dir)
    pdir.mkdir(parents=True, exist_ok=True)
    hc_dir = pdir / ".holocube"
    proj_json_path = hc_dir / "project.json"
    if proj_json_path.exists():
        raise HolocubeError(
            error_code="PROJECT_ALREADY_INITIALIZED",
            message=f"Project already initialized at {proj_json_path}.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="This folder already contains a '.holocube/project.json' identity.",
                why_holocube_stopped="Re-initializing would risk overwriting project identity and history.",
                risk_if_ignored="Duplicate project IDs could split history across ledgers.",
                action_required="Use `holocube project status` or `holocube project attach` instead.",
            ),
        )

    zones = ensure_global_zones(holocube_home)
    slug = slugify(project_name)
    project_id = f"hc_proj_{uuid.uuid4().hex[:16]}"
    ver_tag = re.sub(r"[^a-z0-9]+", "_", version_label.lower()).strip("_") or "v1"
    version_id = f"hc_ver_{ver_tag}_{uuid.uuid4().hex[:8]}"
    now = utc_now_iso()

    proj_doc = {
        "schema_version": "1.0",
        "project_id": project_id,
        "project_slug": slug,
        "project_name": project_name,
        "version_id": version_id,
        "version_label": version_label,
        "parent_version_id": None,
        "version_status": "active",
        "inherit_prior_decisions_by_default": False,
        "inherited_decision_ids": [],
        "classification": classification,
        "approval_mode": "Standard",
        "initialized_core_version": _core_version_str(),
        "created_utc": now,
        "updated_utc": now,
    }
    schema = load_file_strict(schemas_dir() / "project-identity.schema.json")
    errs = validate_against_schema(proj_doc, schema)
    if errs:
        raise HolocubeError(
            error_code="PROJECT_IDENTITY_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Project initialization parameters failed schema validation.",
                why_holocube_stopped="Invalid project metadata cannot be registered.",
                risk_if_ignored="Downstream ledger and backup paths would be malformed.",
                action_required="Check project_name, version_label, and classification.",
            ),
        )

    _create_version_dirs(hc_dir)
    safe_write_bytes(proj_json_path, (json.dumps(proj_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hc_dir])
    safe_write_bytes(hc_dir / ".gitignore", b"runtime/\n*.secret.local\n", [hc_dir])
    safe_write_bytes(
        hc_dir / "PROJECT-SUMMARY.md",
        (
            f"# Project Summary — {project_name}\n\n"
            f"- **Project ID:** `{project_id}`\n"
            f"- **Active Version:** `{version_label}` (`{version_id}`)\n"
            f"- **Classification:** `{classification}`\n"
            f"- **Initialized Core Version:** `{proj_doc['initialized_core_version']}`\n"
        ).encode("utf-8"),
        [hc_dir],
    )
    safe_write_bytes(
        hc_dir / "VERSION-HISTORY.md",
        (
            f"# Version History — {project_name} v{version_label} (`{version_id}`)\n\n"
            f"- `{now}` | Initialized version `{version_label}`.\n"
        ).encode("utf-8"),
        [hc_dir],
    )

    # Register Zone 3 Umbrella Ledger
    z3 = zone3_project_dir(zones["home"], slug, project_id)
    ledger_dir = z3 / "ledger"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    binding = {
        "schema_version": "1.0",
        "project_id": project_id,
        "project_slug": slug,
        "project_name": project_name,
        "bound_worktrees": [str(pdir)],
        "created_utc": now,
        "updated_utc": now,
    }
    safe_write_bytes(z3 / "project-binding.json", (json.dumps(binding, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [z3])
    safe_write_bytes(ledger_dir / "events.jsonl", b"", [ledger_dir])
    _write_ledger_state(ledger_dir, project_id, 0, [], "NONE")
    _render_views(ledger_dir, binding, [])

    append_event(
        z3,
        worktree=str(pdir),
        version_id=version_id,
        actor_department="system",
        event_type="PROJECT_INITIALIZED",
        summary=f"Initialized project '{project_name}' ({project_id}).",
        payload={"project_slug": slug, "classification": classification},
        project_dir=pdir,
    )
    append_event(
        z3,
        worktree=str(pdir),
        version_id=version_id,
        actor_department="system",
        event_type="VERSION_REGISTERED",
        summary=f"Registered major version '{version_label}' ({version_id}).",
        payload={
            "version_id": version_id,
            "version_label": version_label,
            "parent_version_id": None,
            "version_status": "active",
            "inherited_decision_ids": [],
        },
        project_dir=pdir,
    )
    sync_snapshot(z3, pdir)

    return {
        "project_dir": str(pdir),
        "holocube_home": str(zones["home"]),
        "project_id": project_id,
        "project_slug": slug,
        "version_id": version_id,
        "version_label": version_label,
        "zone3_dir": str(z3),
        "zone4_dir": str(zone4_backup_dir(zones["home"], slug, project_id)),
    }


def load_project_identity(project_dir: str | Path) -> tuple[Path, dict[str, Any]]:
    pdir = _validate_project_dir(project_dir)
    proj_json = pdir / ".holocube" / "project.json"
    if not proj_json.exists():
        raise HolocubeError(
            error_code="PROJECT_NOT_INITIALIZED",
            message=f"No Holocube project found at {proj_json}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="This directory has not been initialized as a Holocube project.",
                why_holocube_stopped="Project identity metadata is missing.",
                risk_if_ignored="Operations cannot bind to a canonical project ledger or backup store.",
                action_required="Run `holocube project init` first.",
            ),
        )
    doc = load_file_strict(proj_json)
    schema = load_file_strict(schemas_dir() / "project-identity.schema.json")
    errs = validate_against_schema(doc, schema)
    if errs:
        raise HolocubeError(
            error_code="PROJECT_IDENTITY_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The project's '.holocube/project.json' failed schema validation.",
                why_holocube_stopped="Corrupted project identity could route data to the wrong ledger.",
                risk_if_ignored="Cross-project contamination.",
                action_required="Repair or restore '.holocube/project.json' from backup.",
            ),
        )
    return pdir, doc


def get_project_status(*, project_dir: str | Path, holocube_home: Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    z4 = zone4_backup_dir(zones["home"], meta["project_slug"], meta["project_id"])
    ledger_ok = False
    event_count = 0
    snap_state = "NONE"
    if (z3 / "ledger" / "events.jsonl").exists():
        v = verify_ledger(z3 / "ledger")
        ledger_ok = True
        event_count = v["event_count"]
        snap_state = v["imported_snapshot_state"]

    diverged, diff_items = check_snapshot_divergence(pdir / ".holocube" / "ledger-snapshot")
    cat_path = z4 / "backup-catalog.json"
    backup_count = 0
    if cat_path.exists():
        backup_count = len(load_file_strict(cat_path).get("snapshots", []))

    return {
        "project_dir": str(pdir),
        "holocube_home": str(zones["home"]),
        "project_identity": meta,
        "zone3_present": z3.is_dir(),
        "ledger_verified": ledger_ok,
        "ledger_event_count": event_count,
        "imported_snapshot_state": snap_state,
        "snapshot_diverged": diverged,
        "snapshot_diff_items": diff_items,
        "zone4_backup_count": backup_count,
        "company_dir_isolated": not (pdir / ".holocube" / "company").exists(),
    }


def attach_project(*, project_dir: str | Path, holocube_home: Path) -> dict[str, Any]:
    """Re-bind a moved/renamed workspace to existing Zone 3, or stage snapshot read-only on fresh host."""
    pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])

    if (z3 / "project-binding.json").exists() and (z3 / "ledger" / "events.jsonl").exists():
        binding = load_file_strict(z3 / "project-binding.json")
        worktrees = list(binding.get("bound_worktrees", []))
        if str(pdir) not in worktrees:
            worktrees.append(str(pdir))
        binding["bound_worktrees"] = worktrees
        binding["updated_utc"] = utc_now_iso()
        safe_write_bytes(
            z3 / "project-binding.json",
            (json.dumps(binding, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [z3],
        )
        ev = append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department="system",
            event_type="WORKSPACE_REBOUND",
            summary=f"Bound workspace '{pdir}' to existing project {meta['project_id']}.",
            payload={"worktree": str(pdir)},
            project_dir=pdir,
        )
        return {
            "rebind_mode": "EXISTING_ZONE3_REBOUND",
            "project_id": meta["project_id"],
            "zone3_dir": str(z3),
            "event_seq": ev["event"]["seq"],
        }

    # Fresh machine: hydrate Zone 3 and import snapshot READ-ONLY
    ledger_dir = z3 / "ledger"
    ledger_dir.mkdir(parents=True, exist_ok=True)
    now = utc_now_iso()
    binding = {
        "schema_version": "1.0",
        "project_id": meta["project_id"],
        "project_slug": meta["project_slug"],
        "project_name": meta["project_name"],
        "bound_worktrees": [str(pdir)],
        "created_utc": now,
        "updated_utc": now,
    }
    safe_write_bytes(z3 / "project-binding.json", (json.dumps(binding, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [z3])
    safe_write_bytes(ledger_dir / "events.jsonl", b"", [ledger_dir])
    _write_ledger_state(ledger_dir, meta["project_id"], 0, [], "NONE")

    snap_dir = pdir / ".holocube" / "ledger-snapshot"
    if snap_dir.is_dir() and (snap_dir / ".snapshot-meta.json").exists():
        imp = import_snapshot(z3, pdir, reconcile_accept=False)
        return {
            "rebind_mode": "HYDRATED_READONLY_SNAPSHOT_PENDING_RECONCILIATION",
            "project_id": meta["project_id"],
            "zone3_dir": str(z3),
            "import_details": imp,
        }

    return {
        "rebind_mode": "FRESH_ZONE3_CREATED_NO_SNAPSHOT",
        "project_id": meta["project_id"],
        "zone3_dir": str(z3),
    }


def create_new_version(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    version_label: str,
    inherit_decisions: list[str] | None = None,
) -> dict[str, Any]:
    """Create a new independent major version record without automatic decision inheritance."""
    pdir, old_meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], old_meta["project_slug"], old_meta["project_id"])
    if not (z3 / "ledger" / "events.jsonl").exists():
        raise HolocubeError(
            error_code="ZONE3_LEDGER_MISSING",
            message="Zone 3 Umbrella Ledger must exist before creating a new major version.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="The central Umbrella Ledger for this project could not be found.",
                why_holocube_stopped="New versions must be registered in the Umbrella Project Ledger.",
                risk_if_ignored="Version history would become fragmented.",
                action_required="Attach or restore the project's Zone 3 ledger first.",
            ),
        )

    inherited = sorted(set(inherit_decisions or []))
    if inherited:
        v = verify_ledger(z3 / "ledger")
        known_ids = {ev["event_id"] for ev in v["events"]} | {
            str(ev.get("payload", {}).get("decision_id", "")) for ev in v["events"] if ev.get("payload")
        }
        missing = [d for d in inherited if d not in known_ids]
        if missing:
            raise HolocubeError(
                error_code="UNKNOWN_INHERITED_DECISION",
                message=f"Requested inherited decision ID(s) not found in Zone 3 ledger: {missing}",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Unknown decision IDs requested for inheritance: {', '.join(missing)}.",
                    why_holocube_stopped="Only verified historical decisions can be explicitly carried forward.",
                    risk_if_ignored="Unverified assumptions could leak into the new version.",
                    action_required="Pass valid decision/event IDs or omit `--inherit-decisions`.",
                ),
            )

    hc_dir = pdir / ".holocube"
    old_ver_id = old_meta["version_id"]
    archive_dir = hc_dir / "versions" / old_ver_id
    if not archive_dir.exists():
        archive_dir.mkdir(parents=True, exist_ok=True)
        for item_name in ("project.json", "VERSION-HISTORY.md", "specs", "development", "qa", "deployment", "maintenance", "emergency", "security"):
            src = hc_dir / item_name
            dst = archive_dir / item_name
            if src.is_file():
                safe_write_bytes(dst, src.read_bytes(), [archive_dir])
            elif src.is_dir():
                for dp, _dns, fns in os.walk(src):
                    for fn in fns:
                        sf = Path(dp) / fn
                        rel = sf.relative_to(src)
                        safe_write_bytes(dst / rel, sf.read_bytes(), [archive_dir])
        set_readonly_tree(archive_dir)

    # Reset clean version-scoped folders for the new major version
    for clean_dir in ("specs", "development", "qa", "deployment", "maintenance", "emergency", "security"):
        target = hc_dir / clean_dir
        if target.exists():
            for dp, _dns, fns in os.walk(target):
                for fn in fns:
                    try:
                        (Path(dp) / fn).unlink()
                    except OSError:
                        pass
    _create_version_dirs(hc_dir)

    ver_tag = re.sub(r"[^a-z0-9]+", "_", version_label.lower()).strip("_") or "vnext"
    new_ver_id = f"hc_ver_{ver_tag}_{uuid.uuid4().hex[:8]}"
    now = utc_now_iso()
    new_meta = {
        "schema_version": "1.0",
        "project_id": old_meta["project_id"],
        "project_slug": old_meta["project_slug"],
        "project_name": old_meta["project_name"],
        "version_id": new_ver_id,
        "version_label": version_label,
        "parent_version_id": old_ver_id,
        "version_status": "active",
        "inherit_prior_decisions_by_default": False,
        "inherited_decision_ids": inherited,
        "classification": old_meta["classification"],
        "approval_mode": old_meta["approval_mode"],
        "initialized_core_version": _core_version_str(),
        "created_utc": now,
        "updated_utc": now,
    }
    safe_write_bytes(hc_dir / "project.json", (json.dumps(new_meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [hc_dir])
    safe_write_bytes(
        hc_dir / "VERSION-HISTORY.md",
        (
            f"# Version History — {old_meta['project_name']} v{version_label} (`{new_ver_id}`)\n\n"
            f"- **Parent Version:** `{old_ver_id}`\n"
            f"- **Inherit Prior Decisions By Default:** `false`\n"
            f"- **Explicitly Inherited Decisions:** `{inherited}`\n\n"
            f"- `{now}` | Registered independent version `{version_label}`.\n"
        ).encode("utf-8"),
        [hc_dir],
    )

    append_event(
        z3,
        worktree=str(pdir),
        version_id=new_ver_id,
        actor_department="system",
        event_type="VERSION_REGISTERED",
        summary=f"Registered independent version '{version_label}' ({new_ver_id}) from parent {old_ver_id}.",
        payload={
            "version_id": new_ver_id,
            "version_label": version_label,
            "parent_version_id": old_ver_id,
            "version_status": "active",
            "inherited_decision_ids": inherited,
        },
        project_dir=pdir,
    )
    sync_snapshot(z3, pdir, quarantine_diverged=False)

    return {
        "project_id": old_meta["project_id"],
        "previous_version_id": old_ver_id,
        "previous_version_archived_to": str(archive_dir),
        "new_version_id": new_ver_id,
        "version_label": version_label,
        "inherit_prior_decisions_by_default": False,
        "inherited_decision_ids": inherited,
    }


def migrate_project(*, project_dir: str | Path, holocube_home: Path) -> dict[str, Any]:
    """Explicit SIRRP-journaled project metadata migration (never silently forced on core updates)."""
    pdir, meta = load_project_identity(project_dir)
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    core_ver = _core_version_str()

    journal = M1OperationJournal(
        project_dir=pdir,
        project_id=meta["project_id"],
        version_id=meta["version_id"],
        operation_class="bulk_refactor",
        idempotency="retry_with_key",
        what_was_attempted=f"Explicit project metadata migration to core {core_ver}",
        external_backup_snapshot_id=None,
        step_ids=[("ensure_dirs", True), ("update_project_meta", True), ("record_ledger", False)],
        stash_dirty=False,
    )
    try:
        journal.start_step("ensure_dirs")
        _create_version_dirs(pdir / ".holocube")
        journal.complete_step("ensure_dirs")

        journal.start_step("update_project_meta")
        meta["updated_utc"] = utc_now_iso()
        meta["initialized_core_version"] = core_ver
        safe_write_bytes(
            pdir / ".holocube" / "project.json",
            (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [pdir / ".holocube"],
        )
        journal.complete_step("update_project_meta")

        journal.start_step("record_ledger")
        if (z3 / "ledger" / "events.jsonl").exists():
            append_event(
                z3,
                worktree=str(pdir),
                version_id=meta["version_id"],
                actor_department="system",
                event_type="PROJECT_MIGRATED",
                summary=f"Explicit project migration verified for core {core_ver}.",
                payload={"core_version": core_ver},
                project_dir=pdir,
            )
        journal.complete_step("record_ledger")

        archived_journal = journal.complete_verified(
            [{"command": "project migrate", "exit_code": 0, "summary": f"Migrated and schema-validated for {core_ver}"}]
        )
    except Exception:
        journal.quarantine_failed("RECOVERY_FAILED_QUARANTINED")
        raise

    return {
        "project_id": meta["project_id"],
        "migrated_core_version": core_ver,
        "sirrp_journal_archived": str(archived_journal),
    }
