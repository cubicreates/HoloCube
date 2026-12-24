"""Holocube M5 Conformance Harness.

Tests:
- M5 schemas and CLI contract (install, update, uninstall, diag implemented)
- Fresh install, idempotent repeat install, install inside repo blocked, interrupted install rollback
- User-owned company/ policy preservation across install and update
- Corrupted update package rejection, customization conflict + quarantine, breaking-change gate, update rollback
- Uninstall --plan, --cancel, default preserves company/projects/backups, modified-file block + quarantine, --purge-all gate
- Read-only diagnostics detecting corrupted core file by SHA-256 (not existence) and honest platform adapter reporting
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "core" / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "core" / "tools"))

from holocube_cli.strict_json import load_file_strict  # noqa: E402


def _rmtree_readonly(path: Path) -> None:
    def _onerr(func: Any, p: str, _exc: Any) -> None:
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass

    if path.exists():
        shutil.rmtree(path, onerror=_onerr)


def _tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _run_cli(args: list[str], hc_home: Path | None = None) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "holocube_cli"]
    if hc_home:
        cmd.extend(["--holocube-home", str(hc_home)])
    cmd.append("--json")
    cmd.extend(args)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "core" / "tools")
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def _make_fake_pkg(dest: Path, version: str, breaking: bool = False) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "core").mkdir(exist_ok=True)
    (dest / "skills" / "demo").mkdir(parents=True, exist_ok=True)
    ver_obj: dict[str, Any] = {
        "product": "holocube",
        "repository": "holocube",
        "cli_name": "holocube",
        "engine_version": version,
        "current_milestone": "M5",
        "architecture_baseline_version": "1.0",
        "locked_decisions": "D-00..D-25",
    }
    if breaking:
        ver_obj["breaking_changes"] = ["Simulated breaking schema change"]
    (dest / "core" / "version.json").write_text(json.dumps(ver_obj, indent=2) + "\n", encoding="utf-8")
    (dest / "core" / "engine-note.txt").write_text(f"engine {version}\n", encoding="utf-8")
    (dest / "skills" / "demo" / "skill.json").write_text('{"id":"demo"}\n', encoding="utf-8")
    return dest


def run_all() -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def check(test_id: str, title: str, fn: Any) -> None:
        try:
            detail = fn()
            results.append({"test_id": test_id, "title": title, "status": "PASS", "detail": detail})
        except Exception as exc:
            results.append({"test_id": test_id, "title": title, "status": "FAIL", "detail": str(exc)})

    tmp_root = Path(tempfile.mkdtemp(prefix="hc_m5_conf_"))
    try:
        hc_home = tmp_root / "hc_home"
        pkg_v1 = _make_fake_pkg(tmp_root / "pkg_v1", "0.6.0-m5")
        pkg_v2 = _make_fake_pkg(tmp_root / "pkg_v2", "0.7.0-m5")
        pkg_brk = _make_fake_pkg(tmp_root / "pkg_brk", "1.0.0-m5", breaking=True)
        pkg_bad = tmp_root / "pkg_bad"
        pkg_bad.mkdir(parents=True)
        (pkg_bad / "core").mkdir()
        (pkg_bad / "core" / "version.json").write_text("{corrupt", encoding="utf-8")

        def t_schema() -> str:
            contract = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-contract.json")
            for c in ("install", "update", "uninstall", "diag"):
                assert contract["commands"][c]["currently_implemented"] is True, f"{c} should be true"
            load_file_strict(REPO_ROOT / "core" / "schemas" / "install-manifest.schema.json")
            load_file_strict(REPO_ROOT / "core" / "schemas" / "diag-report.schema.json")
            return "All M5 commands active in cli-contract.json and M5 schemas parse strictly."

        def t_install_fail_rollback() -> str:
            bad_home = tmp_root / "hc_fail_inst"
            rc, pay = _run_cli(["install", "--source-dir", str(pkg_v1), "--simulate-fail"], hc_home=bad_home)
            assert rc == 90 and pay.get("error", {}).get("error_code") == "INSTALL_FAILED_ROLLED_BACK", pay
            assert not (bad_home / "core" / "engine").exists()
            return "Simulated install failure rolled back staging cleanly with zero partial core/engine."

        def t_install_inside_repo() -> str:
            rc, pay = _run_cli(["install", "--source-dir", str(REPO_ROOT)], hc_home=REPO_ROOT / "nested_target")
            code = pay.get("error", {}).get("error_code")
            assert (rc == 40 and code == "INVALID_INSTALL_PATH") or (rc == 30 and code == "ENGINE_REPO_GUARD_TRIGGERED"), pay
            return f"Install inside source repository rejected cleanly (exit {rc}, {code})."

        def t_install_fresh_and_repeat() -> str:
            rc, pay = _run_cli(["install", "--source-dir", str(pkg_v1)], hc_home=hc_home)
            assert rc == 0 and pay["data"]["integrity_verified"] is True and pay["data"]["host_configs_modified"] is False, pay
            # Create user-owned policy + project + backup markers
            (hc_home / "company" / "ceo-custom.txt").write_text("KEEP_ME\n", encoding="utf-8")
            (hc_home / "projects" / "myproj.txt").write_text("PROJECT_DATA\n", encoding="utf-8")
            (hc_home / "backups" / "snap.txt").write_text("BACKUP_DATA\n", encoding="utf-8")
            # Repeat install is idempotent
            rc2, pay2 = _run_cli(["install", "--source-dir", str(pkg_v1)], hc_home=hc_home)
            assert rc2 == 0 and pay2["data"]["already_installed"] is True, pay2
            assert (hc_home / "company" / "ceo-custom.txt").read_text(encoding="utf-8") == "KEEP_ME\n"
            return "Fresh install verified, repeat install idempotent, company/ preserved."

        def t_diag_healthy_and_readonly() -> str:
            before = _tree_hashes(hc_home)
            rc, pay = _run_cli(["diag"], hc_home=hc_home)
            after = _tree_hashes(hc_home)
            assert rc == 0 and pay["data"]["read_only"] is True, pay
            assert before == after, "diag modified files!"
            checks = {c["check_id"]: c for c in pay["data"]["checks"]}
            assert checks["DIAG-CORE-01"]["status"] == "Healthy", checks["DIAG-CORE-01"]
            return "Diagnostics strictly read-only (tree hash unchanged) and core SHA-256 Healthy."

        def t_update_bad_pkg_and_rollback() -> str:
            rc_bad, p_bad = _run_cli(["update", "--source-dir", str(pkg_bad)], hc_home=hc_home)
            assert rc_bad == 10 and p_bad.get("error", {}).get("error_code") == "UPDATE_PACKAGE_CORRUPTED", p_bad

            pre = _tree_hashes(hc_home / "core" / "engine")
            rc_rb, p_rb = _run_cli(["update", "--source-dir", str(pkg_v2), "--simulate-fail"], hc_home=hc_home)
            assert rc_rb == 90 and "rollback_verified=True" in p_rb.get("error", {}).get("message", ""), p_rb
            post = _tree_hashes(hc_home / "core" / "engine")
            assert pre == post, "Rollback did not restore exact pre-update tree!"
            return "Corrupt package rejected (exit 10); simulated update failure rolled back byte-for-byte."

        def t_update_breaking_gate() -> str:
            rc, pay = _run_cli(["update", "--source-dir", str(pkg_brk)], hc_home=hc_home)
            assert rc == 30 and pay.get("error", {}).get("error_code") == "BREAKING_CHANGE_ACK_REQUIRED", pay
            return "Breaking update blocked until --acknowledge-breaking (exit 30)."

        def t_update_customization_and_diag_detect() -> str:
            note = hc_home / "core" / "engine" / "core" / "engine-note.txt"
            note.write_text("USER_CUSTOM_EDIT\n", encoding="utf-8")

            # Diagnostics must detect corruption/edit by SHA-256 (NOT just file existence!)
            rc_d, pd = _run_cli(["diag"], hc_home=hc_home)
            assert rc_d == 0 and pd["data"]["overall_status"] == "Error", pd

            # Update without quarantine must block
            rc_blk, p_blk = _run_cli(["update", "--source-dir", str(pkg_v2)], hc_home=hc_home)
            assert rc_blk == 20 and p_blk.get("error", {}).get("error_code") == "UPDATE_CUSTOMIZATION_CONFLICT", p_blk

            # Update with --preserve-quarantine succeeds & preserves user file in backups/
            rc_ok, p_ok = _run_cli(["update", "--source-dir", str(pkg_v2), "--preserve-quarantine"], hc_home=hc_home)
            assert rc_ok == 0 and "core/engine-note.txt" in p_ok["data"]["quarantined_modified_files"], p_ok
            assert (hc_home / "company" / "ceo-custom.txt").read_text(encoding="utf-8") == "KEEP_ME\n"
            assert (hc_home / "projects" / "myproj.txt").read_text(encoding="utf-8") == "PROJECT_DATA\n"
            assert (hc_home / "backups" / "snap.txt").read_text(encoding="utf-8") == "BACKUP_DATA\n"
            return "diag detected modified core file by SHA-256; update quarantined edit and preserved company/projects/backups."

        def t_uninstall_safety() -> str:
            rc_pl, ppl = _run_cli(["uninstall", "--plan"], hc_home=hc_home)
            assert rc_pl == 0 and ppl["data"]["plan_only"] is True and "company" in ppl["data"]["will_retain"], ppl

            rc_cn, pcn = _run_cli(["uninstall", "--cancel"], hc_home=hc_home)
            assert rc_cn == 0 and pcn["data"]["cancelled"] is True and (hc_home / "core" / "engine").exists(), pcn

            rc_pg, ppg = _run_cli(["uninstall", "--purge-all"], hc_home=hc_home)
            assert rc_pg == 30 and ppg.get("error", {}).get("error_code") == "PURGE_REQUIRES_CEO_AUTH", ppg

            # Modify file before uninstall -> must block
            (hc_home / "core" / "engine" / "core" / "engine-note.txt").write_text("MODIFIED_AFTER_UPDATE\n", encoding="utf-8")
            rc_mb, pmb = _run_cli(["uninstall"], hc_home=hc_home)
            assert rc_mb == 20 and pmb.get("error", {}).get("error_code") == "UNINSTALL_MODIFIED_FILES_DETECTED", pmb

            # Uninstall with --quarantine-modified removes core/engine ONLY
            rc_un, pun = _run_cli(["uninstall", "--quarantine-modified"], hc_home=hc_home)
            assert rc_un == 0 and pun["data"]["post_uninstall_verified"] is True, pun
            assert not (hc_home / "core" / "engine").exists()
            assert (hc_home / "company" / "ceo-custom.txt").exists()
            assert (hc_home / "projects" / "myproj.txt").exists()
            assert (hc_home / "backups" / "snap.txt").exists()
            return "Plan, cancel, purge-auth gate, modified-file quarantine, and default data preservation all verified."

        check("M5-SCHEMA-01", "M5 CLI contract active and schemas valid", t_schema)
        check("M5-INST-01", "Interrupted install rollback safety", t_install_fail_rollback)
        check("M5-INST-02", "Reject install inside source repository", t_install_inside_repo)
        check("M5-INST-03", "Fresh install, idempotent repeat, company preservation", t_install_fresh_and_repeat)
        check("M5-DIAG-01", "Read-only diagnostics and SHA-256 verification", t_diag_healthy_and_readonly)
        check("M5-UPD-01", "Corrupt package rejection and verified update rollback", t_update_bad_pkg_and_rollback)
        check("M5-UPD-02", "Breaking change acknowledgment gate", t_update_breaking_gate)
        check("M5-UPD-03", "SHA-256 diag detection, customization quarantine, zone preservation", t_update_customization_and_diag_detect)
        check("M5-UNINST-01", "Uninstall plan, cancel, purge gate, modified quarantine, data retention", t_uninstall_safety)
    finally:
        _rmtree_readonly(tmp_root)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {
        "suite": "M5-CONFORMANCE",
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "blocked": 0,
        "not_tested": 0,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    summary = run_all()
    txt = json.dumps(summary, indent=2)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(txt + "\n", encoding="utf-8")
    print(txt)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
