"""Manifest-driven runtime compatibility detection for Python, Node, Shells, and Git."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .strict_json import load_file_strict

SEMVER_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def parse_semver(raw: str) -> tuple[int, int, int] | None:
    m = SEMVER_RE.search(raw)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def _run_version_cmd(argv: list[str]) -> tuple[bool, str]:
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=5)
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode == 0, out
    except Exception as exc:
        return False, str(exc)


def _eval_compatibility(version_str: str | None, min_ver_str: str) -> str:
    if not version_str:
        return "NOT_INSTALLED"
    v = parse_semver(version_str)
    m = parse_semver(min_ver_str)
    if v is None or m is None:
        return "UNKNOWN_VERSION"
    return "SUPPORTED" if v >= m else "UNSUPPORTED_TOO_OLD"


def detect_runtimes(manifest_path: Path) -> dict[str, Any]:
    """Probe host runtimes and compare against runtime-compatibility.json."""
    manifest = load_file_strict(manifest_path)
    spec = manifest["runtimes"]

    # Python
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_on_path = shutil.which("python3") or shutil.which("python")
    py_launcher = shutil.which("py")

    # Node
    node_exe = shutil.which("node")
    node_ver = None
    if node_exe:
        ok, out = _run_version_cmd([node_exe, "--version"])
        if ok:
            node_ver = out.lstrip("v")

    # PowerShell
    pwsh_exe = shutil.which("pwsh")
    ps_win_exe = shutil.which("powershell")
    ps_ver = None
    ps_surface = None
    if pwsh_exe:
        ok, out = _run_version_cmd([pwsh_exe, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"])
        if ok:
            ps_ver = out
            ps_surface = "pwsh"
    elif ps_win_exe:
        ok, out = _run_version_cmd([ps_win_exe, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"])
        if ok:
            ps_ver = out
            ps_surface = "powershell-5.1"

    # POSIX shell
    sh_exe = shutil.which("bash") or shutil.which("sh")
    if not sh_exe and os.name == "nt":
        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        if git_bash.exists():
            sh_exe = str(git_bash)
    sh_ver = None
    if sh_exe:
        ok, out = _run_version_cmd([sh_exe, "--version"])
        if ok:
            v = parse_semver(out)
            sh_ver = ".".join(map(str, v)) if v else "4.0.0"

    # Git
    git_exe = shutil.which("git")
    git_ver = None
    if git_exe:
        ok, out = _run_version_cmd([git_exe, "--version"])
        if ok:
            v = parse_semver(out)
            git_ver = ".".join(map(str, v)) if v else out

    return {
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python_executable": sys.executable,
        },
        "compatibility_manifest_version": manifest["schema_version"],
        "manifest_last_verified_date": manifest["last_verified_date"],
        "runtimes": {
            "python": {
                "installed": True,
                "version": py_ver,
                "executable": sys.executable,
                "on_path_directly": bool(py_on_path),
                "windows_py_launcher": py_launcher,
                "minimum_supported_version": spec["python"]["minimum_supported_version"],
                "status": _eval_compatibility(py_ver, spec["python"]["minimum_supported_version"]),
            },
            "node": {
                "installed": bool(node_exe and node_ver),
                "version": node_ver,
                "executable": node_exe,
                "minimum_supported_version": spec["node"]["minimum_supported_version"],
                "status": _eval_compatibility(node_ver, spec["node"]["minimum_supported_version"]),
            },
            "powershell": {
                "installed": bool(ps_ver),
                "surface": ps_surface,
                "version": ps_ver,
                "executable": pwsh_exe or ps_win_exe,
                "minimum_supported_version": spec["powershell"]["minimum_supported_version"],
                "status": _eval_compatibility(ps_ver, spec["powershell"]["minimum_supported_version"]),
            },
            "posix_shell": {
                "installed": bool(sh_exe),
                "version": sh_ver,
                "executable": sh_exe,
                "minimum_supported_version": spec["posix_shell"]["minimum_supported_version"],
                "status": _eval_compatibility(sh_ver, spec["posix_shell"]["minimum_supported_version"]),
            },
            "git": {
                "installed": bool(git_exe and git_ver),
                "version": git_ver,
                "executable": git_exe,
                "minimum_supported_version": spec["git"]["minimum_supported_version"],
                "status": _eval_compatibility(git_ver, spec["git"]["minimum_supported_version"]),
            },
        },
        "optional_plugins": {
            "agent_reach": {"installed": bool(shutil.which("agent-reach")), "executable": shutil.which("agent-reach")},
            "agent_browser": {"installed": bool(shutil.which("agent-browser")), "executable": shutil.which("agent-browser")},
            "docker": {"installed": bool(shutil.which("docker")), "executable": shutil.which("docker")},
            "uv": {"installed": bool(shutil.which("uv")), "executable": shutil.which("uv")},
            "ffmpeg": {"installed": bool(shutil.which("ffmpeg")), "executable": shutil.which("ffmpeg")},
            "yt_dlp": {"installed": bool(shutil.which("yt-dlp")), "executable": shutil.which("yt-dlp")},
        },
    }
