"""Holocube M1 primary CLI entrypoint."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from .backup import (
    create_backup,
    export_anchor,
    list_backups,
    prune_backups,
    restore_backup,
    test_restore_backup,
    verify_backup,
)
from .errors import (
    CeoBrief,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .ledger import (
    append_event,
    import_snapshot,
    inspect_ledger_lock,
    rebuild_views,
    recover_torn_tail,
    sync_snapshot,
    verify_ledger,
)
from .output import build_error_payload, build_success_payload, emit_human, emit_json
from .paths import validate_path
from .runtime_detect import detect_runtimes
from .schema_validator import validate_against_schema
from .storage import (
    attach_project,
    create_new_version,
    get_project_status,
    init_project,
    load_project_identity,
    migrate_project,
    resolve_holocube_home,
    zone3_project_dir,
)
from .strict_json import load_file_strict, loads_strict


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _schemas_dir() -> Path:
    return _repo_root() / "core" / "schemas"


def _run_probe_dir(probe_dir: Path) -> dict[str, Any]:
    token = uuid.uuid4().hex[:10]
    probe_file = probe_dir / f".holocube-probe-{token}.tmp"
    try:
        fd = os.open(str(probe_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.write(fd, b"holocube_probe")
        finally:
            os.close(fd)
        content = probe_file.read_bytes()
        probe_file.unlink()
        return {"probe_dir": str(probe_dir), "writable": content == b"holocube_probe", "cleaned_up": True}
    except OSError as exc:
        raise HolocubeError(
            error_code="PERMISSION_PROBE_FAILED",
            message=f"Non-destructive write probe failed in {probe_dir}: {exc}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Holocube could not write a temporary probe file in '{probe_dir}'.",
                why_holocube_stopped="Host OS or sandbox permissions blocked write access.",
                risk_if_ignored="Operations requiring this directory (such as backups or journals) would fail mid-flight.",
                action_required="Grant write permission to the target directory or choose a writable path.",
            ),
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="holocube", add_help=True)
    parser.add_argument("--json", action="store_true", help="Emit machine-readable cli-output v1.0 JSON")
    parser.add_argument("--holocube-home", default=None, help="Override <HOLOCUBE_HOME> storage root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version", help="Print Holocube version and identity")

    p_env = sub.add_parser("env", help="Detect host runtimes against compatibility manifest")
    p_env.add_argument("--probe-dir", default=None, help="Optional directory for non-destructive temp write probe")

    p_json = sub.add_parser("parse-strict-json", help="Strictly parse JSON rejecting duplicate keys")
    p_json.add_argument("input_path", help="Path to JSON file or '-' for stdin")

    p_schema = sub.add_parser("validate-schema", help="Validate JSON document against a Holocube schema")
    p_schema.add_argument("--schema", required=True, help="Schema name (e.g. handover-envelope) or path")
    p_schema.add_argument("--input", required=True, help="Path to JSON input file")

    p_path = sub.add_parser("validate-path", help="Validate path containment, reparse safety, and engine guard")
    p_path.add_argument("--target", required=True, help="Target path to validate")
    p_path.add_argument("--root", action="append", required=True, help="Authorized root directory (repeatable)")
    p_path.add_argument("--allow-unc", action="store_true")
    p_path.add_argument("--forbid-engine-repo", action="store_true")
    p_path.add_argument("--allow-case-collision", action="store_true")

    # M1: project
    p_proj = sub.add_parser("project", help="Manage .holocube project-local workspace and versions")
    proj_sub = p_proj.add_subparsers(dest="subcommand", required=True)

    p_pinit = proj_sub.add_parser("init", help="Initialize .holocube/ in project directory")
    p_pinit.add_argument("--project-dir", default=".")
    p_pinit.add_argument("--name", required=True)
    p_pinit.add_argument("--version-label", default="1.0")
    p_pinit.add_argument("--classification", default="TBD", choices=["TBD", "Mini", "Medium", "Mega"])

    p_pstat = proj_sub.add_parser("status", help="Inspect project identity, ledger, and backups")
    p_pstat.add_argument("--project-dir", default=".")

    p_patt = proj_sub.add_parser("attach", help="Attach moved workspace or stage snapshot read-only")
    p_patt.add_argument("--project-dir", default=".")

    p_pver = proj_sub.add_parser("new-version", help="Create an independent major version record")
    p_pver.add_argument("--project-dir", default=".")
    p_pver.add_argument("--version-label", required=True)
    p_pver.add_argument("--inherit-decision", action="append", default=[])

    p_pmig = proj_sub.add_parser("migrate", help="Explicit SIRRP-journaled project metadata migration")
    p_pmig.add_argument("--project-dir", default=".")

    # M1: ledger
    p_led = sub.add_parser("ledger", help="Zone 3 Umbrella Project Ledger operations")
    led_sub = p_led.add_subparsers(dest="subcommand", required=True)

    p_lapp = led_sub.add_parser("append", help="Append hash-chained event to Zone 3 ledger")
    p_lapp.add_argument("--project-dir", default=".")
    p_lapp.add_argument("--dept", required=True)
    p_lapp.add_argument("--event-type", required=True)
    p_lapp.add_argument("--summary", required=True)
    p_lapp.add_argument("--payload-json", default="{}")
    p_lapp.add_argument("--event-id", default=None)

    p_lver = led_sub.add_parser("verify", help="Verify Zone 3 ledger hash chain and schema")
    p_lver.add_argument("--project-dir", default=".")

    p_lsync = led_sub.add_parser("sync", help="Export read-only portable snapshot to .holocube/ledger-snapshot/")
    p_lsync.add_argument("--project-dir", default=".")
    p_lsync.add_argument("--quarantine-diverged", action="store_true")

    p_lreb = led_sub.add_parser("rebuild-views", help="Reconstruct derived Markdown/JSON views from events.jsonl")
    p_lreb.add_argument("--project-dir", default=".")

    p_llock = led_sub.add_parser("lock-inspect", help="Inspect Zone 3 ledger lock state")
    p_llock.add_argument("--project-dir", default=".")

    p_lrec = led_sub.add_parser("recover-tail", help="Quarantine torn trailing JSONL line")
    p_lrec.add_argument("--project-dir", default=".")

    p_limp = led_sub.add_parser("import-snapshot", help="Stage or reconcile portable snapshot into Zone 3")
    p_limp.add_argument("--project-dir", default=".")
    p_limp.add_argument("--reconcile-accept", action="store_true")

    # M1: backup
    p_bak = sub.add_parser("backup", help="Zone 4 sanitized backups, verification, restore, and prune")
    bak_sub = p_bak.add_subparsers(dest="subcommand", required=True)

    p_bcr = bak_sub.add_parser("create", help="Create a 5-layer sanitized Zone 4 backup")
    p_bcr.add_argument("--project-dir", default=".")
    p_bcr.add_argument("--trigger", default="routine_pre_op")
    p_bcr.add_argument("--pin", action="store_true")
    p_bcr.add_argument("--scope", default="full", choices=["full", "docs-only"])
    p_bcr.add_argument("--idempotency-key", default=None)
    p_bcr.add_argument("--no-git-bundle", action="store_true")

    p_bver = bak_sub.add_parser("verify", help="Verify Zone 4 backups and optional external anchor")
    p_bver.add_argument("--project-dir", default=".")
    p_bver.add_argument("--snapshot-id", default=None)
    p_bver.add_argument("--anchor-file", default=None)

    p_blist = bak_sub.add_parser("list", help="List cataloged backups and any unsealed .staging leftovers")
    p_blist.add_argument("--project-dir", default=".")

    p_banc = bak_sub.add_parser("anchor", help="Export standalone external tamper-evidence anchor")
    p_banc.add_argument("--project-dir", default=".")
    p_banc.add_argument("--export", required=True)

    p_btr = bak_sub.add_parser("test-restore", help="Run isolated Level 3 restoration verification")
    p_btr.add_argument("--project-dir", default=".")
    p_btr.add_argument("--snapshot-id", required=True)
    p_btr.add_argument("--verify-cmd", required=True)

    p_bres = bak_sub.add_parser("restore", help="SIRRP-journaled restore preserving dirty worktree files")
    p_bres.add_argument("--project-dir", default=".")
    p_bres.add_argument("--snapshot-id", required=True)

    p_bpr = bak_sub.add_parser("prune", help="Prune excess unpinned routine backups safely")
    p_bpr.add_argument("--project-dir", default=".")
    p_bpr.add_argument("--keep-routine", type=int, default=10)
    p_bpr.add_argument("--confirm", action="store_true")

    # Declare future M2-M5 commands so they fail honestly with exit 30
    cli_contract = load_file_strict(_schemas_dir() / "cli-contract.json")
    for cmd_name, cmd_meta in cli_contract["commands"].items():
        if not cmd_meta["currently_implemented"]:
            p_future = sub.add_parser(cmd_name, help=f"[{cmd_meta['implemented_in_milestone']}] {cmd_meta['description']}")
            p_future.add_argument("rest", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    cmd = args.command
    as_json = bool(args.json)
    full_cmd = f"{cmd} {args.subcommand}" if hasattr(args, "subcommand") else cmd

    try:
        cmd_spec = cli_contract["commands"].get(cmd)
        if cmd_spec and not cmd_spec["currently_implemented"]:
            milestone = cmd_spec["implemented_in_milestone"]
            cur_ms = load_file_strict(_repo_root() / "core" / "version.json")["current_milestone"]
            raise HolocubeError(
                error_code="MILESTONE_NOT_YET_IMPLEMENTED",
                message=f"Command '{cmd}' is scheduled for Milestone {milestone} and is not implemented in {cur_ms}.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="NOT_STARTED",
                verification_level="NOT_TESTED",
                ceo_brief=CeoBrief(
                    what_happened=f"The '{cmd}' command was invoked during Milestone {cur_ms}.",
                    why_holocube_stopped=f"'{cmd}' belongs to Milestone {milestone} and has not been built yet.",
                    risk_if_ignored="Pretending an unbuilt command succeeded would violate Holocube truthfulness.",
                    action_required=f"Wait until Milestone {milestone} is authorized and implemented.",
                ),
            )

        if cmd == "version":
            v_data = load_file_strict(_repo_root() / "core" / "version.json")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=v_data,
            )
        elif cmd == "env":
            env_data = detect_runtimes(_schemas_dir() / "runtime-compatibility.json")
            if args.probe_dir:
                env_data["write_probe"] = _run_probe_dir(Path(args.probe_dir))
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=env_data,
            )
        elif cmd == "parse-strict-json":
            if args.input_path == "-":
                parsed = loads_strict(sys.stdin.read())
                source_label = "<stdin>"
            else:
                p = Path(args.input_path)
                parsed = load_file_strict(p)
                source_label = str(p)
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data={"source": source_label, "parsed_type": type(parsed).__name__, "value": parsed},
            )
        elif cmd == "validate-schema":
            schema_arg = args.schema
            candidate = Path(schema_arg)
            if not candidate.exists():
                candidate = _schemas_dir() / (schema_arg if schema_arg.endswith(".schema.json") else f"{schema_arg}.schema.json")
            if not candidate.exists():
                raise HolocubeError(
                    error_code="SCHEMA_NOT_FOUND",
                    message=f"Schema {schema_arg!r} not found.",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened=f"Could not locate schema '{schema_arg}'.",
                        why_holocube_stopped="Validation cannot run without the target schema.",
                        risk_if_ignored="Invalid documents could go unchecked.",
                        action_required="Pass a valid schema name from core/schemas/ or an explicit schema file path.",
                    ),
                )
            schema_obj = load_file_strict(candidate)
            doc_obj = load_file_strict(Path(args.input))
            schema_name = candidate.name.removesuffix(".schema.json")
            errs = validate_against_schema(doc_obj, schema_obj, schema_name=schema_name)
            if errs:
                raise HolocubeError(
                    error_code="SCHEMA_VALIDATION_FAILED",
                    message="; ".join(errs),
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened=f"Document '{Path(args.input).name}' failed '{schema_name}' schema validation.",
                        why_holocube_stopped="Required fields, types, or conditional rules were violated.",
                        risk_if_ignored="Malformed data could break downstream engineering workflows.",
                        action_required="Fix the reported schema violations and re-run validation.",
                    ),
                )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data={"schema": candidate.name, "input": args.input, "valid": True},
            )
        elif cmd == "validate-path":
            vp = validate_path(
                args.target,
                args.root,
                allow_unc=bool(args.allow_unc),
                forbid_engine_repo=bool(args.forbid_engine_repo),
                allow_case_collision=bool(args.allow_case_collision),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=vp.to_dict(),
            )
        elif cmd == "project":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "init":
                res = init_project(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    project_name=args.name,
                    version_label=args.version_label,
                    classification=args.classification,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "status":
                res = get_project_status(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "attach":
                res = attach_project(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "new-version":
                res = create_new_version(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_label=args.version_label,
                    inherit_decisions=args.inherit_decision,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "migrate":
                res = migrate_project(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            else:
                raise ValueError(f"Unhandled project subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level=ver_lvl,
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "ledger":
            hc_home = resolve_holocube_home(args.holocube_home)
            pdir, meta = load_project_identity(args.project_dir)
            z3 = zone3_project_dir(hc_home, meta["project_slug"], meta["project_id"])
            sc = args.subcommand
            if sc == "append":
                ev_payload = loads_strict(args.payload_json)
                if not isinstance(ev_payload, dict):
                    raise HolocubeError(
                        error_code="INVALID_PAYLOAD_TYPE",
                        message="--payload-json must be a JSON object.",
                        exit_code=EXIT_VALIDATION_FAILED,
                        ceo_brief=CeoBrief(
                            what_happened="Ledger event payload was not a JSON object.",
                            why_holocube_stopped="Event payloads must be key-value JSON objects.",
                            risk_if_ignored="Malformed event data.",
                            action_required="Pass a JSON object such as '{}'.",
                        ),
                    )
                res = append_event(
                    z3,
                    worktree=str(pdir),
                    version_id=meta["version_id"],
                    actor_department=args.dept,
                    event_type=args.event_type,
                    summary=args.summary,
                    payload=ev_payload,
                    event_id=args.event_id,
                    project_dir=pdir,
                )
            elif sc == "verify":
                v = verify_ledger(z3 / "ledger")
                res = {k: v[k] for k in ("event_count", "last_seq", "last_entry_sha256", "imported_snapshot_state")}
            elif sc == "sync":
                res = sync_snapshot(z3, pdir, quarantine_diverged=bool(args.quarantine_diverged))
            elif sc == "rebuild-views":
                res = rebuild_views(z3, worktree=str(pdir))
            elif sc == "lock-inspect":
                res = inspect_ledger_lock(z3 / "ledger")
            elif sc == "recover-tail":
                res = recover_torn_tail(z3, worktree=str(pdir))
            elif sc == "import-snapshot":
                res = import_snapshot(z3, pdir, reconcile_accept=bool(args.reconcile_accept))
            else:
                raise ValueError(f"Unhandled ledger subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "backup":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = create_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    trigger=args.trigger,
                    pin=True if args.pin else None,
                    scope=args.scope,
                    idempotency_key=args.idempotency_key,
                    include_git_bundle=not bool(args.no_git_bundle),
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "verify":
                res = verify_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                    anchor_file=args.anchor_file,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "list":
                res = list_backups(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "STRUCTURALLY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "anchor":
                res = export_anchor(project_dir=args.project_dir, holocube_home=hc_home, export_path=args.export)
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "test-restore":
                res = test_restore_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                    verify_cmd=args.verify_cmd,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "restore":
                res = restore_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "prune":
                res = prune_backups(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    keep_routine=args.keep_routine,
                    confirm=bool(args.confirm),
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            else:
                raise ValueError(f"Unhandled backup subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level=ver_lvl,
                certification_status=cert,
                data=res,
            )
        else:
            raise HolocubeError(
                error_code="UNKNOWN_COMMAND",
                message=f"Unknown command {cmd!r}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Unknown command '{cmd}' was requested.",
                    why_holocube_stopped="Only commands defined in cli-contract.json are supported.",
                    risk_if_ignored="None.",
                    action_required="Run holocube --help to see supported commands.",
                ),
            )

        emit_json(payload) if as_json else emit_human(payload)
        return 0
    except HolocubeError as exc:
        err_payload = build_error_payload(command=full_cmd, err=exc)
        emit_json(err_payload) if as_json else emit_human(err_payload)
        return exc.exit_code
    except Exception as exc:
        internal = HolocubeError(
            error_code="INTERNAL_IO_ERROR",
            message=str(exc),
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened="An unexpected internal error occurred in Holocube CLI.",
                why_holocube_stopped="Failing closed prevents silent corruption.",
                risk_if_ignored="Partial execution could leave unclear state.",
                action_required="Inspect the error message and report it as a defect.",
            ),
        )
        err_payload = build_error_payload(command=full_cmd, err=internal)
        emit_json(err_payload) if as_json else emit_human(err_payload)
        return internal.exit_code
