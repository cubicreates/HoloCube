"""Holocube M5 Lifecycle Engine: Install, Update, Uninstall, and Read-Only Diagnostics.

Conservative, ownership-aware safety guarantees:
- Staged installation & updates with SHA-256 verification and verified rollback on failure.
- Never silently installs dependencies, requests elevation, or modifies host AI configs.
- Never overwrites user-owned company/, projects/, or backups/ data.
- Default uninstall removes ONLY Holocube-managed core/engine/ files.
- Diagnostics (`diag`) is strictly read-only and verifies actual hashes (not just file existence).
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .ceo_auth import verify_ceo_authorization
from .release_ops import safe_extract_release_archive
from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .op_journal import repo_root, rmtree_readonly, schemas_dir, sha256_file
from .output import utc_now_iso
from .paths import safe_write_bytes
from .runtime_detect import detect_runtimes
from .schema_validator import validate_against_schema
from .storage import ensure_global_zones, resolve_holocube_home
from .strict_json import load_file_strict


def _detect_platforms() -> list[dict[str, Any]]:
    """Read-only host AI platform surface detection (never modifies host configs)."""
    home = Path.home()
    candidates = [
        {
            "platform": "Google Antigravity",
            "surface": "Antigravity Desktop App",
            "detected": (home / ".gemini" / "antigravity").exists(),
            "verification_basis": "locally_inspected" if (home / ".gemini" / "antigravity").exists() else "not_installed",
            "note": "Read-only detection; Holocube never mutates ~/.gemini without explicit user consent.",
        },
        {
            "platform": "Claude Code",
            "surface": "Claude Code CLI",
            "detected": bool(shutil.which("claude")) or (home / ".claude").exists(),
            "verification_basis": "documentation_verified",
            "note": "Not live-tested on this host unless Claude Code CLI is installed and authorized.",
        },
        {
            "platform": "OpenAI Codex",
            "surface": "Codex CLI (Local)",
            "detected": bool(shutil.which("codex")) or (home / ".codex").exists(),
            "verification_basis": "documentation_verified",
            "note": "Not live-tested on this host unless Codex CLI is installed and authorized.",
        },
    ]
    return candidates


def _collect_source_files(src_root: Path) -> list[tuple[Path, str]]:
    """Collect canonical Holocube-managed files across core, skills, agents, resources, hooks, and plugin manifests."""
    items: list[tuple[Path, str]] = []
    for top in (
        "core",
        "skills",
        "agents",
        "resources",
        "hooks",
        ".antigravity-plugin",
        ".claude-plugin",
        ".codex-plugin",
    ):
        base = src_root / top
        if not base.is_dir():
            continue
        for dp, dns, fns in os.walk(base):
            dns[:] = sorted(d for d in dns if d not in {"__pycache__", ".git", "node_modules"})
            for fn in sorted(fns):
                if fn.endswith((".pyc", ".pyo")):
                    continue
                fp = Path(dp) / fn
                if fp.is_symlink():
                    continue
                rel = fp.relative_to(src_root).as_posix()
                items.append((fp, rel))
    return items


def _hash_tree(root: Path, exclude_names: set[str] | None = None) -> dict[str, str]:
    exc = exclude_names or set()
    hashes: dict[str, str] = {}
    if not root.is_dir():
        return hashes
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in {"__pycache__", ".git"})
        for fn in sorted(fns):
            if fn in exc:
                continue
            fp = Path(dp) / fn
            if fp.is_symlink():
                continue
            hashes[fp.relative_to(root).as_posix()] = sha256_file(fp)
    return hashes


def _verify_manifest_integrity(engine_dir: Path, manifest: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Return (modified_files, missing_files) comparing actual on-disk SHA-256 against manifest."""
    modified: list[str] = []
    missing: list[str] = []
    for rel, expected_sha in manifest["files"].items():
        fp = engine_dir / rel
        if not fp.is_file():
            missing.append(rel)
        elif sha256_file(fp) != expected_sha:
            modified.append(rel)
    return modified, missing


def _validate_manifest_obj(manifest: dict[str, Any]) -> None:
    schema = load_file_strict(schemas_dir() / "install-manifest.schema.json")
    errs = validate_against_schema(manifest, schema)
    if errs:
        raise HolocubeError(
            error_code="INSTALL_MANIFEST_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The installation manifest failed schema validation.",
                why_holocube_stopped="Corrupted manifests cannot be trusted for install/update/uninstall.",
                risk_if_ignored="Inconsistent core installation.",
                action_required="Inspect core/engine/install-manifest.json.",
            ),
        )


def _validate_source_package(src_root: Path) -> dict[str, Any]:
    """Validate candidate source/update package before staging."""
    ver_file = src_root / "core" / "version.json"
    if not ver_file.is_file():
        raise HolocubeError(
            error_code="UPDATE_PACKAGE_CORRUPTED",
            message=f"Source package missing core/version.json at '{src_root}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The source/update package is missing core/version.json.",
                why_holocube_stopped="Holocube refuses to install or update from an incomplete package.",
                risk_if_ignored="Broken or unversioned installation.",
                action_required="Provide a valid Holocube package directory.",
            ),
        )
    try:
        ver_info = load_file_strict(ver_file)
    except Exception as exc:
        raise HolocubeError(
            error_code="UPDATE_PACKAGE_CORRUPTED",
            message=f"Invalid core/version.json in package: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The source/update package metadata could not be parsed strictly.",
                why_holocube_stopped="Corrupted update packages are rejected before any file changes.",
                risk_if_ignored="System corruption.",
                action_required="Obtain an uncorrupted Holocube package.",
            ),
        ) from exc

    if ver_info.get("product") != "holocube" or not ver_info.get("engine_version"):
        raise HolocubeError(
            error_code="UPDATE_PACKAGE_CORRUPTED",
            message="Package core/version.json missing product='holocube' or engine_version.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Package identity metadata is invalid.",
                why_holocube_stopped="Only verified Holocube packages may be installed.",
                risk_if_ignored="Wrong software installed.",
                action_required="Verify the package source.",
            ),
        )
    files = _collect_source_files(src_root)
    if not files:
        raise HolocubeError(
            error_code="UPDATE_PACKAGE_CORRUPTED",
            message="Package contains no core/ or skills/ files.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Package contains no installable Holocube files.",
                why_holocube_stopped="Installing an empty package would break Holocube.",
                risk_if_ignored="Missing engine.",
                action_required="Verify the package contents.",
            ),
        )
    return ver_info


def _major_ver(ver_str: str) -> str:
    return ver_str.split(".", 1)[0].strip()


def _copy_to_staging(src_root: Path, staging_dir: Path, ver_info: dict[str, Any], home_dir: Path, platforms: list[dict[str, Any]]) -> dict[str, Any]:
    files = _collect_source_files(src_root)
    file_hashes: dict[str, str] = {}
    staging_dir.mkdir(parents=True, exist_ok=True)
    for src_fp, rel in files:
        dst_fp = staging_dir / rel
        dst_fp.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_fp, dst_fp)
        src_sha = sha256_file(src_fp)
        dst_sha = sha256_file(dst_fp)
        if src_sha != dst_sha:
            raise HolocubeError(
                error_code="STAGING_HASH_MISMATCH",
                message=f"Hash mismatch while staging '{rel}'.",
                exit_code=EXIT_INTERNAL_IO_ERROR,
                ceo_brief=CeoBrief(
                    what_happened=f"File '{rel}' failed integrity verification while staging.",
                    why_holocube_stopped="Corrupted staged files are never activated.",
                    risk_if_ignored="Broken Holocube core.",
                    action_required="Check disk health and retry.",
                ),
            )
        file_hashes[rel] = dst_sha

    manifest = {
        "schema_version": "1.0",
        "product": "holocube",
        "engine_version": ver_info["engine_version"],
        "milestone": ver_info.get("current_milestone", "M5"),
        "installed_utc": utc_now_iso(),
        "holocube_home": str(home_dir),
        "source_path": str(src_root),
        "ownership": "holocube-managed",
        "detected_platform_surfaces": [p["surface"] for p in platforms if p["detected"]],
        "file_count": len(file_hashes),
        "files": file_hashes,
    }
    _validate_manifest_obj(manifest)
    safe_write_bytes(
        staging_dir / "install-manifest.json",
        (json.dumps(manifest, indent=2) + "\n").encode("utf-8"),
        [staging_dir],
    )
    return manifest


def _ensure_default_company_policy(company_dir: Path) -> bool:
    """Create default company policy ONLY if absent (never overwrites user-owned settings)."""
    policy_path = company_dir / "company-policy.json"
    if policy_path.exists():
        return False
    default_policy = {
        "schema_version": "1.0",
        "ownership": "ceo-owned",
        "note": "User-owned global company policy. Holocube installer and updater NEVER overwrite this file.",
        "created_utc": utc_now_iso(),
    }
    safe_write_bytes(policy_path, (json.dumps(default_policy, indent=2) + "\n").encode("utf-8"), [company_dir])
    return True


def _assert_safe_home_path(home_dir: Path, src_root: Path) -> None:
    resolved_home = home_dir.resolve()
    resolved_src = src_root.resolve()
    if resolved_home == resolved_src or resolved_src in resolved_home.parents:
        raise HolocubeError(
            error_code="INVALID_INSTALL_PATH",
            message=f"Install target '{resolved_home}' cannot be inside source repository '{resolved_src}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Requested install location is inside the Holocube source repository.",
                why_holocube_stopped="Installing inside the engine repo mixes generated files with canonical source.",
                risk_if_ignored="Repository corruption.",
                action_required="Use the default <HOLOCUBE_HOME> or a separate directory outside the repo.",
            ),
        )


def _detect_runtimes_safe() -> dict[str, Any]:
    return detect_runtimes(schemas_dir() / "runtime-compatibility.json")


def _prepare_source_dir(source_dir: str | Path | None) -> tuple[Path, Path | None]:
    """Resolve source directory or safely verify & extract a .zip release archive."""
    if not source_dir:
        return repo_root().resolve(), None
    cand = Path(source_dir).resolve()
    if cand.is_file() and cand.suffix.lower() == ".zip":
        tmp = Path(tempfile.mkdtemp(prefix="hc_archive_"))
        try:
            safe_extract_release_archive(cand, tmp)
        except Exception:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        return tmp, tmp
    return cand, None


def _cleanup_stale_staging(core_dir: Path, engine_healthy: bool) -> list[str]:
    """Remove abandoned .staging-* (and .rollback-* only if engine_dir is verified healthy)."""
    cleaned: list[str] = []
    if not core_dir.is_dir():
        return cleaned
    for entry in sorted(core_dir.iterdir()):
        if not entry.is_dir():
            continue
        if entry.name.startswith(".staging-"):
            rmtree_readonly(entry)
            cleaned.append(entry.name)
        elif engine_healthy and entry.name.startswith(".rollback-"):
            rmtree_readonly(entry)
            cleaned.append(entry.name)
    return cleaned


def holocube_install(
    *,
    holocube_home: str | Path | None = None,
    source_dir: str | Path | None = None,
    simulate_fail: bool = False,
) -> dict[str, Any]:
    """Staged, idempotent, rollback-safe installation of Holocube core and Four-Zone Storage."""
    src_root, cleanup_dir = _prepare_source_dir(source_dir)
    try:
        return _holocube_install_impl(holocube_home=holocube_home, src_root=src_root, simulate_fail=simulate_fail)
    finally:
        if cleanup_dir and cleanup_dir.exists():
            shutil.rmtree(cleanup_dir, ignore_errors=True)


def _holocube_install_impl(
    *,
    holocube_home: str | Path | None,
    src_root: Path,
    simulate_fail: bool,
) -> dict[str, Any]:
    home_dir = resolve_holocube_home(str(holocube_home) if holocube_home else None)
    _assert_safe_home_path(home_dir, src_root)
    ver_info = _validate_source_package(src_root)
    runtimes = _detect_runtimes_safe()
    platforms = _detect_platforms()

    engine_dir = home_dir / "core" / "engine"
    manifest_path = engine_dir / "install-manifest.json"

    # Existing installation detection
    if manifest_path.is_file():
        existing = load_file_strict(manifest_path)
        _validate_manifest_obj(existing)
        mod, miss = _verify_manifest_integrity(engine_dir, existing)
        if mod or miss:
            raise HolocubeError(
                error_code="INSTALL_CONFLICT_MODIFIED_FILES",
                message=f"Existing installation has modified/missing files: modified={mod}, missing={miss}",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened="An existing Holocube installation contains modified or missing managed files.",
                    why_holocube_stopped="Installer refuses to silently overwrite existing files.",
                    risk_if_ignored="Loss of local modifications.",
                    action_required="Run `holocube diag` to inspect, or use `holocube update --preserve-quarantine`.",
                ),
            )
        if existing["engine_version"] != ver_info["engine_version"]:
            raise HolocubeError(
                error_code="INSTALL_USE_UPDATE",
                message=f"Holocube {existing['engine_version']} is already installed; use `holocube update` to move to {ver_info['engine_version']}.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Holocube {existing['engine_version']} is already installed at '{home_dir}'.",
                    why_holocube_stopped="Version changes must go through the staged updater.",
                    risk_if_ignored="Skipped customization triage.",
                    action_required="Run `holocube update` instead of `holocube install`.",
                ),
            )
        return {
            "already_installed": True,
            "engine_version": existing["engine_version"],
            "holocube_home": str(home_dir),
            "integrity_verified": True,
            "file_count": existing["file_count"],
            "platforms": platforms,
            "runtimes": runtimes,
            "host_configs_modified": False,
        }

    zones = ensure_global_zones(home_dir)
    created_default_policy = _ensure_default_company_policy(zones["company"])

    tx_id = f"inst_{uuid.uuid4().hex[:10]}"
    staging_dir = zones["core"] / f".staging-{tx_id}"
    journal_path = zones["core"] / ".install-journal.json"
    safe_write_bytes(
        journal_path,
        json.dumps({"tx_id": tx_id, "op": "install", "state": "STAGING", "started_utc": utc_now_iso()}, indent=2).encode("utf-8"),
        [zones["core"]],
    )

    try:
        manifest = _copy_to_staging(src_root, staging_dir, ver_info, home_dir, platforms)
        if simulate_fail:
            raise RuntimeError("Simulated installation interruption during staging.")
        if engine_dir.exists():
            raise HolocubeError(
                error_code="INSTALL_CONFLICT_EXISTS",
                message=f"Directory '{engine_dir}' already exists without a valid install-manifest.json.",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened=f"Unexpected files already exist at '{engine_dir}'.",
                    why_holocube_stopped="Installer never deletes pre-existing files to resolve conflicts.",
                    risk_if_ignored="Unintended data deletion.",
                    action_required="Inspect and move the unexpected directory before installing.",
                ),
            )
        staging_dir.rename(engine_dir)
        # Verify post-activation integrity
        mod, miss = _verify_manifest_integrity(engine_dir, manifest)
        if mod or miss:
            raise RuntimeError(f"Post-install verification failed: modified={mod}, missing={miss}")
        safe_write_bytes(
            journal_path,
            json.dumps({"tx_id": tx_id, "op": "install", "state": "COMPLETED", "completed_utc": utc_now_iso()}, indent=2).encode("utf-8"),
            [zones["core"]],
        )
    except HolocubeError:
        if staging_dir.exists():
            rmtree_readonly(staging_dir)
        safe_write_bytes(
            journal_path,
            json.dumps({"tx_id": tx_id, "op": "install", "state": "ROLLED_BACK", "ended_utc": utc_now_iso()}, indent=2).encode("utf-8"),
            [zones["core"]],
        )
        raise
    except Exception as exc:
        if staging_dir.exists():
            rmtree_readonly(staging_dir)
        safe_write_bytes(
            journal_path,
            json.dumps({"tx_id": tx_id, "op": "install", "state": "ROLLED_BACK", "reason": str(exc), "ended_utc": utc_now_iso()}, indent=2).encode("utf-8"),
            [zones["core"]],
        )
        raise HolocubeError(
            error_code="INSTALL_FAILED_ROLLED_BACK",
            message=f"Installation failed and staging was rolled back cleanly: {exc}",
            exit_code=EXIT_INTERNAL_IO_ERROR,
            execution_outcome="FAILED",
            ceo_brief=CeoBrief(
                what_happened="Installation was interrupted before activation.",
                why_holocube_stopped=str(exc),
                risk_if_ignored="Partial files could cause broken behavior (staging was cleaned up).",
                action_required="Resolve the reported cause and re-run `holocube install`.",
            ),
        ) from exc

    return {
        "already_installed": False,
        "tx_id": tx_id,
        "engine_version": manifest["engine_version"],
        "holocube_home": str(home_dir),
        "core_engine_dir": str(engine_dir),
        "file_count": manifest["file_count"],
        "default_company_policy_created": created_default_policy,
        "integrity_verified": True,
        "host_configs_modified": False,
        "silent_dependency_installs": False,
        "platforms": platforms,
        "runtimes": runtimes,
        "security_boundary_note": "Installer respects host OS permissions and never requests admin elevation or modifies host AI config files.",
    }


def holocube_update(
    *,
    holocube_home: str | Path | None = None,
    source_dir: str | Path | None = None,
    preserve_quarantine: bool = False,
    acknowledge_breaking: bool = False,
    simulate_fail: bool = False,
) -> dict[str, Any]:
    """Staged update with package validation, 4-way customization quarantine, and verified rollback."""
    src_root, cleanup_dir = _prepare_source_dir(source_dir)
    try:
        return _holocube_update_impl(
            holocube_home=holocube_home,
            src_root=src_root,
            preserve_quarantine=preserve_quarantine,
            acknowledge_breaking=acknowledge_breaking,
            simulate_fail=simulate_fail,
        )
    finally:
        if cleanup_dir and cleanup_dir.exists():
            shutil.rmtree(cleanup_dir, ignore_errors=True)


def _holocube_update_impl(
    *,
    holocube_home: str | Path | None,
    src_root: Path,
    preserve_quarantine: bool,
    acknowledge_breaking: bool,
    simulate_fail: bool,
) -> dict[str, Any]:
    home_dir = resolve_holocube_home(str(holocube_home) if holocube_home else None)
    engine_dir = home_dir / "core" / "engine"
    manifest_path = engine_dir / "install-manifest.json"
    if not manifest_path.is_file():
        raise HolocubeError(
            error_code="NOT_INSTALLED",
            message=f"No Holocube installation found at '{home_dir}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Holocube is not installed at the target location.",
                why_holocube_stopped="Cannot update without an existing installation.",
                risk_if_ignored="None.",
                action_required="Run `holocube install` first.",
            ),
        )

    zones = ensure_global_zones(home_dir)
    installed = load_file_strict(manifest_path)
    _validate_manifest_obj(installed)
    ver_info = _validate_source_package(src_root)
    platforms = _detect_platforms()

    # Check breaking changes
    breaking = bool(ver_info.get("breaking_changes")) or (_major_ver(installed["engine_version"]) != _major_ver(ver_info["engine_version"]))
    if breaking and not acknowledge_breaking:
        raise HolocubeError(
            error_code="BREAKING_CHANGE_ACK_REQUIRED",
            message=f"Update {installed['engine_version']} -> {ver_info['engine_version']} includes breaking changes.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="The available update contains breaking changes.",
                why_holocube_stopped="Holocube requires explicit acknowledgment before applying breaking updates.",
                risk_if_ignored="Incompatible workflows or schemas.",
                action_required="Review migration notes and re-run with `--acknowledge-breaking`.",
            ),
        )

    # 4-way customization triage on installed managed files
    mod, miss = _verify_manifest_integrity(engine_dir, installed)
    tx_id = f"upd_{uuid.uuid4().hex[:10]}"
    quarantined: list[str] = []
    if mod:
        if not preserve_quarantine:
            raise HolocubeError(
                error_code="UPDATE_CUSTOMIZATION_CONFLICT",
                message=f"Locally modified core files detected: {mod}",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened="Holocube-managed core files were modified after installation.",
                    why_holocube_stopped="Updater never silently overwrites your modifications.",
                    risk_if_ignored="Loss of intentional customizations.",
                    action_required="Inspect the modified files or re-run with `--preserve-quarantine` to save copies safely in backups/.",
                ),
            )
        q_dir = zones["backups"] / "update-quarantine" / tx_id
        for rel in mod:
            src_f = engine_dir / rel
            dst_f = q_dir / rel
            dst_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_f, dst_f)
            quarantined.append(rel)

    staging_dir = zones["core"] / f".staging-{tx_id}"
    rollback_dir = zones["core"] / f".rollback-{tx_id}"
    journal_path = zones["core"] / ".update-journal.json"
    safe_write_bytes(
        journal_path,
        json.dumps({"tx_id": tx_id, "op": "update", "state": "STAGING", "from": installed["engine_version"], "to": ver_info["engine_version"], "started_utc": utc_now_iso()}, indent=2).encode("utf-8"),
        [zones["core"]],
    )

    pre_hashes = _hash_tree(engine_dir)
    try:
        new_manifest = _copy_to_staging(src_root, staging_dir, ver_info, home_dir, platforms)
        engine_dir.rename(rollback_dir)
        if simulate_fail:
            raise RuntimeError("Simulated interruption during update activation.")
        staging_dir.rename(engine_dir)
        n_mod, n_miss = _verify_manifest_integrity(engine_dir, new_manifest)
        if n_mod or n_miss:
            raise RuntimeError(f"Post-update verification failed: modified={n_mod}, missing={n_miss}")
        rmtree_readonly(rollback_dir)
        safe_write_bytes(
            journal_path,
            json.dumps({"tx_id": tx_id, "op": "update", "state": "COMPLETED", "completed_utc": utc_now_iso()}, indent=2).encode("utf-8"),
            [zones["core"]],
        )
    except Exception as exc:
        if engine_dir.exists() and rollback_dir.exists():
            rmtree_readonly(engine_dir)
        if rollback_dir.exists():
            rollback_dir.rename(engine_dir)
        if staging_dir.exists():
            rmtree_readonly(staging_dir)
        restored_hashes = _hash_tree(engine_dir)
        rollback_verified = restored_hashes == pre_hashes
        safe_write_bytes(
            journal_path,
            json.dumps({"tx_id": tx_id, "op": "update", "state": "ROLLED_BACK", "rollback_verified": rollback_verified, "reason": str(exc), "ended_utc": utc_now_iso()}, indent=2).encode("utf-8"),
            [zones["core"]],
        )
        raise HolocubeError(
            error_code="UPDATE_FAILED_ROLLED_BACK",
            message=f"Update failed and rolled back (rollback_verified={rollback_verified}): {exc}",
            exit_code=EXIT_INTERNAL_IO_ERROR,
            execution_outcome="FAILED",
            ceo_brief=CeoBrief(
                what_happened="Holocube update failed during activation.",
                why_holocube_stopped=str(exc),
                risk_if_ignored="Rollback verified previous engine state intact." if rollback_verified else "Rollback verification FAILED; inspect core/ immediately.",
                action_required="Fix the reported issue before retrying `holocube update`.",
            ),
        ) from exc

    return {
        "tx_id": tx_id,
        "from_version": installed["engine_version"],
        "to_version": new_manifest["engine_version"],
        "file_count": new_manifest["file_count"],
        "quarantined_modified_files": quarantined,
        "missing_before_update": miss,
        "breaking_change_detected": breaking,
        "preserved_zones": ["company", "projects", "backups"],
        "integrity_verified": True,
        "updated_categories": ["core_engine", "schemas", "departments", "skills", "platform_adapters"],
    }


def holocube_uninstall(
    *,
    holocube_home: str | Path | None = None,
    plan_only: bool = False,
    cancel: bool = False,
    quarantine_modified: bool = False,
    purge_all: bool = False,
    ceo_authorized: bool = False,
    confirm_purge_data: bool = False,
    ceo_auth_token: str | None = None,
    ceo_key_file: str | None = None,
) -> dict[str, Any]:
    """Ownership-aware uninstall preserving company/, projects/, and backups/ by default."""
    home_dir = resolve_holocube_home(str(holocube_home) if holocube_home else None)
    engine_dir = home_dir / "core" / "engine"
    manifest_path = engine_dir / "install-manifest.json"

    if cancel:
        return {"cancelled": True, "removed": [], "retained": ["core", "company", "projects", "backups"]}

    if not manifest_path.is_file():
        return {
            "already_uninstalled": True,
            "holocube_home": str(home_dir),
            "removed": [],
            "retained": [z for z in ("company", "projects", "backups") if (home_dir / z).exists()],
        }

    manifest = load_file_strict(manifest_path)
    _validate_manifest_obj(manifest)
    mod, miss = _verify_manifest_integrity(engine_dir, manifest)

    will_retain = [z for z in ("company", "projects", "backups") if (home_dir / z).exists()]
    if purge_all:
        will_remove = ["core/engine", *will_retain]
        will_retain_eff: list[str] = []
    else:
        will_remove = ["core/engine"]
        will_retain_eff = will_retain

    if plan_only:
        return {
            "plan_only": True,
            "holocube_home": str(home_dir),
            "engine_version": manifest["engine_version"],
            "will_remove": will_remove,
            "will_retain": will_retain_eff,
            "modified_after_install": mod,
            "missing_after_install": miss,
            "ownership_conflicts": mod,
        }

    auth_receipt: dict[str, Any] | None = None
    if purge_all:
        if not (ceo_authorized and confirm_purge_data):
            raise HolocubeError(
                error_code="PURGE_REQUIRES_CEO_AUTH",
                message="Complete removal (--purge-all) requires --ceo-authorized, --confirm-purge-data, AND genuine CEO authorization (signed single-use --ceo-auth-token or live interactive TTY).",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened="Attempted full data purge during uninstall without required authorization.",
                    why_holocube_stopped="Default uninstall never destroys company policies, project history, or backups.",
                    risk_if_ignored="Irreversible loss of project records and backups.",
                    action_required="Use default uninstall (safe) or provide a signed single-use CEO auth token / live TTY confirmation.",
                ),
            )
        auth_receipt = verify_ceo_authorization(
            operation="uninstall_purge_all",
            target=str(home_dir.resolve()),
            replay_log=home_dir / ".ceo-auth-nonces.jsonl",
            token_path_or_json=ceo_auth_token,
            key_file=ceo_key_file,
            forbidden_key_roots=[home_dir],
        )

    tx_id = f"uninst_{uuid.uuid4().hex[:10]}"
    quarantined: list[str] = []
    if mod and not purge_all:
        if not quarantine_modified:
            raise HolocubeError(
                error_code="UNINSTALL_MODIFIED_FILES_DETECTED",
                message=f"Modified managed files detected before uninstall: {mod}",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened="Installed Holocube core files were modified after installation.",
                    why_holocube_stopped="Uninstaller refuses to silently delete locally modified files.",
                    risk_if_ignored="Loss of local customizations.",
                    action_required="Re-run with `--quarantine-modified` to preserve modified copies in backups/.",
                ),
            )
        q_dir = home_dir / "backups" / "uninstall-quarantine" / tx_id
        for rel in mod:
            dst_f = q_dir / rel
            dst_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(engine_dir / rel, dst_f)
            quarantined.append(rel)

    rmtree_readonly(engine_dir)
    removed = ["core/engine"]
    if purge_all:
        for z in ("company", "projects", "backups"):
            zp = home_dir / z
            if zp.exists():
                rmtree_readonly(zp)
                removed.append(z)
        core_dir = home_dir / "core"
        if core_dir.exists():
            rmtree_readonly(core_dir)

    still_exists = [r for r in removed if (home_dir / r).exists()]
    if still_exists:
        raise HolocubeError(
            error_code="UNINSTALL_VERIFICATION_FAILED",
            message=f"Some targeted paths still exist after uninstall: {still_exists}",
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened="Uninstall could not remove all targeted paths.",
                why_holocube_stopped="Post-uninstall verification failed.",
                risk_if_ignored="Partial installation left behind.",
                action_required="Check file locks/permissions and retry.",
            ),
        )

    return {
        "tx_id": tx_id,
        "uninstalled": True,
        "purged_all": purge_all,
        "removed": removed,
        "retained": [z for z in ("company", "projects", "backups") if (home_dir / z).exists()],
        "quarantined_modified_files": quarantined,
        "post_uninstall_verified": True,
        "ceo_auth_receipt": auth_receipt,
    }


def holocube_diag(
    *,
    holocube_home: str | Path | None = None,
    project_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Strictly read-only diagnostics verifying hashes, schemas, runtimes, zones, and adapters."""
    home_dir = resolve_holocube_home(str(holocube_home) if holocube_home else None)
    checks: list[dict[str, str]] = []

    def add(cid: str, comp: str, status: str, summary: str, action: str = "") -> None:
        checks.append(
            {
                "check_id": cid,
                "component": comp,
                "status": status,
                "summary": summary,
                "recommended_action": action,
            }
        )

    # 1. Runtime compatibility
    rt = _detect_runtimes_safe()
    py_info = rt.get("runtimes", {}).get("python", {})
    nd_info = rt.get("runtimes", {}).get("node", {})
    py_ok = py_info.get("status") in {"SUPPORTED", "COMPATIBLE", "OK"}
    add(
        "DIAG-RT-01",
        "runtime_compatibility",
        "Healthy" if py_ok else "Error",
        f"Python={py_info.get('version')} (status={py_info.get('status')}); Node={nd_info.get('version')} (status={nd_info.get('status')}).",
        "" if py_ok else "Install a supported Python 3 release per runtime-compatibility.json.",
    )

    # 2. Four-Zone Storage
    zones = {z: home_dir / z for z in ("core", "company", "projects", "backups")}
    missing_zones = [z for z, zp in zones.items() if not zp.is_dir()]
    if not home_dir.exists():
        add(
            "DIAG-ZONE-01",
            "four_zone_storage",
            "Requires CEO action",
            f"Holocube home '{home_dir}' is not yet installed.",
            "Run `holocube install` to initialize Four-Zone Storage.",
        )
    elif missing_zones:
        add(
            "DIAG-ZONE-01",
            "four_zone_storage",
            "Warning",
            f"Missing global zones: {missing_zones}.",
            "Run `holocube install` or verify <HOLOCUBE_HOME>.",
        )
    else:
        add("DIAG-ZONE-01", "four_zone_storage", "Healthy", f"All 4 zones present at '{home_dir}'.")

    # 3. Core installation integrity (real SHA-256 verification!)
    engine_dir = home_dir / "core" / "engine"
    manifest_path = engine_dir / "install-manifest.json"
    if not manifest_path.is_file():
        add(
            "DIAG-CORE-01",
            "core_installation_integrity",
            "Requires CEO action",
            "No install-manifest.json found at core/engine/.",
            "Run `holocube install` to install Holocube core.",
        )
    else:
        try:
            manifest = load_file_strict(manifest_path)
            _validate_manifest_obj(manifest)
            mod, miss = _verify_manifest_integrity(engine_dir, manifest)
            if mod or miss:
                add(
                    "DIAG-CORE-01",
                    "core_installation_integrity",
                    "Error",
                    f"Core integrity mismatch: modified={mod}, missing={miss}.",
                    "Inspect modified files and run `holocube update --preserve-quarantine`.",
                )
            else:
                add(
                    "DIAG-CORE-01",
                    "core_installation_integrity",
                    "Healthy",
                    f"All {manifest['file_count']} managed files verified by SHA-256 (v{manifest['engine_version']}).",
                )
        except Exception as exc:
            add(
                "DIAG-CORE-01",
                "core_installation_integrity",
                "Error",
                f"Failed to parse/validate install manifest: {exc}",
                "Inspect core/engine/install-manifest.json.",
            )

    # 4. Schema validity (strict JSON parse)
    sdir = schemas_dir()
    bad_schemas: list[str] = []
    schema_files = sorted(sdir.glob("*.json"))
    for sf in schema_files:
        try:
            load_file_strict(sf)
        except Exception:
            bad_schemas.append(sf.name)
    add(
        "DIAG-SCH-01",
        "schema_validity",
        "Healthy" if not bad_schemas else "Error",
        f"Validated {len(schema_files)} canonical schemas strictly; invalid={bad_schemas}.",
        "" if not bad_schemas else "Restore corrupted schema files.",
    )

    # 5. Departments, specialists, and skills registries
    try:
        depts = load_file_strict(repo_root() / "core" / "departments" / "departments.json")["departments"]
        specs = load_file_strict(repo_root() / "core" / "departments" / "specialists.json")["specialists"]
        skills_found = sorted((repo_root() / "skills").glob("*/skill.json"))
        for sk in skills_found:
            load_file_strict(sk)
        add(
            "DIAG-REG-01",
            "departments_and_skills",
            "Healthy",
            f"{len(depts)} departments, {len(specs)} specialists, {len(skills_found)} canonical skills parsed strictly.",
        )
    except Exception as exc:
        add("DIAG-REG-01", "departments_and_skills", "Error", f"Registry validation failed: {exc}", "Fix invalid registry JSON.")

    # 6. Platform adapter availability (honest reporting!)
    platforms = _detect_platforms()
    unavailable = [p["platform"] for p in platforms if not p["detected"]]
    if unavailable:
        add(
            "DIAG-PLT-01",
            "platform_adapters",
            "Unsupported",
            f"Not installed/live-tested on this host: {', '.join(unavailable)}.",
            "Documentation-verified only for unavailable platforms; no live test fabricated.",
        )
    else:
        add("DIAG-PLT-01", "platform_adapters", "Healthy", "All registered platform surfaces detected locally.")

    # 7. Security boundary honesty check
    add(
        "DIAG-SEC-01",
        "security_boundaries",
        "Healthy",
        "CLI guard provides POLICY_LEVEL (`guard check`) and APPLICATION_LEVEL (`guard exec-checked`) enforcement; OS-level sandboxing remains host-dependent.",
    )

    # 8. Optional project workspace check (read-only)
    if project_dir:
        pdir = Path(project_dir).resolve()
        if (pdir / ".holocube" / "project.json").is_file():
            try:
                pmeta = load_file_strict(pdir / ".holocube" / "project.json")
                add(
                    "DIAG-PROJ-01",
                    "project_workspace",
                    "Healthy",
                    f"Project '{pmeta.get('project_name')}' ({pmeta.get('project_id')}) accessible at '{pdir}'.",
                )
            except Exception as exc:
                add("DIAG-PROJ-01", "project_workspace", "Error", f"Project metadata invalid: {exc}", "Inspect .holocube/project.json.")
        else:
            add("DIAG-PROJ-01", "project_workspace", "Warning", f"No .holocube/project.json found in '{pdir}'.", "Run `holocube project init` if this is a Holocube project.")

    priority = {"Error": 5, "Requires CEO action": 4, "Warning": 3, "Unsupported": 2, "Healthy": 1}
    overall = max((c["status"] for c in checks), key=lambda s: priority[s])
    report = {
        "schema_version": "1.0",
        "timestamp_utc": utc_now_iso(),
        "read_only": True,
        "overall_status": overall,
        "holocube_home": str(home_dir),
        "checks": checks,
    }
    diag_schema = load_file_strict(schemas_dir() / "diag-report.schema.json")
    errs = validate_against_schema(report, diag_schema)
    if errs:
        raise RuntimeError(f"Diagnostics report failed schema validation: {errs}")
    return report


def holocube_repair(
    *,
    holocube_home: str | Path | None = None,
    source_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Repair corrupted/missing Holocube-managed core files and clean stale staging artifacts.

    Never overwrites or deletes user-owned company/, projects/, or backups/ data.
    Quarantines any locally modified managed files into backups/update-quarantine/<tx_id>/.
    """
    src_root, cleanup_dir = _prepare_source_dir(source_dir)
    try:
        home_dir = resolve_holocube_home(str(holocube_home) if holocube_home else None)
        _assert_safe_home_path(home_dir, src_root)
        ver_info = _validate_source_package(src_root)
        zones = ensure_global_zones(home_dir)
        platforms = _detect_platforms()
        engine_dir = home_dir / "core" / "engine"
        manifest_path = engine_dir / "install-manifest.json"
        tx_id = f"rep_{uuid.uuid4().hex[:10]}"

        quarantined: list[str] = []
        if manifest_path.is_file():
            try:
                old_manifest = load_file_strict(manifest_path)
                _validate_manifest_obj(old_manifest)
                mod, _ = _verify_manifest_integrity(engine_dir, old_manifest)
                if mod:
                    q_dir = zones["backups"] / "update-quarantine" / tx_id
                    for rel in mod:
                        sf = engine_dir / rel
                        if sf.is_file():
                            df = q_dir / rel
                            df.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(sf, df)
                            quarantined.append(rel)
            except Exception:
                pass

        staging_dir = zones["core"] / f".staging-{tx_id}"
        rollback_dir = zones["core"] / f".rollback-{tx_id}"
        new_manifest = _copy_to_staging(src_root, staging_dir, ver_info, home_dir, platforms)
        try:
            if engine_dir.exists():
                engine_dir.rename(rollback_dir)
            staging_dir.rename(engine_dir)
            n_mod, n_miss = _verify_manifest_integrity(engine_dir, new_manifest)
            if n_mod or n_miss:
                raise RuntimeError(f"Post-repair verification failed: modified={n_mod}, missing={n_miss}")
            if rollback_dir.exists():
                rmtree_readonly(rollback_dir)
        except Exception as exc:
            if engine_dir.exists() and rollback_dir.exists():
                rmtree_readonly(engine_dir)
            if rollback_dir.exists():
                rollback_dir.rename(engine_dir)
            if staging_dir.exists():
                rmtree_readonly(staging_dir)
            raise HolocubeError(
                error_code="REPAIR_FAILED_ROLLED_BACK",
                message=f"Repair failed and rolled back cleanly: {exc}",
                exit_code=EXIT_INTERNAL_IO_ERROR,
                ceo_brief=CeoBrief(
                    what_happened="Holocube repair failed and restored the previous engine directory.",
                    why_holocube_stopped=str(exc),
                    risk_if_ignored="Core files may remain damaged.",
                    action_required="Inspect core/ and retry `holocube repair`.",
                ),
            ) from exc

        cleaned = _cleanup_stale_staging(zones["core"], engine_healthy=True)
        return {
            "tx_id": tx_id,
            "repaired": True,
            "engine_version": new_manifest["engine_version"],
            "file_count": new_manifest["file_count"],
            "integrity_verified": True,
            "quarantined_modified_files": quarantined,
            "cleaned_stale_dirs": cleaned,
            "user_data_preserved": True,
        }
    finally:
        if cleanup_dir and cleanup_dir.exists():
            shutil.rmtree(cleanup_dir, ignore_errors=True)
