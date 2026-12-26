"""Holocube M13 Queen-Bee Hierarchical Hive Engine & 3-Tier Execution Router.

Re-engineered cleanly in zero-dependency Python 3 standard library:
- Hierarchical anti-drift topology: Department Head (Queen) -> Parallel Worker Bees -> Queen Integration.
- Automatic Fast Lane (single slice) vs. Hive Mode (2+ parallel disjoint slices).
- Strict disjoint `owned_paths` validation at plan time (blocks overlapping write targets fail-closed).
- Strict boundary verification at slice completion (blocks worker edits outside owned_paths fail-closed).
- Honest word-boundary-anchored 3-tier execution router (`tier1_deterministic`, `tier2_fast_scout`, `tier3_frontier`).
"""

from __future__ import annotations

import hashlib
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
from .output import utc_now_iso
from .paths import safe_write_bytes
from .storage import load_project_identity
from .strict_json import load_file_strict

VALID_HIVE_DEPTS = ("Design", "Development", "QA", "SecOps", "Deployment")
VALID_TIERS = ("tier1_deterministic", "tier2_fast_scout", "tier3_frontier")

_TIER1_PATTERNS = re.compile(
    r"(?:\bformat\b|\blint\b|\bschema\b|\bvalidate\b|\bchecksum\b|\bdiag\b|\bprime\b|\bdesign system\b|\bready tasks?\b)",
    re.IGNORECASE,
)
_TIER3_PATTERNS = re.compile(
    r"(?:\barchitect(?:ure)?\b|\bsecurity\b|\bpentest\b|\bstrix\b|\bauth(?:entication)?\b|\brefactor\b|\bmigration\b|\bdatabase\b|\bdeploy\b|\bsecops\b|\bconcurrency\b)",
    re.IGNORECASE,
)
_ROLE_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"(?:\bsecurity\b|\bpentest\b|\bvulnerability\b|\bidor\b|\bxss\b|\bsqli\b|\bstrix\b)", re.IGNORECASE), "QA", "strix-attacker"),
    (re.compile(r"(?:\btest\b|\btests\b|\bqa\b|\be2e\b|\bbrowser\b|\bcoverage\b|\bunit test\b)", re.IGNORECASE), "QA", "qa-verifier"),
    (re.compile(r"(?:\bdesign\b|\bui\b|\bux\b|\bfrontend\b|\bcss\b|\bcomponent\b|\bpalette\b)", re.IGNORECASE), "Design", "frontend-designer"),
    (re.compile(r"(?:\bapi\b|\bbackend\b|\bendpoint\b|\bdatabase\b|\bserver\b|\bschema\b)", re.IGNORECASE), "Development", "backend-worker"),
    (re.compile(r"(?:\bdeploy\b|\bdocker\b|\bci/cd\b|\bpipeline\b|\brelease\b)", re.IGNORECASE), "Deployment", "release-worker"),
    (re.compile(r"(?:\bresearch\b|\bexplore\b|\bdocs\b|\bdocumentation\b|\bvideo\b|\bwatch\b)", re.IGNORECASE), "Design", "scout-researcher"),
]


def _hive_dir(pdir: Path) -> Path:
    hd = pdir / ".holocube" / "hive"
    hd.mkdir(parents=True, exist_ok=True)
    return hd


def _hive_file(pdir: Path, hive_id: str) -> Path:
    return _hive_dir(pdir) / f"{hive_id}.json"


def _norm_rel_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    cleaned = cleaned.strip("/")
    if not cleaned or ".." in cleaned.split("/") or re.match(r"^[A-Za-z]:", cleaned):
        raise HolocubeError(
            error_code="HIVE_INVALID_OWNED_PATH",
            message=f"Invalid owned path '{raw}'. Must be a clean relative workspace path.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid worker path '{raw}' provided to Queen Bee.",
                why_holocube_stopped="Worker ownership paths must stay strictly inside the project workspace.",
                risk_if_ignored="Path traversal or uncontrolled edits.",
                action_required="Use relative paths like 'src/api' or 'website/components/Navbar.tsx'.",
            ),
        )
    return cleaned


def _paths_overlap(a: str, b: str) -> bool:
    if a == b:
        return True
    return a.startswith(b + "/") or b.startswith(a + "/")


def _path_within_owned(changed: str, owned_list: list[str]) -> bool:
    for owned in owned_list:
        if changed == owned or changed.startswith(owned + "/"):
            return True
    return False


def hive_route(
    *,
    task_description: str,
    file_count: int = 1,
    security_critical: bool = False,
) -> dict[str, Any]:
    """Deterministic 3-tier execution router (honest heuristic, never claims ML probability)."""
    text = (task_description or "").strip()
    if not text:
        raise HolocubeError(
            error_code="HIVE_EMPTY_TASK_DESCRIPTION",
            message="Task description cannot be empty.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Empty task description passed to hive router.",
                why_holocube_stopped="Router needs a task description to pick tier and worker role.",
                risk_if_ignored="None.",
                action_required="Provide --task '<description>'.",
            ),
        )

    dept = "Development"
    worker_role = "general-worker"
    matched_rule = "default"
    for pat, cand_dept, cand_role in _ROLE_PATTERNS:
        if pat.search(text):
            dept = cand_dept
            worker_role = cand_role
            matched_rule = cand_role
            break

    if security_critical or _TIER3_PATTERNS.search(text) or file_count >= 5:
        tier = "tier3_frontier"
        rationale = "High-impact, security-critical, architectural, or multi-file task requires frontier reasoning."
    elif _TIER1_PATTERNS.search(text) and file_count <= 2:
        tier = "tier1_deterministic"
        rationale = "Deterministic CLI/script check — zero frontier sidebar tokens needed."
    else:
        tier = "tier2_fast_scout"
        rationale = "Scoped single/small-file task suitable for fast worker execution."

    execution_mode = "HIVE_PARALLEL" if file_count >= 3 else "FAST_LANE"
    return {
        "task_description": text,
        "recommended_department": dept,
        "recommended_worker_role": worker_role,
        "execution_tier": tier,
        "execution_mode": execution_mode,
        "heuristic_basis": matched_rule,
        "rationale": rationale,
    }


def hive_plan(
    *,
    project_dir: str | Path,
    department: str,
    goal: str,
    slices: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create a Queen-Bee hive plan with strict disjoint file-ownership verification."""
    if department not in VALID_HIVE_DEPTS:
        raise HolocubeError(
            error_code="INVALID_HIVE_DEPARTMENT",
            message=f"Department '{department}' cannot run an in-IDE Hive. Allowed: {', '.join(VALID_HIVE_DEPTS)}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Attempted to launch an in-IDE Hive for '{department}'.",
                why_holocube_stopped="External-first departments (Planning/Resourcing/Marketing/Mediator) stay in external chatbots (D-07).",
                risk_if_ignored="Wasted IDE sidebar tokens.",
                action_required=f"Use an in-IDE department: {', '.join(VALID_HIVE_DEPTS)}.",
            ),
        )
    if not goal or not goal.strip():
        raise HolocubeError(
            error_code="HIVE_GOAL_EMPTY",
            message="Hive goal cannot be empty.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Empty Hive goal supplied.",
                why_holocube_stopped="Every Queen-Bee Hive requires a clear goal.",
                risk_if_ignored="Worker drift.",
                action_required="Pass --goal '<goal>'.",
            ),
        )
    if not slices:
        raise HolocubeError(
            error_code="HIVE_NO_SLICES",
            message="At least one slice is required to create a Hive plan.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="No slices were supplied for the Hive plan.",
                why_holocube_stopped="Cannot coordinate empty work.",
                risk_if_ignored="None.",
                action_required="Provide at least one slice with title and owned_paths.",
            ),
        )

    pdir, meta = load_project_identity(project_dir)
    norm_slices: list[dict[str, Any]] = []
    all_owned: list[tuple[str, str]] = []

    for idx, raw_slice in enumerate(slices, start=1):
        sid = f"S{idx}"
        title = str(raw_slice.get("title", "")).strip()
        if not title:
            raise HolocubeError(
                error_code="HIVE_SLICE_TITLE_EMPTY",
                message=f"Slice {sid} is missing a title.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Slice {sid} had no title.",
                    why_holocube_stopped="Every worker slice needs an explicit scope title.",
                    risk_if_ignored="Ambiguous worker execution.",
                    action_required="Add a non-empty 'title' to every slice.",
                ),
            )
        raw_paths = raw_slice.get("owned_paths", [])
        if not isinstance(raw_paths, list) or not raw_paths:
            raise HolocubeError(
                error_code="HIVE_SLICE_NO_OWNED_PATHS",
                message=f"Slice {sid} ('{title}') must declare at least one owned_path.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Slice {sid} declared no owned_paths.",
                    why_holocube_stopped="Anti-drift parallel execution requires explicit file ownership per worker.",
                    risk_if_ignored="Two workers overwriting each other's files.",
                    action_required="Declare disjoint owned_paths for every slice.",
                ),
            )
        cleaned_paths = [_norm_rel_path(str(p)) for p in raw_paths]
        for p in cleaned_paths:
            for prev_sid, prev_p in all_owned:
                if _paths_overlap(p, prev_p):
                    raise HolocubeError(
                        error_code="HIVE_PATH_OWNERSHIP_COLLISION",
                        message=f"Owned path '{p}' in {sid} overlaps with '{prev_p}' in {prev_sid}. Parallel workers must own disjoint paths.",
                        exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                        ceo_brief=CeoBrief(
                            what_happened=f"Path ownership collision between {prev_sid} ('{prev_p}') and {sid} ('{p}').",
                            why_holocube_stopped="Queen Bee refuses to spawn parallel workers that could overwrite the same files.",
                            risk_if_ignored="Merge conflicts and silent code loss.",
                            action_required="Split slices into non-overlapping paths or run sequentially.",
                        ),
                    )
            all_owned.append((sid, p))

        route_info = hive_route(task_description=title, file_count=len(cleaned_paths))
        norm_slices.append(
            {
                "slice_id": sid,
                "title": title,
                "owned_paths": cleaned_paths,
                "execution_tier": raw_slice.get("execution_tier") or route_info["execution_tier"],
                "worker_role": raw_slice.get("worker_role") or route_info["recommended_worker_role"],
                "status": "READY",
                "worker_id": None,
                "changed_files": [],
                "summary": "",
            }
        )

    now = utc_now_iso()
    digest = hashlib.sha256(f"{meta['project_id']}|{department}|{goal}|{now}".encode("utf-8")).hexdigest()[:6]
    hive_id = f"hive-{digest}"
    mode = "FAST_LANE" if len(norm_slices) == 1 else "HIVE_PARALLEL"
    doc = {
        "schema_version": "1.0",
        "hive_id": hive_id,
        "project_id": meta["project_id"],
        "version_id": meta["version_id"],
        "queen_department": department,
        "topology": "hierarchical",
        "execution_mode": mode,
        "goal": goal.strip(),
        "status": "ACTIVE",
        "slices": norm_slices,
        "created_utc": now,
        "updated_utc": now,
    }
    fp = _hive_file(pdir, hive_id)
    safe_write_bytes(fp, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [fp.parent])
    return doc


def _load_hive(pdir: Path, hive_id: str) -> dict[str, Any]:
    fp = _hive_file(pdir, hive_id)
    if not fp.is_file():
        raise HolocubeError(
            error_code="HIVE_NOT_FOUND",
            message=f"Hive '{hive_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Hive '{hive_id}' does not exist.",
                why_holocube_stopped="Cannot operate on an unknown Hive.",
                risk_if_ignored="None.",
                action_required="Inspect active hives via `holocube hive status`.",
            ),
        )
    return load_file_strict(fp)


def _save_hive(pdir: Path, doc: dict[str, Any]) -> None:
    doc["updated_utc"] = utc_now_iso()
    fp = _hive_file(pdir, doc["hive_id"])
    safe_write_bytes(fp, (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [fp.parent])


def hive_assign(*, project_dir: str | Path, hive_id: str, slice_id: str, worker_id: str) -> dict[str, Any]:
    pdir, _ = load_project_identity(project_dir)
    doc = _load_hive(pdir, hive_id)
    for sl in doc["slices"]:
        if sl["slice_id"] == slice_id:
            if sl["status"] != "READY":
                raise HolocubeError(
                    error_code="HIVE_SLICE_ALREADY_ASSIGNED",
                    message=f"Slice '{slice_id}' is '{sl['status']}' (worker={sl['worker_id']}).",
                    exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                    ceo_brief=CeoBrief(
                        what_happened=f"Slice '{slice_id}' is already claimed or completed.",
                        why_holocube_stopped="Atomic slice assignment prevents duplicate worker runs.",
                        risk_if_ignored="Conflicting edits.",
                        action_required="Assign an unclaimed READY slice.",
                    ),
                )
            sl["status"] = "IN_PROGRESS"
            sl["worker_id"] = worker_id.strip() or "worker-1"
            _save_hive(pdir, doc)
            return {"hive_id": hive_id, "slice": sl}
    raise HolocubeError(
        error_code="HIVE_SLICE_NOT_FOUND",
        message=f"Slice '{slice_id}' not found in hive '{hive_id}'.",
        exit_code=EXIT_PRECONDITION_BLOCKED,
        ceo_brief=CeoBrief(
            what_happened=f"Unknown slice '{slice_id}'.",
            why_holocube_stopped="Cannot assign unknown slice.",
            risk_if_ignored="None.",
            action_required="Check slice IDs via `holocube hive status`.",
        ),
    )


def hive_complete_slice(
    *,
    project_dir: str | Path,
    hive_id: str,
    slice_id: str,
    summary: str,
    changed_files: list[str] | None = None,
) -> dict[str, Any]:
    pdir, _ = load_project_identity(project_dir)
    doc = _load_hive(pdir, hive_id)
    files = [_norm_rel_path(f) for f in (changed_files or [])]
    for sl in doc["slices"]:
        if sl["slice_id"] == slice_id:
            for cf in files:
                if not _path_within_owned(cf, sl["owned_paths"]):
                    raise HolocubeError(
                        error_code="HIVE_OWNERSHIP_BOUNDARY_VIOLATION",
                        message=f"Worker edited '{cf}', which is outside slice '{slice_id}' owned_paths {sl['owned_paths']}.",
                        exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                        ceo_brief=CeoBrief(
                            what_happened=f"Worker Bee drifted outside its assigned file ownership ('{cf}').",
                            why_holocube_stopped="Strict anti-drift ownership blocks out-of-scope worker changes.",
                            risk_if_ignored="Cross-worker overwrite or silent regression.",
                            action_required="Revert out-of-scope edits or re-plan slice ownership via the Queen Bee.",
                        ),
                    )
            sl["status"] = "COMPLETED"
            sl["changed_files"] = files
            sl["summary"] = summary.strip()
            if all(s["status"] == "COMPLETED" for s in doc["slices"]):
                doc["status"] = "READY_FOR_INTEGRATION"
            _save_hive(pdir, doc)
            return {"hive_id": hive_id, "hive_status": doc["status"], "slice": sl}
    raise HolocubeError(
        error_code="HIVE_SLICE_NOT_FOUND",
        message=f"Slice '{slice_id}' not found in hive '{hive_id}'.",
        exit_code=EXIT_PRECONDITION_BLOCKED,
        ceo_brief=CeoBrief(
            what_happened=f"Unknown slice '{slice_id}'.",
            why_holocube_stopped="Cannot complete unknown slice.",
            risk_if_ignored="None.",
            action_required="Check slice IDs via `holocube hive status`.",
        ),
    )


def hive_status(*, project_dir: str | Path, hive_id: str | None = None) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    if hive_id:
        return {"project_id": meta["project_id"], "hives": [_load_hive(pdir, hive_id)]}
    hives = []
    for fp in sorted(_hive_dir(pdir).glob("*.json")):
        try:
            hives.append(load_file_strict(fp))
        except Exception:
            continue
    return {"project_id": meta["project_id"], "count": len(hives), "hives": hives}
