"""Holocube M0 primary CLI entrypoint."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .output import build_error_payload, build_success_payload, emit_human, emit_json
from .paths import validate_path
from .runtime_detect import detect_runtimes
from .schema_validator import validate_against_schema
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

    # Declare future M1-M5 commands so they fail honestly with exit 30
    cli_contract = load_file_strict(_schemas_dir() / "cli-contract.json")
    for cmd_name, cmd_meta in cli_contract["commands"].items():
        if not cmd_meta["currently_implemented"]:
            p_future = sub.add_parser(cmd_name, help=f"[{cmd_meta['implemented_in_milestone']}] {cmd_meta['description']}")
            p_future.add_argument("rest", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    cmd = args.command
    as_json = bool(args.json)

    try:
        cmd_spec = cli_contract["commands"].get(cmd)
        if cmd_spec and not cmd_spec["currently_implemented"]:
            milestone = cmd_spec["implemented_in_milestone"]
            raise HolocubeError(
                error_code="MILESTONE_NOT_YET_IMPLEMENTED",
                message=f"Command '{cmd}' is scheduled for Milestone {milestone} and is not implemented in M0.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="NOT_STARTED",
                verification_level="NOT_TESTED",
                ceo_brief=CeoBrief(
                    what_happened=f"The '{cmd}' command was invoked during Milestone M0.",
                    why_holocube_stopped=f"'{cmd}' belongs to Milestone {milestone} and has not been built yet.",
                    risk_if_ignored="Pretending an unbuilt command succeeded would violate Holocube truthfulness.",
                    action_required=f"Wait until Milestone {milestone} is authorized and implemented.",
                ),
            )

        if cmd == "version":
            v_data = load_file_strict(_repo_root() / "core" / "version.json")
            payload = build_success_payload(
                command="version",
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
                command="env",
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
                command="parse-strict-json",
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
                command="validate-schema",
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
                command="validate-path",
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=vp.to_dict(),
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
        err_payload = build_error_payload(command=cmd, err=exc)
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
        err_payload = build_error_payload(command=cmd, err=internal)
        emit_json(err_payload) if as_json else emit_human(err_payload)
        return internal.exit_code
