"""Holocube M10 Release Engineering: Reproducible RC Packaging & Supply-Chain Verification.

Guarantees:
- Deterministic, reproducible ZIP archives (fixed ZipInfo timestamps, sorted POSIX paths).
- Zero third-party dependencies (Python standard library only).
- Strict secret and personal-host-path leak scanning before packaging and during verification.
- Strict path-traversal and symlink rejection when verifying or extracting release archives.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import zipfile
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .op_journal import repo_root, schemas_dir, sha256_file
from .paths import safe_write_bytes
from .schema_validator import validate_against_schema
from .strict_json import load_file_strict

REPRODUCIBLE_ZIP_DT = (2026, 1, 1, 0, 0, 0)
REPRODUCIBLE_ZIP_ISO = "2026-01-01T00:00:00Z"

_LEAK_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "openai_like_secret_key"),
    (re.compile(r"ghp_[A-Za-z0-9]{20,}"), "github_pat"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "aws_access_key"),
    (re.compile(r"-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----"), "private_key_material"),
    (re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9_.-]+"), "personal_windows_user_path"),
    (re.compile(r"/Users/[A-Za-z0-9_.-]+/"), "personal_macos_user_path"),
    (re.compile(r"D:\\Github\\RocketSingh", re.IGNORECASE), "legacy_workspace_path"),
]

_ROOT_INCLUDE_FILES = (
    "README.md",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "LICENSE",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "docs/START-HERE.md",
    "docs/GETTING-STARTED.md",
    "docs/HARNESSES.md",
    "docs/CLI-REFERENCE.md",
    "docs/HOLOCUBE-v1.0-RELEASE-NOTES.md",
    "docs/HOLOCUBE-v1.0-QUICK-START.md",
    "docs/assets/install-antigravity.svg",
    "docs/assets/install-claude-code.svg",
    "docs/assets/install-codex.svg",
    "docs/assets/how-holocube-works.svg",
)


def _scan_bytes_for_leaks(data: bytes, rel_path: str) -> list[str]:
    text = data.decode("utf-8", errors="ignore")
    hits: list[str] = []
    for pat, label in _LEAK_PATTERNS:
        if pat.search(text):
            hits.append(f"{rel_path}:{label}")
    return hits


def _assert_safe_zip_member_name(name: str) -> str:
    if "\x00" in name:
        raise HolocubeError(
            error_code="ARCHIVE_PATH_TRAVERSAL",
            message=f"Archive entry contains null byte: {name!r}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Release archive contains a malformed filename with a null byte.",
                why_holocube_stopped="Rejected to prevent path injection.",
                risk_if_ignored="Arbitrary file overwrite.",
                action_required="Discard the untrusted archive.",
            ),
        )
    norm = name.replace("\\", "/")
    if norm.startswith("/") or re.match(r"^[A-Za-z]:", norm):
        raise HolocubeError(
            error_code="ARCHIVE_PATH_TRAVERSAL",
            message=f"Archive entry uses absolute or drive-qualified path: '{name}'",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Release archive contains absolute path '{name}'.",
                why_holocube_stopped="Archives must only contain relative paths.",
                risk_if_ignored="Arbitrary file write outside the installation directory.",
                action_required="Discard the malicious or corrupted archive.",
            ),
        )
    parts = [p for p in norm.split("/") if p]
    if any(p in ("..", ".") for p in parts):
        raise HolocubeError(
            error_code="ARCHIVE_PATH_TRAVERSAL",
            message=f"Archive entry contains path traversal segment: '{name}'",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Release archive contains path traversal entry '{name}'.",
                why_holocube_stopped="Rejected to prevent Zip Slip directory traversal.",
                risk_if_ignored="Files could be written outside the staging directory.",
                action_required="Discard the malicious archive.",
            ),
        )
    return "/".join(parts)


def _assert_not_zip_symlink(info: zipfile.ZipInfo) -> None:
    mode = (info.external_attr >> 16) & 0o170000
    if mode == stat.S_IFLNK:
        raise HolocubeError(
            error_code="ARCHIVE_SYMLINK_FORBIDDEN",
            message=f"Archive entry '{info.filename}' is a symbolic link.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Release archive contains a symlink entry '{info.filename}'.",
                why_holocube_stopped="Symlinks in release archives are forbidden to prevent symlink escape attacks.",
                risk_if_ignored="Files could be redirected outside the install boundary.",
                action_required="Use an official Holocube release archive.",
            ),
        )


def _collect_release_files(src_root: Path) -> list[tuple[Path, str]]:
    items: list[tuple[Path, str]] = []
    seen: set[str] = set()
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
            dns[:] = sorted(d for d in dns if d not in {"__pycache__", ".git", "node_modules", ".pytest_cache"})
            for fn in sorted(fns):
                if fn.endswith((".pyc", ".pyo", ".tmp", ".bak")):
                    continue
                fp = Path(dp) / fn
                if fp.is_symlink():
                    continue
                rel = fp.relative_to(src_root).as_posix()
                if rel not in seen:
                    seen.add(rel)
                    items.append((fp, rel))
    for rel in _ROOT_INCLUDE_FILES:
        fp = src_root / rel
        if fp.is_file() and not fp.is_symlink() and rel not in seen:
            seen.add(rel)
            items.append((fp, rel))
    items.sort(key=lambda pair: pair[1])
    return items


def release_build(
    *,
    output_dir: str | Path,
    source_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Build a reproducible Holocube release candidate archive, manifest, and SHA256SUMS.txt."""
    src_root = Path(source_dir).resolve() if source_dir else repo_root().resolve()
    out_dir = Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    ver_path = src_root / "core" / "version.json"
    if not ver_path.is_file():
        raise HolocubeError(
            error_code="RELEASE_SOURCE_INVALID",
            message=f"Missing core/version.json at '{src_root}'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Release build source is missing core/version.json.",
                why_holocube_stopped="Cannot determine canonical release version.",
                risk_if_ignored="Unversioned release artifact.",
                action_required="Point release build at a valid Holocube source tree.",
            ),
        )
    ver_info = load_file_strict(ver_path)
    version = str(ver_info["engine_version"])
    milestone = str(ver_info.get("current_milestone", "M10"))
    archive_name = f"holocube-{version}.zip"
    archive_path = out_dir / archive_name

    files = _collect_release_files(src_root)
    if not files:
        raise HolocubeError(
            error_code="RELEASE_SOURCE_EMPTY",
            message="No canonical release files found.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="No release files were collected.",
                why_holocube_stopped="Refusing to build an empty release archive.",
                risk_if_ignored="Broken release artifact.",
                action_required="Check source repository structure.",
            ),
        )

    file_hashes: dict[str, str] = {}
    leak_hits: list[str] = []
    # Build deterministic ZIP archive
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for fp, rel in files:
            data = fp.read_bytes()
            leak_hits.extend(_scan_bytes_for_leaks(data, rel))
            file_hashes[rel] = hashlib.sha256(data).hexdigest()
            zi = zipfile.ZipInfo(filename=rel, date_time=REPRODUCIBLE_ZIP_DT)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o100644 << 16
            zf.writestr(zi, data)

    if leak_hits:
        archive_path.unlink(missing_ok=True)
        raise HolocubeError(
            error_code="RELEASE_SECRET_OR_PATH_LEAK",
            message=f"Release build blocked due to secret or personal host path matches: {leak_hits[:10]}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Release scan detected potential secrets or personal host paths in release files.",
                why_holocube_stopped="Holocube never packages credentials or personal paths into a release archive.",
                risk_if_ignored="Secret exposure in distributed release artifacts.",
                action_required="Remove the flagged content and rebuild the release.",
            ),
        )

    archive_sha = sha256_file(archive_path)
    archive_size = archive_path.stat().st_size

    manifest = {
        "schema_version": "1.0",
        "product": "holocube",
        "release_version": version,
        "milestone": milestone,
        "archive_name": archive_name,
        "archive_sha256": archive_sha,
        "archive_size_bytes": archive_size,
        "reproducible_zip_timestamp": REPRODUCIBLE_ZIP_ISO,
        "secret_and_path_scan_clean": True,
        "file_count": len(file_hashes),
        "files": file_hashes,
    }
    schema = load_file_strict(schemas_dir() / "release-manifest.schema.json")
    errs = validate_against_schema(manifest, schema)
    if errs:
        raise HolocubeError(
            error_code="RELEASE_MANIFEST_INVALID",
            message="; ".join(errs),
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Generated release manifest failed schema validation.",
                why_holocube_stopped="Invalid release manifests cannot be trusted.",
                risk_if_ignored="Corrupted release metadata.",
                action_required="Inspect release-manifest.schema.json.",
            ),
        )

    manifest_path = out_dir / "release-manifest.json"
    safe_write_bytes(manifest_path, (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"), [out_dir])
    manifest_sha = sha256_file(manifest_path)

    sums_path = out_dir / "SHA256SUMS.txt"
    sums_text = f"{archive_sha}  {archive_name}\n{manifest_sha}  release-manifest.json\n"
    safe_write_bytes(sums_path, sums_text.encode("utf-8"), [out_dir])

    return {
        "release_version": version,
        "milestone": milestone,
        "output_dir": str(out_dir),
        "archive_path": str(archive_path),
        "archive_name": archive_name,
        "archive_sha256": archive_sha,
        "archive_size_bytes": archive_size,
        "manifest_path": str(manifest_path),
        "manifest_sha256": manifest_sha,
        "sha256sums_path": str(sums_path),
        "file_count": len(file_hashes),
        "secret_and_path_scan_clean": True,
        "reproducible_zip_timestamp": REPRODUCIBLE_ZIP_ISO,
    }


def release_verify(
    *,
    archive_path: str | Path,
    manifest_path: str | Path | None = None,
    sums_path: str | Path | None = None,
) -> dict[str, Any]:
    """Verify release archive SHA-256, ZIP path safety, member hashes, and secret cleanliness."""
    arch = Path(archive_path).resolve()
    if not arch.is_file():
        raise HolocubeError(
            error_code="RELEASE_ARCHIVE_MISSING",
            message=f"Release archive not found: '{arch}'",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Release archive '{arch}' does not exist.",
                why_holocube_stopped="Cannot verify a missing archive.",
                risk_if_ignored="Missing release artifact.",
                action_required="Provide a valid archive path.",
            ),
        )

    actual_archive_sha = sha256_file(arch)

    # Optional SHA256SUMS.txt verification
    sums_verified = False
    if sums_path:
        sp = Path(sums_path).resolve()
        if not sp.is_file():
            raise HolocubeError(
                error_code="RELEASE_SUMS_MISSING",
                message=f"SHA256SUMS file not found: '{sp}'",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="SHA256SUMS.txt file is missing.",
                    why_holocube_stopped="Checksum verification cannot proceed.",
                    risk_if_ignored="Tampered archive could go undetected.",
                    action_required="Provide SHA256SUMS.txt.",
                ),
            )
        expected_map: dict[str, str] = {}
        for line in sp.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2:
                expected_map[parts[1]] = parts[0]
        if expected_map.get(arch.name) != actual_archive_sha:
            raise HolocubeError(
                error_code="RELEASE_CHECKSUM_MISMATCH",
                message=f"Archive SHA-256 mismatch against SHA256SUMS.txt for '{arch.name}'.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="Release archive checksum does not match SHA256SUMS.txt.",
                    why_holocube_stopped="Archive may be corrupted or tampered with.",
                    risk_if_ignored="Installing untrusted or broken code.",
                    action_required="Re-download or rebuild the release archive.",
                ),
            )
        sums_verified = True

    manifest: dict[str, Any] | None = None
    if manifest_path:
        mp = Path(manifest_path).resolve()
        manifest = load_file_strict(mp)
        schema = load_file_strict(schemas_dir() / "release-manifest.schema.json")
        errs = validate_against_schema(manifest, schema)
        if errs:
            raise HolocubeError(
                error_code="RELEASE_MANIFEST_INVALID",
                message="; ".join(errs),
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="Release manifest failed schema validation.",
                    why_holocube_stopped="Corrupted manifest cannot verify archive.",
                    risk_if_ignored="Tampered release.",
                    action_required="Obtain an uncorrupted release-manifest.json.",
                ),
            )
        if manifest["archive_sha256"] != actual_archive_sha:
            raise HolocubeError(
                error_code="RELEASE_CHECKSUM_MISMATCH",
                message="Archive SHA-256 does not match release-manifest.json.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="Release archive hash does not match release-manifest.json.",
                    why_holocube_stopped="Tampered or corrupted release archive rejected.",
                    risk_if_ignored="Installing unverified software.",
                    action_required="Verify archive provenance.",
                ),
            )

    member_hashes: dict[str, str] = {}
    leak_hits: list[str] = []
    try:
        with zipfile.ZipFile(arch, "r") as zf:
            for info in zf.infolist():
                _assert_not_zip_symlink(info)
                norm = _assert_safe_zip_member_name(info.filename)
                if info.is_dir():
                    continue
                data = zf.read(info)
                leak_hits.extend(_scan_bytes_for_leaks(data, norm))
                member_hashes[norm] = hashlib.sha256(data).hexdigest()
    except HolocubeError:
        raise
    except zipfile.BadZipFile as exc:
        raise HolocubeError(
            error_code="RELEASE_ARCHIVE_CORRUPTED",
            message=f"Invalid ZIP archive: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Release archive is not a valid ZIP file.",
                why_holocube_stopped="Corrupted archive cannot be verified or extracted.",
                risk_if_ignored="Installation failure.",
                action_required="Re-obtain the release archive.",
            ),
        ) from exc

    if leak_hits:
        raise HolocubeError(
            error_code="RELEASE_SECRET_OR_PATH_LEAK",
            message=f"Archive contains flagged secret or personal host path: {leak_hits[:10]}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Release archive verification detected secret or personal host path content.",
                why_holocube_stopped="Unsafe release artifact rejected.",
                risk_if_ignored="Secret leakage.",
                action_required="Rebuild clean release archive.",
            ),
        )

    if manifest is not None:
        if member_hashes != manifest["files"]:
            raise HolocubeError(
                error_code="RELEASE_MEMBER_HASH_MISMATCH",
                message="Archive member file hashes do not match release-manifest.json.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="One or more files inside the release archive do not match the manifest.",
                    why_holocube_stopped="Tampered archive contents rejected.",
                    risk_if_ignored="Compromised installation.",
                    action_required="Discard the archive and verify source.",
                ),
            )

    return {
        "verified": True,
        "archive_path": str(arch),
        "archive_sha256": actual_archive_sha,
        "member_count": len(member_hashes),
        "manifest_verified": manifest is not None,
        "sums_verified": sums_verified,
        "path_traversal_safe": True,
        "secret_and_path_scan_clean": True,
    }


def safe_extract_release_archive(archive_path: str | Path, dest_dir: Path) -> Path:
    """Verify and safely extract a release ZIP archive into dest_dir (Zip Slip & symlink proof)."""
    release_verify(archive_path=archive_path)
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(Path(archive_path).resolve(), "r") as zf:
        for info in zf.infolist():
            _assert_not_zip_symlink(info)
            norm = _assert_safe_zip_member_name(info.filename)
            if info.is_dir() or not norm:
                continue
            target = (dest_resolved / norm).resolve()
            if dest_resolved not in target.parents:
                raise HolocubeError(
                    error_code="ARCHIVE_PATH_TRAVERSAL",
                    message=f"Extracted target '{target}' escapes destination '{dest_resolved}'.",
                    exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                    ceo_brief=CeoBrief(
                        what_happened="Archive extraction attempted to escape the staging directory.",
                        why_holocube_stopped="Blocked Zip Slip escape.",
                        risk_if_ignored="Arbitrary file write.",
                        action_required="Discard the untrusted archive.",
                    ),
                )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))
    return dest_resolved
