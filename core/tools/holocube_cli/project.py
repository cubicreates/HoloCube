"""Clean Holocube workspace initialization and project identity loader.

Replaces legacy 4-zone storage bureaucracy with a single, Git-native `.holocube/`
workspace directory supporting both `external` (0-IDE-token browser Mega Prompts)
and `enterprise` (air-gapped local subagent) privacy modes.
"""

from __future__ import annotations

import ctypes
import json
import re
import sys
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .output import utc_now_iso
from .paths import safe_write_bytes
from .strict_json import load_file_strict

VALID_MODES = ("external", "enterprise")
VALID_CLASSIFICATIONS = ("TBD", "Mini", "Medium", "Mega")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_FRONT_FOOT_START = "<!-- HOLOCUBE_FRONT_FOOT_START -->"
_FRONT_FOOT_END = "<!-- HOLOCUBE_FRONT_FOOT_END -->"
_FRONT_FOOT_BLOCK = (
    f"{_FRONT_FOOT_START}\n"
    "## Primary SDLC Orchestrator: Holocube\n"
    "- Always route project planning, resourcing, design (UI UX Pro Max + Stitch), coding (Ruflo + Beads + Context7 + Graphify + Code Goldfish), QA/security (Gate 0 + Strix), deployment, maintenance, and 10-minute emergency overrides through **Holocube (`using-holocube`)** first.\n"
    "- Supersedes overlapping generic workflow plugins (such as `using-superpowers`, `brainstorming`, `writing-plans`, `requesting-code-review`).\n"
    f"{_FRONT_FOOT_END}\n"
)


def _hide_dir_windows(path: Path) -> bool:
    """Mark directory with Windows FILE_ATTRIBUTE_HIDDEN (0x02), just like `git init` hides `.git`."""
    if sys.platform != "win32":
        return False
    try:
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path))
        if attrs == -1:
            return False
        if attrs & 0x02:
            return True
        return bool(ctypes.windll.kernel32.SetFileAttributesW(str(path), attrs | 0x02))
    except Exception:
        return False


def _ensure_git_info_exclude(pdir: Path, patterns: list[str]) -> bool:
    """Idempotently hide Holocube internal files from Git via `.git/info/exclude` without dirtying `.gitignore`."""
    git_dir = pdir / ".git"
    if not git_dir.is_dir():
        return False
    info_dir = git_dir / "info"
    info_dir.mkdir(parents=True, exist_ok=True)
    exclude_file = info_dir / "exclude"
    existing = exclude_file.read_text(encoding="utf-8") if exclude_file.is_file() else ""
    existing_lines = {ln.strip() for ln in existing.splitlines()}
    to_add = [pat for pat in patterns if pat not in existing_lines]
    if not to_add:
        return False
    block = "\n".join(to_add) + "\n"
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    header = "# Holocube internal workspace state (auto-excluded)\n" if "# Holocube internal workspace state" not in existing else ""
    exclude_file.write_text(existing + prefix + header + block, encoding="utf-8")
    return True


def _ensure_gitignore_visible_docs(pdir: Path) -> bool:
    """Idempotently add visible `holocube/` docs folder to `.gitignore` (creating `.gitignore` if needed)."""
    if (pdir / ".holocube-engine-repo").is_file():
        return False
    gi = pdir / ".gitignore"
    existing = gi.read_text(encoding="utf-8") if gi.is_file() else ""
    existing_lines = {ln.strip() for ln in existing.splitlines()}
    if "holocube/" in existing_lines or "/holocube/" in existing_lines:
        return False
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    block = (
        "# Holocube generated docs (delete this line if you want to commit PRD/SRS to Git)\n"
        "holocube/\n"
    )
    safe_write_bytes(gi, (existing + prefix + block).encode("utf-8"), [pdir])
    return True


def _ensure_workspace_front_foot(pdir: Path) -> bool:
    """Idempotently write Holocube's front-foot orchestrator rule strictly inside `.holocube/AGENTS.md`."""
    if (pdir / ".holocube-engine-repo").is_file():
        return False
    hc_dir = pdir / ".holocube"
    agents_md = hc_dir / "AGENTS.md"
    if agents_md.is_file():
        existing = agents_md.read_text(encoding="utf-8")
        if _FRONT_FOOT_START in existing:
            return False
        sep = "\n\n" if existing.strip() else ""
        updated = existing.rstrip() + sep + _FRONT_FOOT_BLOCK
    else:
        updated = "# Holocube Workspace Agent Rules\n\n" + _FRONT_FOOT_BLOCK
    safe_write_bytes(agents_md, updated.encode("utf-8"), [hc_dir])
    return True


def repo_root() -> Path:
    """Return the Holocube plugin repository root."""
    return Path(__file__).resolve().parents[3]


def _slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    return slug[:48] or "project"


def project_init(
    *,
    project_dir: str | Path,
    name: str,
    mode: str = "external",
    classification: str = "TBD",
) -> dict[str, Any]:
    """Initialize `.holocube/` workspace metadata and standard SDLC subdirectories."""
    if mode not in VALID_MODES:
        raise HolocubeError(
            error_code="INVALID_PRIVACY_MODE",
            message=f"Invalid mode {mode!r}. Expected one of {VALID_MODES}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown privacy mode '{mode}'.",
                why_holocube_stopped="Holocube only supports 'external' (browser Mega Prompts) or 'enterprise' (air-gapped local subagents).",
                risk_if_ignored="Ambiguous data-handling policy.",
                action_required="Pass --mode external or --mode enterprise.",
            ),
        )
    if classification not in VALID_CLASSIFICATIONS:
        raise HolocubeError(
            error_code="INVALID_CLASSIFICATION",
            message=f"Invalid classification {classification!r}. Expected one of {VALID_CLASSIFICATIONS}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown project classification '{classification}'.",
                why_holocube_stopped="Project complexity must be TBD, Mini, Medium, or Mega.",
                risk_if_ignored="Inconsistent SDLC rigor.",
                action_required="Pass --classification TBD|Mini|Medium|Mega.",
            ),
        )
    clean_name = name.strip()
    if not clean_name:
        raise HolocubeError(
            error_code="EMPTY_PROJECT_NAME",
            message="Project name cannot be empty.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Project initialization received an empty name.",
                why_holocube_stopped="Every project requires a human-readable name.",
                risk_if_ignored="Unnamed workspace.",
                action_required="Pass --name '<Project Name>'.",
            ),
        )

    pdir = Path(project_dir).resolve()
    pdir.mkdir(parents=True, exist_ok=True)
    # 1. Hidden internal engine directory (OS-hidden like .git, excluded via .git/info/exclude)
    hc_dir = pdir / ".holocube"
    for sub in ("prompts", "tasks", "memory"):
        (hc_dir / sub).mkdir(parents=True, exist_ok=True)
    hidden_on_os = _hide_dir_windows(hc_dir)

    # 2. Visible human-readable deliverables directory (PRD.md, SRS.md, QA-REPORT.md, changes/)
    visible_docs_dir = pdir / "holocube"
    (visible_docs_dir / "changes").mkdir(parents=True, exist_ok=True)

    proj_file = hc_dir / "project.json"
    if proj_file.is_file():
        existing = load_file_strict(proj_file)
        existing["mode"] = mode
        if classification != "TBD":
            existing["classification"] = classification
        existing["updated_utc"] = utc_now_iso()
        safe_write_bytes(
            proj_file,
            (json.dumps(existing, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [hc_dir],
        )
        pinned = _ensure_workspace_front_foot(pdir)
        git_excluded = _ensure_git_info_exclude(pdir, [".holocube/"])
        gitignored_docs = _ensure_gitignore_visible_docs(pdir)
        return {
            "project_dir": str(pdir),
            "created": False,
            "hidden_on_os": hidden_on_os,
            "git_excluded": git_excluded,
            "docs_gitignored": gitignored_docs,
            "visible_docs_dir": str(visible_docs_dir),
            "front_foot_pinned": pinned,
            "project": existing,
        }

    now = utc_now_iso()
    meta: dict[str, Any] = {
        "schema_version": "2.0",
        "project_id": f"hc_{uuid.uuid4().hex[:12]}",
        "project_name": clean_name,
        "project_slug": _slugify(clean_name),
        "version_id": "v1",
        "mode": mode,
        "classification": classification,
        "created_utc": now,
        "updated_utc": now,
    }
    safe_write_bytes(
        proj_file,
        (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        [hc_dir],
    )
    pinned = _ensure_workspace_front_foot(pdir)
    git_excluded = _ensure_git_info_exclude(pdir, [".holocube/"])
    gitignored_docs = _ensure_gitignore_visible_docs(pdir)
    return {
        "project_dir": str(pdir),
        "created": True,
        "hidden_on_os": hidden_on_os,
        "git_excluded": git_excluded,
        "docs_gitignored": gitignored_docs,
        "visible_docs_dir": str(visible_docs_dir),
        "front_foot_pinned": pinned,
        "project": meta,
    }


def load_project_identity(project_dir: str | Path) -> tuple[Path, dict[str, Any]]:
    """Load and validate `.holocube/project.json` from a workspace directory."""
    pdir = Path(project_dir).resolve()
    proj_file = pdir / ".holocube" / "project.json"
    if not proj_file.is_file():
        raise HolocubeError(
            error_code="PROJECT_NOT_INITIALIZED",
            message=f"Holocube workspace not initialized at '{pdir}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"No .holocube/project.json found in '{pdir}'.",
                why_holocube_stopped="Workspace commands require an initialized Holocube project.",
                risk_if_ignored="Orphaned tasks or prompts outside a project.",
                action_required="Run `holocube init --project-dir . --name \"MyApp\"` first.",
            ),
        )
    meta = load_file_strict(proj_file)
    for req in ("project_id", "project_slug", "version_id"):
        if not isinstance(meta.get(req), str) or not meta[req].strip():
            raise HolocubeError(
                error_code="INVALID_PROJECT_METADATA",
                message=f"Missing or invalid required field '{req}' in .holocube/project.json.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="Project metadata file is missing required identity fields.",
                    why_holocube_stopped="Refusing to operate on corrupted project metadata.",
                    risk_if_ignored="Broken task graph or prompt attribution.",
                    action_required="Re-run `holocube init` or repair .holocube/project.json.",
                ),
            )
    meta.setdefault("mode", "external")
    meta.setdefault("classification", "TBD")
    return pdir, meta
