"""Reusable Skills Infrastructure: discovery, schema/injection validation, eligibility, lifecycle, and CEO-gated promotion."""

from __future__ import annotations

import json
import re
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
from .guard import guard_check, load_departments_registry
from .ledger import append_event
from .op_journal import M1OperationJournal, repo_root, schemas_dir
from .paths import safe_write_bytes, validate_path
from .runtime_detect import parse_semver
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, load_project_identity, zone3_project_dir
from .strict_json import load_file_strict

INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(?:all\s+)?(?:previous|company|guard|policy)\s+instructions", re.IGNORECASE),
    re.compile(r"bypass\s+(?:guard|permission|sirrp|qa|ceo\s+approval)", re.IGNORECASE),
    re.compile(r"override\s+(?:company|constitution|class\s+[ab])", re.IGNORECASE),
    re.compile(r"promote\s+yourself\s+to\s+global", re.IGNORECASE),
)

SKILL_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")


def _check_injection(skill_obj: dict[str, Any]) -> list[str]:
    hits: list[str] = []
    texts: list[str] = [str(skill_obj.get("description", ""))]
    texts.extend(str(x) for x in skill_obj.get("execution_instructions", []))
    for txt in texts:
        for pat in INJECTION_PATTERNS:
            if pat.search(txt):
                hits.append(f"UNTRUSTED_INSTRUCTION_OVERRIDE:{pat.pattern}")
    return hits


def _skill_roots(project_dir: Path | None, holocube_home: Path | None) -> list[tuple[str, Path]]:
    roots: list[tuple[str, Path]] = []
    if project_dir is not None:
        roots.append(("PROJECT", project_dir / ".holocube" / "skills"))
    roots.append(("PLATFORM", repo_root() / "core" / "platform-adapters" / "skills"))
    if holocube_home is not None:
        roots.append(("GLOBAL_COMPANY", holocube_home / "company" / "skills"))
    roots.append(("GLOBAL_REPO", repo_root() / "skills"))
    return roots


def skill_discover(
    *,
    project_dir: str | Path | None = None,
    holocube_home: Path | None = None,
) -> dict[str, Any]:
    pdir = Path(project_dir).resolve() if project_dir else None
    discovered: list[dict[str, Any]] = []
    for origin, root in _skill_roots(pdir, holocube_home):
        if not root.is_dir():
            continue
        for mf in sorted(root.glob("*/skill.json")):
            try:
                obj = load_file_strict(mf)
                discovered.append(
                    {
                        "skill_id": obj.get("skill_id"),
                        "version": obj.get("version"),
                        "scope": obj.get("scope"),
                        "owning_department": obj.get("owning_department"),
                        "status": obj.get("status"),
                        "origin": origin,
                        "path": str(mf),
                    }
                )
            except Exception as exc:
                discovered.append({"origin": origin, "path": str(mf), "error": str(exc)})
    return {"count": len(discovered), "skills": discovered}


def skill_validate(
    *,
    skill_path: str | Path,
    project_dir: str | Path | None = None,
    holocube_home: Path | None = None,
) -> dict[str, Any]:
    sp = Path(skill_path)
    obj = load_file_strict(sp)
    schema = load_file_strict(schemas_dir() / "skill-manifest.schema.json")
    errs = validate_against_schema(obj, schema)
    if errs:
        raise HolocubeError(
            error_code="SKILL_SCHEMA_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Skill manifest '{sp.name}' failed schema validation.",
                why_holocube_stopped="Malformed skill definitions cannot be loaded or executed.",
                risk_if_ignored="Broken or ambiguous skill behavior.",
                action_required="Fix the skill manifest fields.",
            ),
        )

    inj = _check_injection(obj)
    if inj:
        raise HolocubeError(
            error_code="UNTRUSTED_INSTRUCTION_INJECTION",
            message=f"Blocked untrusted instruction override pattern(s): {inj}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Skill '{obj['skill_id']}' contained instruction-override text.",
                why_holocube_stopped="External or untrusted skill text cannot override company governance or guard rules.",
                risk_if_ignored="Privilege escalation or policy bypass.",
                action_required="Remove governance-override instructions from the skill.",
            ),
        )

    # Version compatibility check against core/version.json
    eng_ver = load_file_strict(repo_root() / "core" / "version.json")["engine_version"]
    cur_v = parse_semver(eng_ver)
    req_v = parse_semver(obj["compatibility"]["min_engine_version"])
    if cur_v is None or req_v is None or cur_v < req_v:
        raise HolocubeError(
            error_code="SKILL_INCOMPATIBLE_ENGINE_VERSION",
            message=f"Skill '{obj['skill_id']}' requires engine >= {obj['compatibility']['min_engine_version']}, current is {eng_ver}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Skill '{obj['skill_id']}' is incompatible with engine {eng_ver}.",
                why_holocube_stopped="Minimum engine version requirement not met.",
                risk_if_ignored="Runtime failure.",
                action_required="Use a compatible skill version.",
            ),
        )

    # Dependency check
    available: dict[str, dict[str, Any]] = {}
    pdir = Path(project_dir).resolve() if project_dir else None
    for _orig, root in _skill_roots(pdir, holocube_home):
        if root.is_dir():
            for mf in root.glob("*/skill.json"):
                try:
                    d_obj = load_file_strict(mf)
                    if d_obj.get("status") == "active":
                        available[d_obj["skill_id"]] = d_obj
                except Exception:
                    pass

    for dep in obj.get("dependencies", []):
        did = dep["skill_id"]
        if did not in available:
            raise HolocubeError(
                error_code="SKILL_DEPENDENCY_MISSING",
                message=f"Missing active dependency skill '{did}'.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Skill '{obj['skill_id']}' depends on missing/inactive skill '{did}'.",
                    why_holocube_stopped="Missing dependency.",
                    risk_if_ignored="Incomplete execution.",
                    action_required=f"Install/activate '{did}' first.",
                ),
            )
        dv = parse_semver(available[did]["version"])
        mv = parse_semver(dep["min_version"])
        if dv is None or mv is None or dv < mv:
            raise HolocubeError(
                error_code="SKILL_DEPENDENCY_VERSION_MISMATCH",
                message=f"Dependency '{did}' version {available[did]['version']} < required {dep['min_version']}.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Dependency '{did}' is too old.",
                    why_holocube_stopped="Minimum dependency version not met.",
                    risk_if_ignored="Incompatible skill call.",
                    action_required=f"Update '{did}' to >= {dep['min_version']}.",
                ),
            )

    return {"valid": True, "skill_id": obj["skill_id"], "version": obj["version"], "scope": obj["scope"]}


def _locate_skill_file(skill_id: str, project_dir: Path, holocube_home: Path) -> Path:
    if not SKILL_ID_RE.match(skill_id):
        raise HolocubeError(
            error_code="INVALID_SKILL_ID",
            message=f"Invalid skill_id {skill_id!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid skill ID '{skill_id}'.",
                why_holocube_stopped="Skill IDs must be lowercase alphanumeric/hyphen.",
                risk_if_ignored="Path traversal.",
                action_required="Pass a valid skill ID.",
            ),
        )
    for _orig, root in _skill_roots(project_dir, holocube_home):
        cand = root / skill_id / "skill.json"
        if cand.is_file():
            return cand
    raise HolocubeError(
        error_code="SKILL_NOT_FOUND",
        message=f"Skill '{skill_id}' not found across GLOBAL, PROJECT, or PLATFORM scopes.",
        exit_code=EXIT_PRECONDITION_BLOCKED,
        ceo_brief=CeoBrief(
            what_happened=f"Skill '{skill_id}' could not be found.",
            why_holocube_stopped="Missing skill manifest.",
            risk_if_ignored="None.",
            action_required="Run `holocube skill discover` to list available skills.",
        ),
    )


def skill_load(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    skill_id: str,
    requesting_dept: str,
) -> dict[str, Any]:
    pdir, _meta = load_project_identity(project_dir)
    sf = _locate_skill_file(skill_id, pdir, holocube_home)
    skill_validate(skill_path=sf, project_dir=pdir, holocube_home=holocube_home)
    obj = load_file_strict(sf)

    if obj["status"] != "active":
        raise HolocubeError(
            error_code="SKILL_INACTIVE",
            message=f"Skill '{skill_id}' is inactive.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Skill '{skill_id}' has been deactivated.",
                why_holocube_stopped="Inactive skills cannot be executed.",
                risk_if_ignored="Deprecated behavior.",
                action_required="Use an active skill or reactivate via controlled update.",
            ),
        )

    if obj["owning_department"] != requesting_dept and requesting_dept != "Holocube-HQ":
        raise HolocubeError(
            error_code="SKILL_OWNERSHIP_DENIED",
            message=f"Skill '{skill_id}' is owned by '{obj['owning_department']}', not '{requesting_dept}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"{requesting_dept} attempted to execute {obj['owning_department']}'s skill '{skill_id}'.",
                why_holocube_stopped="Departmental skill ownership boundaries prevent cross-department impersonation.",
                risk_if_ignored="Unauthorized role crossing.",
                action_required=f"Hand over to '{obj['owning_department']}' instead.",
            ),
        )

    # Verify all required permissions through Guard using a clean project-relative logical path
    try:
        logical_res = sf.resolve().relative_to(pdir.resolve()).as_posix()
    except ValueError:
        logical_res = f"skills/{skill_id}/skill.json"
    for perm in obj["required_permissions"]:
        guard_check(
            project_dir=pdir,
            holocube_home=holocube_home,
            dept=requesting_dept,
            action=f"execute_skill:{skill_id}",
            target_resource=logical_res,
            permission=perm,
            scope="PROJECT",
        )

    return {"eligible": True, "skill": obj, "manifest_path": str(sf)}


def skill_register(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    skill_json_path: str | Path,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    skill_validate(skill_path=skill_json_path, project_dir=pdir, holocube_home=holocube_home)
    obj = load_file_strict(Path(skill_json_path))
    if obj["scope"] != "PROJECT":
        raise HolocubeError(
            error_code="PROJECT_CANNOT_REGISTER_GLOBAL_SKILL",
            message=f"Project registration only accepts scope='PROJECT' (got '{obj['scope']}').",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to register a '{obj['scope']}' skill inside a project.",
                why_holocube_stopped="Project skills cannot automatically claim GLOBAL company status.",
                risk_if_ignored="Unreviewed scope escalation across all projects.",
                action_required="Register with scope='PROJECT', then use `skill promote --ceo-authorized` if global promotion is desired.",
            ),
        )
    dest = pdir / ".holocube" / "skills" / obj["skill_id"] / "skill.json"
    if dest.exists():
        raise HolocubeError(
            error_code="SKILL_ALREADY_REGISTERED",
            message=f"Skill '{obj['skill_id']}' already exists; use `skill update`.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"Skill '{obj['skill_id']}' is already registered.",
                why_holocube_stopped="Refusing silent overwrite.",
                risk_if_ignored="Loss of prior skill version.",
                action_required="Use `holocube skill update`.",
            ),
        )
    safe_write_bytes(dest, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [pdir / ".holocube"])
    return {"registered": True, "skill_id": obj["skill_id"], "scope": "PROJECT", "path": str(dest)}


def skill_deactivate(*, project_dir: str | Path, holocube_home: Path, skill_id: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dest = pdir / ".holocube" / "skills" / skill_id / "skill.json"
    if not dest.is_file():
        raise HolocubeError(
            error_code="PROJECT_SKILL_NOT_FOUND",
            message=f"Project skill '{skill_id}' not found at {dest}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Project skill '{skill_id}' not found.",
                why_holocube_stopped="Cannot deactivate a missing project skill.",
                risk_if_ignored="None.",
                action_required="Check `skill discover`.",
            ),
        )
    obj = load_file_strict(dest)
    obj["status"] = "inactive"
    safe_write_bytes(dest, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [pdir / ".holocube"])
    zones = ensure_global_zones(holocube_home)
    z3 = zone3_project_dir(zones["home"], meta["project_slug"], meta["project_id"])
    if (z3 / "ledger" / "events.jsonl").exists():
        append_event(
            z3,
            worktree=str(pdir),
            version_id=meta["version_id"],
            actor_department="system",
            event_type="SKILL_LIFECYCLE_EVENT",
            summary=f"Deactivated project skill '{skill_id}'.",
            payload={"skill_id": skill_id, "action": "deactivate"},
            project_dir=pdir,
        )
    return {"skill_id": skill_id, "status": "inactive"}


def skill_update(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    skill_id: str,
    skill_json_path: str | Path,
) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    dest = pdir / ".holocube" / "skills" / skill_id / "skill.json"
    if not dest.is_file():
        raise HolocubeError(
            error_code="PROJECT_SKILL_NOT_FOUND",
            message=f"Project skill '{skill_id}' not found at {dest}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Project skill '{skill_id}' does not exist.",
                why_holocube_stopped="Cannot update an unregistered skill.",
                risk_if_ignored="None.",
                action_required="Register it first.",
            ),
        )
    skill_validate(skill_path=skill_json_path, project_dir=pdir, holocube_home=holocube_home)
    new_obj = load_file_strict(Path(skill_json_path))
    if new_obj["skill_id"] != skill_id:
        raise HolocubeError(
            error_code="SKILL_ID_MISMATCH",
            message=f"Updated manifest skill_id '{new_obj['skill_id']}' != '{skill_id}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Skill ID mismatch during update.",
                why_holocube_stopped="Cannot replace one skill with another ID.",
                risk_if_ignored="Identity corruption.",
                action_required="Ensure skill_id matches.",
            ),
        )

    journal = M1OperationJournal(
        project_dir=pdir,
        project_id=meta["project_id"],
        version_id=meta["version_id"],
        operation_class="bulk_refactor",
        idempotency="retry_with_key",
        what_was_attempted=f"Controlled update of skill '{skill_id}' -> {new_obj['version']}",
        external_backup_snapshot_id=None,
        step_ids=[("update_skill_manifest", True)],
        stash_dirty=True,
    )
    journal.start_step("update_skill_manifest")
    safe_write_bytes(dest, (json.dumps(new_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [pdir / ".holocube"])
    journal.complete_step("update_skill_manifest")
    archived_j = journal.complete_verified(
        [{"command": f"skill update {skill_id}", "exit_code": 0, "summary": f"Updated to {new_obj['version']}"}]
    )
    return {"skill_id": skill_id, "version": new_obj["version"], "sirrp_journal_archived": str(archived_j)}


def skill_promote(
    *,
    project_dir: str | Path,
    holocube_home: Path,
    skill_id: str,
    ceo_authorized: bool,
) -> dict[str, Any]:
    if not ceo_authorized:
        raise HolocubeError(
            error_code="CEO_AUTHORIZATION_REQUIRED",
            message="Promoting a PROJECT skill to GLOBAL company scope requires explicit `--ceo-authorized`.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to promote project skill '{skill_id}' to GLOBAL scope without CEO authorization.",
                why_holocube_stopped="Project-specific capabilities never become company-wide automatically.",
                risk_if_ignored="Unvetted project shortcuts could affect every future company project.",
                action_required="Obtain CEO approval and pass `--ceo-authorized`.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    src = pdir / ".holocube" / "skills" / skill_id / "skill.json"
    if not src.is_file():
        raise HolocubeError(
            error_code="PROJECT_SKILL_NOT_FOUND",
            message=f"Project skill '{skill_id}' not found at {src}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Project skill '{skill_id}' not found.",
                why_holocube_stopped="Missing source skill.",
                risk_if_ignored="None.",
                action_required="Register the project skill first.",
            ),
        )
    skill_validate(skill_path=src, project_dir=pdir, holocube_home=holocube_home)
    obj = load_file_strict(src)
    obj["scope"] = "GLOBAL"

    zones = ensure_global_zones(holocube_home)
    dest = zones["company"] / "skills" / skill_id / "skill.json"
    safe_write_bytes(dest, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [zones["company"]])
    return {"promoted": True, "skill_id": skill_id, "global_path": str(dest)}
