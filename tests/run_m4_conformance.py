"""Holocube M4 Conformance Harness.

Tests:
- M4 schemas, specialist registry, capabilities register, CLI contract (M5 inactive)
- Version branching, dirty-worktree protection, safe switching, comparison, archival, security maintenance
- Specialist divisions, permission ceiling, file-ownership conflicts, parallel batch planning
- Handover enforcement, unowned file rejection, Development-Head-gated integration, failed attempt preservation
- M3 follow-up guard improvements: writable_canonical_paths, path traversal, application-level exec-checked
- M4 canonical skills validation and loading
"""

from __future__ import annotations

import argparse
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

from holocube_cli.schema_validator import validate_against_schema  # noqa: E402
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


def _run_cli(args: list[str], cwd: Path | None = None, hc_home: Path | None = None) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "holocube_cli"]
    if hc_home:
        cmd.extend(["--holocube-home", str(hc_home)])
    cmd.append("--json")
    cmd.extend(args)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "core" / "tools")
    proc = subprocess.run(cmd, cwd=str(cwd or REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def _init_git_project(proj_dir: Path, hc_home: Path, name: str) -> str:
    proj_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(proj_dir), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "test@holocube.local"], cwd=str(proj_dir), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "Holocube Test"], cwd=str(proj_dir), capture_output=True, check=True)
    (proj_dir / "src").mkdir(exist_ok=True)
    (proj_dir / "src" / "app.py").write_text("print('v1')\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/app.py"], cwd=str(proj_dir), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init v1"], cwd=str(proj_dir), capture_output=True, check=True)

    rc, pay = _run_cli(["project", "init", "--project-dir", str(proj_dir), "--name", name, "--version-label", "1.0"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pay}"
    return pay["data"]["version_id"]


def run_all() -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def check(test_id: str, title: str, fn: Any) -> None:
        try:
            detail = fn()
            results.append({"test_id": test_id, "title": title, "status": "PASS", "detail": detail})
        except Exception as exc:
            results.append({"test_id": test_id, "title": title, "status": "FAIL", "detail": str(exc)})

    tmp_root = Path(tempfile.mkdtemp(prefix="hc_m4_conf_"))
    try:
        hc_home = tmp_root / "hc_home"
        proj = tmp_root / "proj_alpha"
        v1_id = _init_git_project(proj, hc_home, "Alpha App")

        def t_schema() -> str:
            contract = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-contract.json")
            assert contract["commands"]["version-branch"]["currently_implemented"] is True
            assert contract["commands"]["specialist"]["currently_implemented"] is True
            assert contract["commands"]["task"]["currently_implemented"] is True
            for m5_cmd in ("install", "update", "uninstall", "diag"):
                assert contract["commands"][m5_cmd]["currently_implemented"] is False, f"{m5_cmd} should stay false"
            spec_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "specialist-division.schema.json")
            specs = load_file_strict(REPO_ROOT / "core" / "departments" / "specialists.json")
            errs = validate_against_schema(specs, spec_schema)
            assert not errs, errs
            cap_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "platform-evidence-register.schema.json")
            caps = load_file_strict(REPO_ROOT / "core" / "platform-adapters" / "capabilities.json")
            cerrs = validate_against_schema(caps, cap_schema)
            assert not cerrs, cerrs
            return "M4 schemas, specialists (6), capabilities register, and CLI contract valid; M5 commands remain false."

        def t_ver_create() -> str:
            rc, pay = _run_cli(
                ["version-branch", "create", "--project-dir", str(proj), "--version-label", "2.0", "--inherit-decision", "D-01"],
                hc_home=hc_home,
            )
            assert rc == 0, pay
            v2 = pay["data"]["version"]
            assert v2["inherit_prior_decisions_by_default"] is False
            assert v2["inherited_decision_ids"] == ["D-01"]
            assert v2["git_branch"] == "holocube/v2.0"
            assert (proj / v2["docs_root"] / "VERSION-HISTORY.md").is_file()
            return f"Created {v2['version_id']} on branch {v2['git_branch']} with explicit inheritance only."

        def t_ver_conflict() -> str:
            rc, pay = _run_cli(
                ["version-branch", "create", "--project-dir", str(proj), "--version-label", "2.0"],
                hc_home=hc_home,
            )
            assert rc == 20 and pay.get("error", {}).get("error_code") == "VERSION_ALREADY_EXISTS", pay
            return "Duplicate version label rejected with exit 20 (VERSION_ALREADY_EXISTS)."

        def t_ver_dirty_block() -> str:
            (proj / "src" / "app.py").write_text("print('dirty')\n", encoding="utf-8")
            rc_ls, ls_pay = _run_cli(["version-branch", "list", "--project-dir", str(proj)], hc_home=hc_home)
            assert rc_ls == 0, ls_pay
            v2_id = [v["version_id"] for v in ls_pay["data"]["versions"] if v["version_label"] == "2.0"][0]
            rc_sw, sw_pay = _run_cli(["version-branch", "switch", "--project-dir", str(proj), "--version-id", v2_id], hc_home=hc_home)
            assert rc_sw == 20 and sw_pay.get("error", {}).get("error_code") == "DIRTY_WORKTREE_BLOCKED", sw_pay
            (proj / "src" / "app.py").write_text("print('v1')\n", encoding="utf-8")
            return "Dirty working tree blocked branch switch with exit 20 (DIRTY_WORKTREE_BLOCKED)."

        def t_ver_switch_compare() -> str:
            rc_ls, ls_pay = _run_cli(["version-branch", "list", "--project-dir", str(proj)], hc_home=hc_home)
            v2_id = [v["version_id"] for v in ls_pay["data"]["versions"] if v["version_label"] == "2.0"][0]
            rc_sw, sw_pay = _run_cli(["version-branch", "switch", "--project-dir", str(proj), "--version-id", v2_id], hc_home=hc_home)
            assert rc_sw == 0 and sw_pay["data"]["git_branch"] == "holocube/v2.0", sw_pay
            (proj / "src" / "app.py").write_text("print('v2')\n", encoding="utf-8")
            subprocess.run(["git", "add", "src/app.py"], cwd=str(proj), capture_output=True, check=True)
            subprocess.run(["git", "commit", "-m", "v2 change"], cwd=str(proj), capture_output=True, check=True)
            rc_cmp, cmp_pay = _run_cli(
                ["version-branch", "compare", "--project-dir", str(proj), "--from-version", v1_id, "--to-version", v2_id],
                hc_home=hc_home,
            )
            assert rc_cmp == 0 and "app.py" in (cmp_pay["data"]["git_diff_stat"] or ""), cmp_pay
            return "Safe switch to v2.0 and real Git diff compare verified."

        def t_ver_lifecycle_secmaint() -> str:
            rc_st, st_pay = _run_cli(
                ["version-branch", "set-status", "--project-dir", str(proj), "--version-id", v1_id, "--status", "security_only", "--reason", "LTS security window"],
                hc_home=hc_home,
            )
            assert rc_st == 0 and st_pay["data"]["new_status"] == "security_only", st_pay
            rc_sm, sm_pay = _run_cli(
                [
                    "version-branch", "security-maint", "--project-dir", str(proj),
                    "--version-id", v1_id, "--summary", "Backport auth patch", "--severity", "high",
                ],
                hc_home=hc_home,
            )
            assert rc_sm == 0, sm_pay
            rc_ar, ar_pay = _run_cli(
                ["version-branch", "set-status", "--project-dir", str(proj), "--version-id", v1_id, "--status", "archived", "--reason", "End of life"],
                hc_home=hc_home,
            )
            assert rc_ar == 0 and (proj / ar_pay["data"]["preserved_docs_root"] / "VERSION-HISTORY.md").is_file(), ar_pay
            rc_blk, blk_pay = _run_cli(["version-branch", "switch", "--project-dir", str(proj), "--version-id", v1_id], hc_home=hc_home)
            assert rc_blk == 30 and blk_pay.get("error", {}).get("error_code") == "VERSION_ARCHIVED_READONLY", blk_pay
            return "security_only maintenance, archival preservation, and read-only switch block verified."

        def t_spec_perms() -> str:
            rc_l, l_pay = _run_cli(["specialist", "list"], hc_home=hc_home)
            assert rc_l == 0 and l_pay["data"]["specialist_count"] == 6, l_pay
            rc_d, d_pay = _run_cli(
                [
                    "specialist", "check", "--project-dir", str(proj),
                    "--specialist", "Frontend", "--action", "admin_policy", "--target", "src/ui/a.js", "--permission", "Administer",
                ],
                hc_home=hc_home,
            )
            assert rc_d == 40 and d_pay.get("error", {}).get("error_code") == "SPECIALIST_PERMISSION_DENIED", d_pay
            return "6 canonical specialists listed; Administer denied with exit 40."

        def t_task_conflict_plan() -> str:
            rc1, p1 = _run_cli(
                [
                    "task", "create", "--project-dir", str(proj),
                    "--title", "DB schema", "--description", "Create users table",
                    "--specialist", "Database", "--owned-file", "db/schema.sql",
                ],
                hc_home=hc_home,
            )
            assert rc1 == 0, p1
            t1_id = p1["data"]["task_id"]

            # Overlapping parallel task MUST fail
            rc_ov, p_ov = _run_cli(
                [
                    "task", "create", "--project-dir", str(proj),
                    "--title", "Duplicate DB", "--description", "Conflicting edit",
                    "--specialist", "Backend", "--owned-file", "db/schema.sql",
                ],
                hc_home=hc_home,
            )
            assert rc_ov == 20 and p_ov.get("error", {}).get("error_code") == "FILE_OWNERSHIP_CONFLICT", p_ov

            # Independent UI task can run in parallel with t1
            rc2, p2 = _run_cli(
                [
                    "task", "create", "--project-dir", str(proj),
                    "--title", "UI Shell", "--description", "Build shell",
                    "--specialist", "Frontend", "--owned-file", "src/ui/shell.js",
                ],
                hc_home=hc_home,
            )
            assert rc2 == 0, p2
            t2_id = p2["data"]["task_id"]

            # Dependent serialized task on same file allowed
            rc3, p3 = _run_cli(
                [
                    "task", "create", "--project-dir", str(proj),
                    "--title", "DB index", "--description", "Add index after schema",
                    "--specialist", "Database", "--owned-file", "db/schema.sql",
                    "--depends-on", t1_id, "--execution-mode", "serialized",
                ],
                hc_home=hc_home,
            )
            assert rc3 == 0, p3
            t3_id = p3["data"]["task_id"]

            rc_pl, pl_pay = _run_cli(["task", "plan", "--project-dir", str(proj)], hc_home=hc_home)
            assert rc_pl == 0 and pl_pay["data"]["batch_count"] == 2, pl_pay
            assert sorted(pl_pay["data"]["batches"][0]["task_ids"]) == sorted([t1_id, t2_id])
            assert pl_pay["data"]["batches"][1]["task_ids"] == [t3_id]

            # Starting dependent task early must fail
            rc_st, st_pay = _run_cli(["task", "start", "--project-dir", str(proj), "--task-id", t3_id], hc_home=hc_home)
            assert rc_st == 30 and st_pay.get("error", {}).get("error_code") == "TASK_DEPENDENCY_UNMET", st_pay
            return "Ownership conflict blocked (exit 20), parallel batching verified, early dep start blocked (exit 30)."

        def t_task_handover_integrate() -> str:
            rc_ls, ls_pay = _run_cli(["task", "status", "--project-dir", str(proj)], hc_home=hc_home)
            t1_id = [t["task_id"] for t in ls_pay["data"]["tasks"] if t["title"] == "DB schema"][0]

            rc_st, _ = _run_cli(["task", "start", "--project-dir", str(proj), "--task-id", t1_id], hc_home=hc_home)
            assert rc_st == 0

            # Unowned file modification rejected
            rc_un, un_pay = _run_cli(
                [
                    "task", "handover", "--project-dir", str(proj), "--task-id", t1_id,
                    "--changes-summary", "Oops", "--file-modified", "src/ui/shell.js", "--test-results", "none",
                ],
                hc_home=hc_home,
            )
            assert rc_un == 40 and un_pay.get("error", {}).get("error_code") == "UNOWNED_FILE_MODIFIED", un_pay

            # Valid handover
            rc_ho, ho_pay = _run_cli(
                [
                    "task", "handover", "--project-dir", str(proj), "--task-id", t1_id,
                    "--changes-summary", "Added schema.sql", "--file-modified", "db/schema.sql", "--test-results", "ok",
                ],
                hc_home=hc_home,
            )
            assert rc_ho == 0 and ho_pay["data"]["status"] == "INTEGRATION_PENDING", ho_pay

            # Specialist cannot self-integrate
            rc_self, self_pay = _run_cli(
                [
                    "task", "integrate", "--project-dir", str(proj), "--task-id", t1_id,
                    "--actor", "Database", "--verify-cmd", f"\"{sys.executable}\" -c \"exit(0)\"",
                ],
                hc_home=hc_home,
            )
            assert rc_self == 40 and self_pay.get("error", {}).get("error_code") == "INTEGRATION_AUTHORITY_DENIED", self_pay

            # Failed integration attempt preserved
            rc_fail, fail_pay = _run_cli(
                [
                    "task", "integrate", "--project-dir", str(proj), "--task-id", t1_id,
                    "--actor", "Development-Head", "--verify-cmd", f"\"{sys.executable}\" -c \"import sys; sys.exit(3)\"",
                ],
                hc_home=hc_home,
            )
            assert rc_fail == 20 and fail_pay.get("error", {}).get("error_code") == "INTEGRATION_VERIFICATION_FAILED", fail_pay

            # Successful integration by Development-Head
            rc_ok, ok_pay = _run_cli(
                [
                    "task", "integrate", "--project-dir", str(proj), "--task-id", t1_id,
                    "--actor", "Development-Head", "--verify-cmd", f"\"{sys.executable}\" -c \"print('integrated')\"",
                ],
                hc_home=hc_home,
            )
            assert rc_ok == 0 and ok_pay["data"]["status"] == "INTEGRATED", ok_pay
            assert len(ok_pay["data"]["failed_integration_attempts"]) == 1, ok_pay
            return "Unowned edit blocked, self-integration blocked, failed attempt preserved, verified integration succeeded."

        def t_guard_followup() -> str:
            # Design cannot Modify src/app.py (outside writable_canonical_paths)
            rc_wp, wp_pay = _run_cli(
                [
                    "guard", "check", "--project-dir", str(proj),
                    "--dept", "Design", "--action", "edit_code", "--target", "src/app.py", "--permission", "Modify",
                ],
                hc_home=hc_home,
            )
            assert rc_wp == 40 and wp_pay.get("error", {}).get("error_code") == "DEPARTMENT_PATH_BOUNDARY_DENIED", wp_pay

            # Path traversal denied
            rc_tr, tr_pay = _run_cli(
                [
                    "guard", "check", "--project-dir", str(proj),
                    "--dept", "Development", "--action", "edit_outside", "--target", "../escape.py", "--permission", "Modify",
                ],
                hc_home=hc_home,
            )
            assert rc_tr == 40 and tr_pay.get("error", {}).get("error_code") == "GUARD_PATH_TRAVERSAL_DENIED", tr_pay

            # Application-level wrapper blocks QA Execute BEFORE running command
            rc_exb, exb_pay = _run_cli(
                [
                    "guard", "exec-checked", "--project-dir", str(proj),
                    "--dept", "QA", "--action", "run_mutation", "--target", "src/app.py", "--permission", "Execute",
                    "--", sys.executable, "-c", "print('SHOULD_NOT_RUN')",
                ],
                hc_home=hc_home,
            )
            assert rc_exb == 40 and "SHOULD_NOT_RUN" not in json.dumps(exb_pay), exb_pay

            # Application-level wrapper allows Development Execute
            rc_exo, exo_pay = _run_cli(
                [
                    "guard", "exec-checked", "--project-dir", str(proj),
                    "--dept", "Development", "--action", "run_test", "--target", "tests/", "--permission", "Execute",
                    "--", sys.executable, "-c", "print('GUARDED_OK')",
                ],
                hc_home=hc_home,
            )
            assert rc_exo == 0 and exo_pay["data"]["enforcement_layer"] == "APPLICATION_LEVEL" and "GUARDED_OK" in exo_pay["data"]["stdout"], exo_pay
            return "writable_canonical_paths enforced, path traversal blocked, exec-checked verified at APPLICATION_LEVEL."

        def t_m4_skills() -> str:
            for sid in ("holocube-version-branch", "holocube-specialist-coord"):
                sfile = REPO_ROOT / "skills" / sid / "skill.json"
                rc_v, pv = _run_cli(["skill", "validate", "--skill-file", str(sfile)], hc_home=hc_home)
                assert rc_v == 0, pv
                rc_l, pl = _run_cli(["skill", "load", "--project-dir", str(proj), "--skill-id", sid, "--dept", "Development"], hc_home=hc_home)
                assert rc_l == 0, pl
            return "M4 skills validated and loaded cleanly for Development."

        check("M4-SCHEMA-01", "M4 schemas, specialist registry, capabilities register, CLI contract", t_schema)
        check("M4-VER-01", "Version creation, branch link, and explicit decision inheritance", t_ver_create)
        check("M4-VER-02", "Duplicate version conflict rejection", t_ver_conflict)
        check("M4-VER-03", "Dirty worktree protection before branch switch", t_ver_dirty_block)
        check("M4-VER-04", "Safe branch switch and Git diff compare", t_ver_switch_compare)
        check("M4-VER-05", "Version security maintenance, archival preservation, and read-only guard", t_ver_lifecycle_secmaint)
        check("M4-SPEC-01", "Specialist registry and permission ceiling enforcement", t_spec_perms)
        check("M4-SPEC-02", "File ownership conflict prevention, batch plan, and dependency gate", t_task_conflict_plan)
        check("M4-SPEC-03", "Handover ownership check, self-integration block, preserved failure, verified integration", t_task_handover_integrate)
        check("M4-GUARD-01", "M3 follow-up: writable paths, path traversal, and exec-checked wrapper", t_guard_followup)
        check("M4-SKILL-01", "M4 canonical skills validate and load under Development", t_m4_skills)
    finally:
        _rmtree_readonly(tmp_root)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {
        "suite": "M4-CONFORMANCE",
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
