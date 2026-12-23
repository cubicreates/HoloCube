"""Versioned 3-axis CLI output builder conforming to cli-output.schema.json."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any

from .errors import CeoBrief, HolocubeError

CLI_OUTPUT_SCHEMA_VERSION = "1.0"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_success_payload(
    *,
    command: str,
    execution_outcome: str,
    verification_level: str,
    certification_status: str,
    data: dict[str, Any] | None,
) -> dict[str, Any]:
    if certification_status == "CERTIFIED" and (
        execution_outcome != "COMPLETED" or verification_level == "NOT_TESTED"
    ):
        raise ValueError("CERTIFIED status requires COMPLETED execution and non-NOT_TESTED verification.")
    return {
        "cli_output_schema": CLI_OUTPUT_SCHEMA_VERSION,
        "command": command,
        "ok": True,
        "exit_code": 0,
        "runtime_used": f"python-{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "timestamp_utc": utc_now_iso(),
        "outcome": {
            "execution_outcome": execution_outcome,
            "verification_level": verification_level,
            "certification_status": certification_status,
        },
        "data": data,
        "error": None,
    }


def build_error_payload(*, command: str, err: HolocubeError) -> dict[str, Any]:
    return {
        "cli_output_schema": CLI_OUTPUT_SCHEMA_VERSION,
        "command": command,
        "ok": False,
        "exit_code": err.exit_code,
        "runtime_used": f"python-{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
        "timestamp_utc": utc_now_iso(),
        "outcome": {
            "execution_outcome": err.execution_outcome,
            "verification_level": err.verification_level,
            "certification_status": err.certification_status,
        },
        "data": None,
        "error": {
            "error_code": err.error_code,
            "message": err.message,
            "ceo_brief": err.ceo_brief.to_dict(),
        },
    }


def emit_json(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def emit_human(payload: dict[str, Any]) -> None:
    if payload["ok"]:
        sys.stdout.write(
            f"[holocube] {payload['command']}: ok "
            f"(execution={payload['outcome']['execution_outcome']}, "
            f"verification={payload['outcome']['verification_level']}, "
            f"certification={payload['outcome']['certification_status']})\n"
        )
        if payload["data"] is not None:
            sys.stdout.write(json.dumps(payload["data"], indent=2, ensure_ascii=False) + "\n")
    else:
        err = payload["error"]
        brief = err["ceo_brief"]
        sys.stderr.write(
            f"[holocube] ERROR {err['error_code']} (exit {payload['exit_code']}): {err['message']}\n"
            f"  What happened: {brief['what_happened']}\n"
            f"  Why stopped:   {brief['why_holocube_stopped']}\n"
            f"  Risk:          {brief['risk_if_ignored']}\n"
            f"  Action needed: {brief['action_required']}\n"
        )
