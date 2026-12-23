"""TOCTOU-hardened path canonicalization, reparse-point detection, and safe atomic writes."""

from __future__ import annotations

import os
import re
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)

WINDOWS_RESERVED_NAMES = frozenset(
    {"CON", "PRN", "AUX", "NUL"}
    | {f"COM{i}" for i in range(1, 10)}
    | {f"LPT{i}" for i in range(1, 10)}
)

CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")


@dataclass(frozen=True)
class ValidatedPath:
    """Validated path token bound to its authorized root and canonical resolution."""

    requested: str
    canonical_target: Path
    authorized_root: Path
    existed_at_validation: bool
    case_collision_detected: bool
    host_limitations: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "requested": self.requested,
            "canonical_target": str(self.canonical_target),
            "authorized_root": str(self.authorized_root),
            "existed_at_validation": self.existed_at_validation,
            "case_collision_detected": self.case_collision_detected,
            "host_limitations": self.host_limitations,
        }


def _host_race_limitations() -> list[str]:
    if os.name == "nt":
        return [
            "Windows NTFS lacks POSIX openat/O_NOFOLLOW directory-fd guarantees and POSIX parent-dir fsync; revalidation narrows TOCTOU windows but cannot eliminate kernel-level concurrent filesystem races.",
            "Windows NTFS is typically case-insensitive; case-only distinct filenames cannot coexist on standard NTFS volumes.",
        ]
    return [
        "User-space path revalidation narrows TOCTOU windows but cannot eliminate kernel-level concurrent filesystem races between separate processes."
    ]


def _is_unc_path(raw: str) -> bool:
    norm = raw.replace("/", "\\")
    return norm.startswith("\\\\") and not norm.startswith("\\\\?\\") or norm.upper().startswith("\\\\?\\UNC\\")


def _check_segment_safety(raw: str, allow_unc: bool) -> None:
    if not raw or not isinstance(raw, str):
        raise HolocubeError(
            error_code="INVALID_PATH",
            message="Path must be a non-empty string.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="An empty path was supplied.",
                why_holocube_stopped="Holocube cannot validate an empty filesystem path.",
                risk_if_ignored="Operations could default to an unintended directory.",
                action_required="Provide a valid target path.",
            ),
        )
    if CONTROL_CHAR_RE.search(raw):
        raise HolocubeError(
            error_code="INVALID_PATH_CONTROL_CHARS",
            message="Path contains null bytes or control characters.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="A path contained invisible control or null characters.",
                why_holocube_stopped="Control characters in paths are a common injection vector.",
                risk_if_ignored="Underlying OS APIs could truncate or misroute the path.",
                action_required="Remove control characters from the target path.",
            ),
        )
    if not allow_unc and _is_unc_path(raw):
        raise HolocubeError(
            error_code="UNC_PATH_BLOCKED",
            message=f"Network UNC path {raw!r} is blocked by default.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"The path '{raw}' points to a network UNC share.",
                why_holocube_stopped="Network shares have degraded lock and crash-durability guarantees.",
                risk_if_ignored="Ledger locks and atomic renames can fail silently across SMB/network mounts.",
                action_required="Use a local disk path or explicitly authorize UNC access if required.",
            ),
        )
    for part in Path(raw).parts:
        stem = part.split(".")[0].upper()
        if stem in WINDOWS_RESERVED_NAMES:
            raise HolocubeError(
                error_code="RESERVED_DEVICE_PATH",
                message=f"Path segment {part!r} is a reserved Windows device name.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"The path used a reserved OS device name ('{part}').",
                    why_holocube_stopped="Writing to device names like NUL or CON causes unpredictable hangs or data loss.",
                    risk_if_ignored="Operations could write into a device stream instead of a file.",
                    action_required="Choose a normal filename.",
                ),
            )


def _walk_check_reparse_points(candidate: Path) -> None:
    """Inspect every existing prefix of candidate (from root down) for symlinks or junctions."""
    parts = candidate.parts
    if not parts:
        return
    cur = Path(parts[0])
    for part in parts[1:]:
        cur = cur / part
        if not os.path.lexists(cur):
            break
        is_sym = os.path.islink(cur)
        is_junc = hasattr(os.path, "isjunction") and os.path.isjunction(cur)
        if is_sym or is_junc:
            kind = "NTFS junction" if is_junc else "symbolic link"
            raise HolocubeError(
                error_code="REPARSE_POINT_DETECTED",
                message=f"Blocked {kind} at {cur!s}.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Holocube detected a {kind} along the target path ({cur}).",
                    why_holocube_stopped="Symlinks and NTFS junctions can redirect writes outside authorized folders.",
                    risk_if_ignored="An operation intended for a project folder could overwrite external OS or user files.",
                    action_required="Use a direct non-linked directory path inside the authorized workspace.",
                ),
            )


def _is_within_root(target: Path, root: Path) -> bool:
    try:
        target_norm = Path(os.path.normcase(str(target)))
        root_norm = Path(os.path.normcase(str(root)))
        target_norm.relative_to(root_norm)
        return True
    except ValueError:
        return False


def _detect_case_collision(canonical_target: Path, requested_name: str) -> bool:
    parent = canonical_target.parent
    if not parent.is_dir():
        return False
    desired_low = requested_name.lower()
    try:
        for entry in os.listdir(parent):
            if entry.lower() == desired_low and entry != requested_name:
                return True
    except OSError:
        return False
    return False


def _check_engine_repo_guard(root: Path) -> None:
    cur = root
    while True:
        if (cur / ".holocube-engine-repo").exists():
            raise HolocubeError(
                error_code="ENGINE_REPO_GUARD_TRIGGERED",
                message=f"Customer project operation blocked inside Holocube engine repository ({cur}).",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"The directory '{cur}' is Holocube's own engine source repository.",
                    why_holocube_stopped="The .holocube-engine-repo guard prevents treating Holocube itself as a customer project.",
                    risk_if_ignored="Customer project files could pollute Holocube's canonical source repository.",
                    action_required="Run customer project commands inside a separate project workspace directory.",
                ),
            )
        if cur.parent == cur:
            break
        cur = cur.parent


def validate_path(
    target: str | Path,
    authorized_roots: Iterable[str | Path],
    *,
    allow_unc: bool = False,
    forbid_engine_repo: bool = False,
    allow_case_collision: bool = False,
) -> ValidatedPath:
    """Resolve and validate a target path against authorized roots with reparse & collision checks."""
    raw = str(target)
    _check_segment_safety(raw, allow_unc=allow_unc)

    roots_list = [Path(os.path.realpath(str(r))) for r in authorized_roots]
    if not roots_list:
        raise HolocubeError(
            error_code="NO_AUTHORIZED_ROOTS",
            message="At least one authorized root directory is required.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="No authorized boundary directory was provided.",
                why_holocube_stopped="Holocube never writes without an explicit boundary root.",
                risk_if_ignored="Unbounded path resolution could touch arbitrary files.",
                action_required="Specify a valid authorized root path.",
            ),
        )

    abs_candidate = Path(os.path.abspath(raw))
    _walk_check_reparse_points(abs_candidate)

    canonical_target = Path(os.path.realpath(abs_candidate))
    matched_root = next((r for r in roots_list if _is_within_root(canonical_target, r)), None)
    if matched_root is None:
        raise HolocubeError(
            error_code="PATH_OUTSIDE_AUTHORIZED_ROOT",
            message=f"Resolved path {canonical_target} escapes authorized roots.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"The path '{raw}' resolves outside authorized workspace boundaries.",
                why_holocube_stopped="Path traversal or external targets cannot be modified safely.",
                risk_if_ignored="Files outside the project or Holocube home could be overwritten.",
                action_required="Provide a path strictly inside the authorized project or Holocube directory.",
            ),
        )

    if forbid_engine_repo:
        _check_engine_repo_guard(matched_root)

    case_collision = _detect_case_collision(canonical_target, abs_candidate.name)
    if case_collision and not allow_case_collision:
        raise HolocubeError(
            error_code="CASE_COLLISION_DETECTED",
            message=f"Case-insensitive filename collision detected for {canonical_target}.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"A file with the same name in different letter casing already exists at '{canonical_target.parent}'.",
                why_holocube_stopped="Case-only filename differences behave inconsistently between Windows and Linux.",
                risk_if_ignored="One file could overwrite another when moving between OSes.",
                action_required="Use the exact existing casing or choose a distinct filename.",
            ),
        )

    return ValidatedPath(
        requested=raw,
        canonical_target=canonical_target,
        authorized_root=matched_root,
        existed_at_validation=os.path.lexists(canonical_target),
        case_collision_detected=case_collision,
        host_limitations=_host_race_limitations(),
    )


def revalidate_for_mutation(validated: ValidatedPath) -> ValidatedPath:
    """Re-verify path invariants immediately before mutation to detect TOCTOU swaps."""
    _walk_check_reparse_points(validated.canonical_target)
    current_real = Path(os.path.realpath(validated.canonical_target))
    if os.path.normcase(str(current_real)) != os.path.normcase(str(validated.canonical_target)):
        raise HolocubeError(
            error_code="TOCTOU_PATH_CHANGED",
            message="Target path canonical resolution changed between validation and mutation.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="A directory or link along the target path changed right before writing.",
                why_holocube_stopped="Holocube detected a potential TOCTOU filesystem race.",
                risk_if_ignored="Data could be written into a newly swapped symlink or junction target.",
                action_required="Inspect the target directory for unexpected links and retry.",
            ),
        )
    if os.path.lexists(current_real):
        st = os.lstat(current_real)
        if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
            raise HolocubeError(
                error_code="HARDLINK_TARGET_BLOCKED",
                message=f"Target file {current_real} has {st.st_nlink} hardlinks (>1); mutation refused.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened="The target file is hardlinked to another location on disk.",
                    why_holocube_stopped="Modifying a multi-hardlink file can alter external files unexpectedly.",
                    risk_if_ignored="Protected files outside the workspace could be modified indirectly.",
                    action_required="Remove the extra hardlink or write to an independent file.",
                ),
            )
    return validated


def safe_write_bytes(
    target: str | Path,
    data: bytes,
    authorized_roots: Iterable[str | Path],
    *,
    forbid_engine_repo: bool = False,
) -> ValidatedPath:
    """TOCTOU-revalidated atomic temp-file write + fsync + replace."""
    validated = validate_path(target, authorized_roots, forbid_engine_repo=forbid_engine_repo)
    revalidate_for_mutation(validated)

    parent = validated.canonical_target.parent
    parent.mkdir(parents=True, exist_ok=True)
    revalidate_for_mutation(validated)

    fd, tmp_name = tempfile.mkstemp(prefix=".hc_tmp_", dir=str(parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        revalidate_for_mutation(validated)
        os.replace(tmp_path, validated.canonical_target)
        if os.name != "nt" and hasattr(os, "O_DIRECTORY"):
            dir_fd = os.open(str(parent), os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
    return validated
