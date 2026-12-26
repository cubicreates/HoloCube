"""Holocube M11 Native Task Graph & Durable Memory Engine (Beads-Inspired, Zero-Dependency).

Provides token-disciplined session priming, dependency-aware task DAGs with collision-free
hash IDs, atomic task claiming for parallel subagents, semantic compaction of closed tasks,
and durable project memory (`remember` / `recall`) using Python 3 standard library only.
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
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .output import utc_now_iso
from .paths import safe_write_bytes
from .project import load_project_identity
from .strict_json import load_file_strict

_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")


def _tasks_file(pdir: Path) -> Path:
    td = pdir / ".holocube" / "tasks"
    td.mkdir(parents=True, exist_ok=True)
    return td / "graph.json"


def _memory_file(pdir: Path) -> Path:
    md = pdir / ".holocube" / "memory"
    md.mkdir(parents=True, exist_ok=True)
    return md / "facts.json"


def _load_graph(pdir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    fp = _tasks_file(pdir)
    if not fp.is_file():
        return {
            "schema_version": "1.0",
            "project_id": meta["project_id"],
            "version_id": meta["version_id"],
            "tasks": {},
            "compacted_archive": [],
            "updated_utc": utc_now_iso(),
        }
    return load_file_strict(fp)


def _save_graph(pdir: Path, graph: dict[str, Any]) -> None:
    graph["updated_utc"] = utc_now_iso()
    fp = _tasks_file(pdir)
    safe_write_bytes(fp, (json.dumps(graph, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [fp.parent])


def _load_memory(pdir: Path, meta: dict[str, Any]) -> dict[str, Any]:
    fp = _memory_file(pdir)
    if not fp.is_file():
        return {
            "schema_version": "1.0",
            "project_id": meta["project_id"],
            "facts": {},
            "updated_utc": utc_now_iso(),
        }
    return load_file_strict(fp)


def _save_memory(pdir: Path, mem: dict[str, Any]) -> None:
    mem["updated_utc"] = utc_now_iso()
    fp = _memory_file(pdir)
    safe_write_bytes(fp, (json.dumps(mem, indent=2, ensure_ascii=False) + "\n").encode("utf-8"), [fp.parent])


def _make_task_id(graph: dict[str, Any], title: str, parent_id: str | None) -> str:
    tasks = graph["tasks"]
    if parent_id:
        if parent_id not in tasks:
            raise HolocubeError(
                error_code="PARENT_TASK_NOT_FOUND",
                message=f"Parent task '{parent_id}' does not exist.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Parent task '{parent_id}' was not found.",
                    why_holocube_stopped="Subtasks must attach to an existing parent task.",
                    risk_if_ignored="Orphaned task hierarchy.",
                    action_required="Check task IDs with `holocube task list`.",
                ),
            )
        idx = 1
        while f"{parent_id}.{idx}" in tasks:
            idx += 1
        return f"{parent_id}.{idx}"

    seed = f"{title}|{utc_now_iso()}|{len(tasks)}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    for length in (4, 6, 8):
        cand = f"hc-{digest[:length]}"
        if cand not in tasks:
            return cand
    return f"hc-{digest[:12]}"


def _has_path(tasks: dict[str, Any], start: str, target: str) -> bool:
    seen: set[str] = set()
    stack = [start]
    while stack:
        cur = stack.pop()
        if cur == target:
            return True
        if cur in seen:
            continue
        seen.add(cur)
        node = tasks.get(cur)
        if node:
            stack.extend(node.get("blocked_by", []))
    return False


def task_create(
    *,
    project_dir: str | Path,
    title: str,
    priority: int = 1,
    parent_id: str | None = None,
    blocked_by: list[str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    if not title or not title.strip():
        raise HolocubeError(
            error_code="TASK_TITLE_EMPTY",
            message="Task title cannot be empty.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Attempted to create a task with an empty title.",
                why_holocube_stopped="Every task requires a clear title.",
                risk_if_ignored="Ambiguous work queue.",
                action_required="Provide --title.",
            ),
        )
    if priority not in (0, 1, 2, 3):
        raise HolocubeError(
            error_code="INVALID_TASK_PRIORITY",
            message=f"Priority must be 0 (P0) through 3 (P3), got {priority}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid priority '{priority}'.",
                why_holocube_stopped="Task priorities must be 0, 1, 2, or 3.",
                risk_if_ignored="Broken ready-queue ordering.",
                action_required="Use --priority 0|1|2|3.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    deps = list(dict.fromkeys(blocked_by or []))
    for dep in deps:
        if dep not in graph["tasks"]:
            raise HolocubeError(
                error_code="DEPENDENCY_TASK_NOT_FOUND",
                message=f"Blocker task '{dep}' does not exist.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"Blocker task '{dep}' does not exist.",
                    why_holocube_stopped="Dependencies must reference valid task IDs.",
                    risk_if_ignored="Deadlocked task graph.",
                    action_required="Create the blocker task first or fix the ID.",
                ),
            )
    tid = _make_task_id(graph, title.strip(), parent_id)
    now = utc_now_iso()
    rec = {
        "task_id": tid,
        "title": title.strip(),
        "priority": priority,
        "status": "OPEN",
        "owner": None,
        "parent_id": parent_id,
        "blocked_by": deps,
        "notes": notes.strip(),
        "created_utc": now,
        "updated_utc": now,
        "closed_utc": None,
    }
    graph["tasks"][tid] = rec
    _save_graph(pdir, graph)
    return rec


def task_dep_add(*, project_dir: str | Path, blocked_id: str, blocker_id: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    if blocked_id not in tasks or blocker_id not in tasks:
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Both '{blocked_id}' and '{blocker_id}' must exist in the task graph.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Referenced task ID does not exist.",
                why_holocube_stopped="Cannot link unknown tasks.",
                risk_if_ignored="Broken dependency graph.",
                action_required="Inspect task IDs with `holocube task list`.",
            ),
        )
    if blocked_id == blocker_id or _has_path(tasks, blocker_id, blocked_id):
        raise HolocubeError(
            error_code="TASK_DEPENDENCY_CYCLE",
            message=f"Adding '{blocked_id}' blocked by '{blocker_id}' would create a dependency cycle.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="Circular task dependency rejected.",
                why_holocube_stopped="Cycles deadlock the ready queue.",
                risk_if_ignored="Tasks could never become ready.",
                action_required="Remove the circular dependency.",
            ),
        )
    node = tasks[blocked_id]
    if blocker_id not in node["blocked_by"]:
        node["blocked_by"].append(blocker_id)
        node["updated_utc"] = utc_now_iso()
        _save_graph(pdir, graph)
    return node


def _open_blockers(tasks: dict[str, Any], node: dict[str, Any]) -> list[str]:
    return [b for b in node.get("blocked_by", []) if b in tasks and tasks[b]["status"] != "CLOSED"]


def task_ready(*, project_dir: str | Path) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    ready = [
        t
        for t in tasks.values()
        if t["status"] == "OPEN" and not _open_blockers(tasks, t)
    ]
    ready.sort(key=lambda t: (t["priority"], t["created_utc"], t["task_id"]))
    return {"ready_count": len(ready), "ready_tasks": ready}


def task_claim(*, project_dir: str | Path, task_id: str, owner: str) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    if task_id not in tasks:
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Task '{task_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' does not exist.",
                why_holocube_stopped="Cannot claim an unknown task.",
                risk_if_ignored="None.",
                action_required="Run `holocube task ready` to inspect claimable tasks.",
            ),
        )
    node = tasks[task_id]
    if node["status"] != "OPEN":
        raise HolocubeError(
            error_code="TASK_ALREADY_CLAIMED_OR_CLOSED",
            message=f"Task '{task_id}' is '{node['status']}' (owner={node.get('owner')}); cannot claim.",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' is not open for claiming.",
                why_holocube_stopped="Atomic claiming prevents two agents from colliding on the same task.",
                risk_if_ignored="Duplicate conflicting work.",
                action_required="Pick another task from `holocube task ready`.",
            ),
        )
    blockers = _open_blockers(tasks, node)
    if blockers:
        raise HolocubeError(
            error_code="TASK_BLOCKED_BY_DEPENDENCIES",
            message=f"Task '{task_id}' is blocked by open task(s): {', '.join(blockers)}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' still has open blockers.",
                why_holocube_stopped="Dependent tasks cannot be claimed until blockers close.",
                risk_if_ignored="Out-of-order implementation.",
                action_required=f"Complete blocker(s) first: {', '.join(blockers)}.",
            ),
        )
    node["status"] = "IN_PROGRESS"
    node["owner"] = owner.strip() or "Development"
    node["updated_utc"] = utc_now_iso()
    _save_graph(pdir, graph)
    return node


def task_close(*, project_dir: str | Path, task_id: str, note: str = "") -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    if task_id not in tasks:
        raise HolocubeError(
            error_code="TASK_NOT_FOUND",
            message=f"Task '{task_id}' not found.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Task '{task_id}' does not exist.",
                why_holocube_stopped="Cannot close unknown task.",
                risk_if_ignored="None.",
                action_required="Check task IDs with `holocube task list`.",
            ),
        )
    node = tasks[task_id]
    now = utc_now_iso()
    node["status"] = "CLOSED"
    node["closed_utc"] = now
    node["updated_utc"] = now
    if note.strip():
        node["close_note"] = note.strip()
    _save_graph(pdir, graph)
    newly_unblocked = [
        t["task_id"]
        for t in tasks.values()
        if t["status"] == "OPEN" and task_id in t.get("blocked_by", []) and not _open_blockers(tasks, t)
    ]
    return {"task": node, "newly_unblocked": sorted(newly_unblocked)}


def task_list(*, project_dir: str | Path, include_closed: bool = False) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    items = [
        t for t in graph["tasks"].values() if include_closed or t["status"] != "CLOSED"
    ]
    items.sort(key=lambda t: (t["priority"], t["created_utc"], t["task_id"]))
    return {
        "count": len(items),
        "compacted_count": len(graph.get("compacted_archive", [])),
        "tasks": items,
    }


def task_compact(*, project_dir: str | Path) -> dict[str, Any]:
    """Compact closed tasks that have no active open dependents to keep context window thin."""
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    referenced_by_active: set[str] = set()
    for t in tasks.values():
        if t["status"] != "CLOSED":
            referenced_by_active.update(t.get("blocked_by", []))
    compacted_now: list[dict[str, Any]] = []
    for tid in sorted(list(tasks.keys())):
        t = tasks[tid]
        if t["status"] == "CLOSED" and tid not in referenced_by_active:
            compacted_now.append(
                {
                    "task_id": tid,
                    "title": t["title"],
                    "closed_utc": t.get("closed_utc"),
                    "close_note": t.get("close_note", ""),
                }
            )
            del tasks[tid]
    graph.setdefault("compacted_archive", []).extend(compacted_now)
    _save_graph(pdir, graph)
    return {
        "compacted_this_run": len(compacted_now),
        "total_compacted": len(graph["compacted_archive"]),
        "remaining_active_tasks": len(tasks),
    }


def memory_remember(
    *,
    project_dir: str | Path,
    key: str,
    note: str,
    category: str = "architecture",
) -> dict[str, Any]:
    norm_key = key.strip().lower()
    if not _KEY_RE.match(norm_key):
        raise HolocubeError(
            error_code="INVALID_MEMORY_KEY",
            message=f"Memory key '{key}' must match ^[a-z0-9][a-z0-9_-]{{1,63}}$.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid memory key '{key}'.",
                why_holocube_stopped="Memory keys must be short lowercase slug identifiers.",
                risk_if_ignored="Unsearchable memory store.",
                action_required="Use a slug like `db-migration-rule`.",
            ),
        )
    if not note or not note.strip():
        raise HolocubeError(
            error_code="EMPTY_MEMORY_NOTE",
            message="Memory note cannot be empty.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Empty memory note provided.",
                why_holocube_stopped="Refusing to store empty memory.",
                risk_if_ignored="Noisy prime context.",
                action_required="Pass a concise technical insight via --note.",
            ),
        )
    pdir, meta = load_project_identity(project_dir)
    mem = _load_memory(pdir, meta)
    entry = {
        "key": norm_key,
        "category": category.strip() or "architecture",
        "note": note.strip(),
        "updated_utc": utc_now_iso(),
    }
    mem["facts"][norm_key] = entry
    _save_memory(pdir, mem)
    return entry


def memory_recall(*, project_dir: str | Path, key: str | None = None) -> dict[str, Any]:
    pdir, meta = load_project_identity(project_dir)
    mem = _load_memory(pdir, meta)
    facts = mem.get("facts", {})
    if key:
        norm = key.strip().lower()
        if norm not in facts:
            raise HolocubeError(
                error_code="MEMORY_KEY_NOT_FOUND",
                message=f"Memory key '{norm}' not found.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened=f"No stored memory for key '{norm}'.",
                    why_holocube_stopped="Requested memory key does not exist.",
                    risk_if_ignored="None.",
                    action_required="Run `holocube recall` without --key to list all memories.",
                ),
            )
        return {"count": 1, "facts": [facts[norm]]}
    items = [facts[k] for k in sorted(facts.keys())]
    return {"count": len(items), "facts": items}


def memory_distill(*, project_dir: str | Path) -> dict[str, Any]:
    """4-step intelligence distillation (RETRIEVE -> JUDGE -> DISTILL -> CONSOLIDATE).

    Promotes non-empty close_notes from closed backlog tasks into durable memory facts,
    deduplicates identical notes, and compacts closed unreferenced tasks to keep `prime` thin.
    """
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    mem = _load_memory(pdir, meta)
    facts = mem.setdefault("facts", {})
    existing_notes = {v.get("note", "").strip().lower() for v in facts.values()}

    promoted: list[str] = []
    for tid, t in sorted(graph.get("tasks", {}).items()):
        if t.get("status") != "CLOSED":
            continue
        note = str(t.get("close_note", "")).strip()
        if len(note) < 12 or note.lower() in existing_notes:
            continue
        key = f"lesson-{tid.replace('.', '-')}"
        facts[key] = {
            "key": key,
            "category": "distilled-lesson",
            "note": f"{t['title']}: {note}",
            "updated_utc": utc_now_iso(),
        }
        existing_notes.add(note.lower())
        promoted.append(key)

    _save_memory(pdir, mem)
    compact_res = task_compact(project_dir=pdir)
    return {
        "pipeline": ["RETRIEVE", "JUDGE", "DISTILL", "CONSOLIDATE"],
        "promoted_lessons_count": len(promoted),
        "promoted_keys": promoted,
        "total_durable_memories": len(facts),
        "compaction": compact_res,
    }


def project_prime(*, project_dir: str | Path) -> dict[str, Any]:
    """Return a compact, token-efficient session-boot briefing for AI coding agents."""
    pdir, meta = load_project_identity(project_dir)
    graph = _load_graph(pdir, meta)
    tasks = graph["tasks"]
    ready = [
        {"task_id": t["task_id"], "priority": t["priority"], "title": t["title"]}
        for t in sorted(tasks.values(), key=lambda x: (x["priority"], x["created_utc"], x["task_id"]))
        if t["status"] == "OPEN" and not _open_blockers(tasks, t)
    ]
    in_progress = [
        {"task_id": t["task_id"], "owner": t.get("owner"), "title": t["title"]}
        for t in tasks.values()
        if t["status"] == "IN_PROGRESS"
    ]
    mem = _load_memory(pdir, meta)
    facts = [{"key": v["key"], "category": v["category"], "note": v["note"]} for _, v in sorted(mem.get("facts", {}).items())]

    changes_dir = pdir / ".holocube" / "changes"
    active_changes: list[str] = []
    if changes_dir.is_dir():
        active_changes = sorted(
            d.name for d in changes_dir.iterdir() if d.is_dir() and d.name != "archive"
        )

    wf_dir = pdir / ".holocube" / "workflow"
    active_workflows: list[dict[str, Any]] = []
    if wf_dir.is_dir():
        for wf_file in sorted(wf_dir.glob("*.json")):
            try:
                wf = load_file_strict(wf_file)
                if wf.get("state") not in ("COMPLETED", "CANCELLED"):
                    active_workflows.append(
                        {
                            "workflow_id": wf.get("workflow_id"),
                            "state": wf.get("state"),
                            "current_stage": wf.get("current_stage"),
                        }
                    )
            except Exception:
                continue

    return {
        "project": {
            "project_id": meta["project_id"],
            "project_slug": meta["project_slug"],
            "version_id": meta["version_id"],
            "classification": meta.get("classification", "TBD"),
        },
        "sidebar_token_rule": "External chatbots own Planning/Resourcing/Marketing/Mediator (D-07); IDE sidebar owns Design/Dev/QA/Deploy/SecOps.",
        "active_workflows": active_workflows,
        "active_openspec_changes": active_changes,
        "in_progress_tasks": in_progress,
        "ready_tasks": ready,
        "durable_memories": facts,
        "compacted_closed_tasks": len(graph.get("compacted_archive", [])),
    }
