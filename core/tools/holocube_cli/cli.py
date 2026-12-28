"""Holocube v2.0 Lean CLI — Zero-Dependency Python 3.11+ Standard Library Core.

Exposes only high-leverage deterministic primitives that LLMs should not fake:
- `init`     : Initialize `.holocube/` workspace (`external` or `enterprise` privacy mode)
- `prime`    : Compact session-start context snapshot (ready tasks + durable memories + docs)
- `backlog`  : Single Beads-inspired task DAG (`create`, `ready`, `claim`, `close`, `list`, `compact`)
- `remember` / `recall` : Durable technical project memory across sessions
- `design`   : Offline anti-slop BM25 UI/UX design-system brief generator (feeds Stitch)
- `prompt`   : DLP-scrubbed outbound Mega Prompt generator (`planning`, `resourcing`, `stitch`) & secret scrubber
- `doctor`   : Unified One-Plugin Capability Broker health check
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from .broker import inspect_capabilities
from .design_ops import design_system_generate, list_supported_stacks
from .errors import CeoBrief, EXIT_INTERNAL_IO_ERROR, EXIT_OK, EXIT_VALIDATION_FAILED, HolocubeError
from .output import build_error_payload, build_success_payload, emit_human, emit_json
from .project import project_init
from .prompt_ops import copy_existing_mega_prompt, generate_mega_prompt, get_resume_state
from .secrets_guard import scrub_outbound_text
from .updater import apply_update, check_for_update, format_pip_style_notice
from .task_memory import (
    memory_recall,
    memory_remember,
    project_prime,
    task_claim,
    task_close,
    task_compact,
    task_create,
    task_list,
    task_ready,
)


def _emit(payload: dict[str, Any], *, as_json: bool) -> int:
    if as_json:
        emit_json(payload)
    else:
        emit_human(payload)
        # Emit pip-style [notice] on stderr if a version mismatch was detected (never pollutes --json stdout)
        data = payload.get("data")
        if isinstance(data, dict):
            upd = data.get("update_status") if isinstance(data.get("update_status"), dict) else data
            notice = format_pip_style_notice(upd)
            if notice:
                sys.stderr.write("\n" + notice)
                sys.stderr.flush()
    return int(payload["exit_code"])


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="holocube",
        description="Holocube v2.0 — Portable, Zero-Dependency AI Virtual Software Company CLI",
    )
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON output.")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize a .holocube/ workspace.")
    p_init.add_argument("--project-dir", default=".", help="Target workspace directory.")
    p_init.add_argument("--name", required=True, help="Human-readable project name.")
    p_init.add_argument("--mode", choices=("external", "enterprise"), default="external", help="Privacy mode.")
    p_init.add_argument("--classification", choices=("TBD", "Mini", "Medium", "Mega"), default="TBD")

    # prime
    p_prime = sub.add_parser("prime", help="Return compact session-start snapshot (tasks, memories, docs).")
    p_prime.add_argument("--project-dir", default=".")

    # backlog (single Beads-style task DAG)
    p_bl = sub.add_parser("backlog", help="Manage the single Beads-style task dependency graph.")
    bl_sub = p_bl.add_subparsers(dest="backlog_cmd", required=True)

    bl_create = bl_sub.add_parser("create", help="Create a task with collision-free hash ID.")
    bl_create.add_argument("--project-dir", default=".")
    bl_create.add_argument("--title", required=True)
    bl_create.add_argument("--description", default="")
    bl_create.add_argument("--priority", type=int, default=2)
    bl_create.add_argument("--parent", default=None)
    bl_create.add_argument("--depends-on", action="append", default=[])
    bl_create.add_argument("--owner", default="")

    bl_ready = bl_sub.add_parser("ready", help="List open tasks with all dependencies satisfied.")
    bl_ready.add_argument("--project-dir", default=".")

    bl_claim = bl_sub.add_parser("claim", help="Atomically claim a ready task.")
    bl_claim.add_argument("--project-dir", default=".")
    bl_claim.add_argument("--task-id", required=True)
    bl_claim.add_argument("--owner", required=True)

    bl_close = bl_sub.add_parser("close", help="Close a completed task and unblock dependents.")
    bl_close.add_argument("--project-dir", default=".")
    bl_close.add_argument("--task-id", required=True)
    bl_close.add_argument("--summary", default="")

    bl_list = bl_sub.add_parser("list", help="List tasks.")
    bl_list.add_argument("--project-dir", default=".")
    bl_list.add_argument("--include-closed", action="store_true", default=False)

    bl_compact = bl_sub.add_parser("compact", help="Compact closed tasks into lightweight archive.")
    bl_compact.add_argument("--project-dir", default=".")

    # remember / recall
    p_rem = sub.add_parser("remember", help="Store a durable technical project fact.")
    p_rem.add_argument("--project-dir", default=".")
    p_rem.add_argument("--key", required=True)
    p_rem.add_argument("--note", required=True)
    p_rem.add_argument("--category", default="architecture")

    p_rec = sub.add_parser("recall", help="Recall durable project facts.")
    p_rec.add_argument("--project-dir", default=".")
    p_rec.add_argument("--key", default=None)

    # design (offline anti-slop BM25 engine)
    p_des = sub.add_parser("design", help="Generate offline anti-slop UI/UX design briefs (feeds Stitch).")
    des_sub = p_des.add_subparsers(dest="design_cmd", required=True)

    des_sys = des_sub.add_parser("system", help="Generate a tailored UI/UX design system.")
    des_sys.add_argument("query", help="Product domain and style description.")
    des_sys.add_argument("--project-name", default=None)
    des_sys.add_argument("--stack", default=None)
    des_sys.add_argument("--format", dest="output_format", choices=("markdown", "ascii"), default="markdown")

    des_sub.add_parser("stacks", help="List supported framework stacks.")

    # prompt (DLP-scrubbed Mega Prompts & standalone secret scrubber)
    p_pr = sub.add_parser("prompt", help="Generate DLP-scrubbed Mega Prompts or scrub text.")
    pr_sub = p_pr.add_subparsers(dest="prompt_cmd", required=True)

    pr_gen = pr_sub.add_parser("generate", help="Generate a DLP-scrubbed Mega Prompt (auto-copies to clipboard).")
    pr_gen.add_argument("--project-dir", default=".")
    pr_gen.add_argument("--dept", required=True, choices=("planning", "resourcing", "stitch"))
    pr_gen.add_argument("--idea", default="")
    pr_gen.add_argument("--attach", action="append", default=[])
    pr_gen.add_argument("--no-copy", action="store_true", help="Do not copy the generated prompt to the clipboard.")

    pr_copy = pr_sub.add_parser("copy", help="Copy an existing generated Mega Prompt to the clipboard.")
    pr_copy.add_argument("--project-dir", default=".")
    pr_copy.add_argument("--dept", required=True, choices=("planning", "resourcing", "stitch"))

    pr_scrub = pr_sub.add_parser("scrub", help="Scan and redact secrets from a file via DLP firewall.")
    pr_scrub.add_argument("--file", required=True)

    # doctor (Unified Capability Broker)
    p_doc = sub.add_parser("doctor", help="Inspect all integrated capabilities and fallback paths.")
    p_doc.add_argument("--project-dir", default=".")

    # update (Non-blocking version check + explicit 1-command updater)
    p_upd = sub.add_parser("update", help="Check for or apply Holocube updates from GitHub.")
    p_upd.add_argument("--check", action="store_true", help="Check GitHub for a newer version (default).")
    p_upd.add_argument("--apply", action="store_true", help="Apply the update via agy CLI or git pull.")
    p_upd.add_argument("--force", action="store_true", help="Bypass 24-hour local version cache.")
    p_upd.add_argument("--dry-run", action="store_true", help="Preview the update command without executing.")
    p_upd.add_argument("--project-dir", default=".")

    return parser


def _dispatch(args: argparse.Namespace) -> tuple[str, dict[str, Any]]:
    cmd = args.command

    if cmd == "init":
        return "init", project_init(
            project_dir=args.project_dir,
            name=args.name,
            mode=args.mode,
            classification=args.classification,
        )

    if cmd == "prime":
        data = project_prime(project_dir=args.project_dir)
        pdir = Path(args.project_dir).resolve()
        docs_dir = pdir / ".holocube" / "docs"
        data["docs_present"] = sorted(p.name for p in docs_dir.glob("*.md")) if docs_dir.is_dir() else []
        data["resume_state"] = get_resume_state(pdir)
        graph_json = pdir / "graphify-out" / "graph.json"
        graph_report = pdir / "graphify-out" / "GRAPH_REPORT.md"
        data["graph_available"] = graph_json.is_file()
        data["graph_report_path"] = str(graph_report) if graph_report.is_file() else None
        is_enterprise = data.get("project", {}).get("mode") == "enterprise"
        data["update_status"] = check_for_update(force=False, enterprise_airgap=is_enterprise)
        return "prime", data

    if cmd == "backlog":
        sub = args.backlog_cmd
        if sub == "create":
            return "backlog create", task_create(
                project_dir=args.project_dir,
                title=args.title,
                notes=args.description,
                priority=args.priority,
                parent_id=args.parent,
                blocked_by=args.depends_on,
            )
        if sub == "ready":
            return "backlog ready", task_ready(project_dir=args.project_dir)
        if sub == "claim":
            return "backlog claim", task_claim(
                project_dir=args.project_dir,
                task_id=args.task_id,
                owner=args.owner,
            )
        if sub == "close":
            return "backlog close", task_close(
                project_dir=args.project_dir,
                task_id=args.task_id,
                note=args.summary,
            )
        if sub == "list":
            return "backlog list", task_list(project_dir=args.project_dir, include_closed=args.include_closed)
        if sub == "compact":
            return "backlog compact", task_compact(project_dir=args.project_dir)

    if cmd == "remember":
        return "remember", memory_remember(
            project_dir=args.project_dir,
            key=args.key,
            note=args.note,
            category=args.category,
        )

    if cmd == "recall":
        return "recall", memory_recall(project_dir=args.project_dir, key=args.key)

    if cmd == "design":
        if args.design_cmd == "system":
            return "design system", design_system_generate(
                query=args.query,
                project_name=args.project_name,
                stack=args.stack,
                output_format=args.output_format,
            )
        if args.design_cmd == "stacks":
            stacks = list_supported_stacks()
            return "design stacks", {"count": len(stacks), "stacks": stacks}

    if cmd == "prompt":
        if args.prompt_cmd == "generate":
            return "prompt generate", generate_mega_prompt(
                project_dir=args.project_dir,
                department=args.dept,
                idea=args.idea,
                attach_files=args.attach,
                copy_to_clipboard=not args.no_copy,
            )
        if args.prompt_cmd == "copy":
            return "prompt copy", copy_existing_mega_prompt(
                project_dir=args.project_dir,
                department=args.dept,
            )
        if args.prompt_cmd == "scrub":
            fp = Path(args.file)
            if not fp.is_file():
                raise HolocubeError(
                    error_code="SCRUB_FILE_NOT_FOUND",
                    message=f"File not found: '{fp}'.",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened=f"File '{fp}' does not exist.",
                        why_holocube_stopped="Cannot run DLP scrub on a missing file.",
                        risk_if_ignored="Unscanned outbound text.",
                        action_required="Pass an existing file path to --file.",
                    ),
                )
            scrubbed, rules = scrub_outbound_text(fp.read_text(encoding="utf-8"))
            return "prompt scrub", {
                "file": str(fp.resolve()),
                "clean": len(rules) == 0,
                "rules_triggered": rules,
                "scrubbed_preview_length": len(scrubbed),
            }

    if cmd == "doctor":
        return "doctor", inspect_capabilities(project_dir=args.project_dir)

    if cmd == "update":
        if args.apply:
            return "update apply", apply_update(dry_run=args.dry_run)
        return "update check", check_for_update(force=args.force)

    raise HolocubeError(
        error_code="UNKNOWN_COMMAND",
        message=f"Unknown command: {cmd}",
        exit_code=EXIT_VALIDATION_FAILED,
        ceo_brief=CeoBrief(
            what_happened=f"Unrecognized CLI command '{cmd}'.",
            why_holocube_stopped="Invalid invocation.",
            risk_if_ignored="None.",
            action_required="Run `holocube --help`.",
        ),
    )


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "as_json", False))
    cmd_label = getattr(args, "command", "holocube")
    try:
        cmd_label, data = _dispatch(args)
        payload = build_success_payload(
            command=cmd_label,
            execution_outcome="COMPLETED",
            verification_level="VERIFIED_RUNTIME",
            certification_status="NOT_APPLICABLE",
            data=data,
        )
        return _emit(payload, as_json=as_json)
    except HolocubeError as exc:
        return _emit(build_error_payload(command=cmd_label, err=exc), as_json=as_json)
    except Exception as exc:
        err = HolocubeError(
            error_code="UNEXPECTED_INTERNAL_ERROR",
            message=str(exc),
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened=f"Unexpected internal error: {exc}",
                why_holocube_stopped="Failing closed on unhandled exception.",
                risk_if_ignored="Partial or inconsistent state.",
                action_required="Inspect the traceback or report a bug.",
            ),
        )
        return _emit(build_error_payload(command=cmd_label, err=err), as_json=as_json)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
