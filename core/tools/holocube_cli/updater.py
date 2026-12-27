"""Holocube Self-Update Check & 1-Command Updater (Zero-Dep Python 3 Stdlib).

- `check_for_update()`: Non-blocking read-only check against GitHub `core/version.json`
  with a 24-hour local cache and strict 2.5s timeout. Automatically skipped in
  `enterprise` air-gap mode so zero outbound network calls occur.
- `apply_update()`: Explicit user-invoked 1-command updater using the host's
  sanctioned mechanism (`agy plugin install github:cubicreates/HoloCube`,
  `git pull --ff-only`, or exact Claude Code / Codex instructions).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .errors import CeoBrief, EXIT_PRECONDITION_BLOCKED, HolocubeError
from .output import utc_now_iso
from .project import repo_root
from .strict_json import load_file_strict, loads_strict

REMOTE_VERSION_URL = "https://raw.githubusercontent.com/cubicreates/HoloCube/main/core/version.json"
GITHUB_PLUGIN_REF = "github:cubicreates/HoloCube"
CACHE_TTL_SECONDS = 86400  # 24 hours


def local_version() -> str:
    vf = repo_root() / "core" / "version.json"
    if vf.is_file():
        data = load_file_strict(vf)
        return str(data.get("engine_version", "0.0.0"))
    return "0.0.0"


def _parse_ver(v: str) -> tuple[int, ...]:
    parts: list[int] = []
    for tok in v.strip().lstrip("v").split("."):
        try:
            parts.append(int(tok))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def _cache_file() -> Path:
    d = Path.home() / ".holocube"
    d.mkdir(parents=True, exist_ok=True)
    return d / "update-check.json"


def format_pip_style_notice(status: dict[str, Any]) -> str | None:
    """Return a pip-style 2-line update notice whenever local and GitHub versions differ."""
    if not status.get("version_mismatch"):
        return None
    cur = status.get("current_version", "unknown")
    lat = status.get("latest_version", "unknown")
    return (
        f"[notice] A new release of holocube is available: {cur} -> {lat}\n"
        f"[notice] To update, run: holocube update --apply  (or: agy plugin install {GITHUB_PLUGIN_REF})\n"
    )


def check_for_update(*, force: bool = False, enterprise_airgap: bool = False) -> dict[str, Any]:
    """Check whether a newer or mismatched Holocube version exists on GitHub (cached 24h, silent on offline)."""
    current = local_version()
    if enterprise_airgap:
        return {
            "current_version": current,
            "latest_version": None,
            "update_available": False,
            "version_mismatch": False,
            "status": "SKIPPED_ENTERPRISE_AIRGAP",
            "checked_utc": utc_now_iso(),
        }

    cache_path = _cache_file()
    now_ts = time.time()
    if not force and cache_path.is_file():
        try:
            cached = load_file_strict(cache_path)
            age = now_ts - float(cached.get("checked_epoch", 0))
            if 0 <= age < CACHE_TTL_SECONDS and isinstance(cached.get("latest_version"), str):
                latest = cached["latest_version"]
                mismatch = latest.strip() != current.strip()
                res: dict[str, Any] = {
                    "current_version": current,
                    "latest_version": latest,
                    "update_available": _parse_ver(latest) > _parse_ver(current),
                    "version_mismatch": mismatch,
                    "status": "CACHED",
                    "checked_utc": cached.get("checked_utc", utc_now_iso()),
                    "update_command": "holocube update --apply",
                }
                notice = format_pip_style_notice(res)
                if notice:
                    res["notice"] = notice.strip()
                return res
        except Exception:
            pass

    try:
        req = urllib.request.Request(
            REMOTE_VERSION_URL,
            headers={"User-Agent": f"holocube-cli/{current}"},
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        remote_data = loads_strict(body)
        latest = str(remote_data.get("engine_version", current)).strip()
        checked_utc = utc_now_iso()
        try:
            cache_path.write_text(
                json.dumps(
                    {
                        "latest_version": latest,
                        "checked_epoch": now_ts,
                        "checked_utc": checked_utc,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
        except Exception:
            pass
        mismatch = latest.strip() != current.strip()
        res = {
            "current_version": current,
            "latest_version": latest,
            "update_available": _parse_ver(latest) > _parse_ver(current),
            "version_mismatch": mismatch,
            "status": "CHECKED_LIVE",
            "checked_utc": checked_utc,
            "update_command": "holocube update --apply",
        }
        notice = format_pip_style_notice(res)
        if notice:
            res["notice"] = notice.strip()
        return res
    except (urllib.error.URLError, TimeoutError, OSError, Exception):
        return {
            "current_version": current,
            "latest_version": None,
            "update_available": False,
            "version_mismatch": False,
            "status": "OFFLINE_OR_UNREACHABLE",
            "checked_utc": utc_now_iso(),
        }


def apply_update(*, dry_run: bool = False) -> dict[str, Any]:
    """Explicitly update Holocube using the host's sanctioned installer (agy CLI or git pull)."""
    root = repo_root()
    current = local_version()

    if (root / ".holocube-engine-repo").is_file() and (root / ".git").exists():
        return {
            "current_version": current,
            "method": "engine_source_repo",
            "executed": False,
            "message": "Running inside the Holocube engine source repository; update via `git pull` manually.",
        }

    agy_bin = shutil.which("agy")
    git_bin = shutil.which("git")

    if agy_bin:
        cmd = [agy_bin, "plugin", "install", GITHUB_PLUGIN_REF]
        if dry_run:
            return {"current_version": current, "method": "agy_cli", "executed": False, "command": cmd}
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise HolocubeError(
                error_code="UPDATE_APPLY_FAILED",
                message=f"`agy plugin install {GITHUB_PLUGIN_REF}` exited {proc.returncode}: {proc.stderr.strip()}",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened="Antigravity CLI plugin update returned a non-zero exit code.",
                    why_holocube_stopped="Refusing to claim update succeeded.",
                    risk_if_ignored="Plugin remains on previous version.",
                    action_required=f"Run `agy plugin install {GITHUB_PLUGIN_REF}` manually or check network access.",
                ),
            )
        return {
            "current_version": current,
            "method": "agy_cli",
            "executed": True,
            "command": cmd,
            "output": proc.stdout.strip(),
        }

    if git_bin and (root / ".git").exists():
        cmd = [git_bin, "-C", str(root), "pull", "--ff-only"]
        if dry_run:
            return {"current_version": current, "method": "git_pull", "executed": False, "command": cmd}
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise HolocubeError(
                error_code="UPDATE_GIT_PULL_FAILED",
                message=f"`git pull --ff-only` failed: {proc.stderr.strip()}",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                ceo_brief=CeoBrief(
                    what_happened="Fast-forward git pull failed in the Holocube plugin directory.",
                    why_holocube_stopped="Local changes or diverged history prevented a clean fast-forward.",
                    risk_if_ignored="Plugin remains on previous version.",
                    action_required="Update manually via your IDE's plugin manager.",
                ),
            )
        return {
            "current_version": current,
            "method": "git_pull",
            "executed": True,
            "command": cmd,
            "output": proc.stdout.strip(),
        }

    return {
        "current_version": current,
        "method": "manual_instructions",
        "executed": False,
        "instructions": {
            "antigravity": f"agy plugin install {GITHUB_PLUGIN_REF}",
            "claude_code": "/plugin update holocube@holocube-marketplace",
            "codex": "Plugins -> Update holocube from https://github.com/cubicreates/HoloCube",
        },
    }
