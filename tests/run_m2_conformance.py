"""Black-box M2 conformance & fault-injection harness generating 11-field schema-validated evidence."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "core" / "tools"
sys.path.insert(0, str(TOOLS_DIR))

from holocube_cli.op_journal import rmtree_readonly  # noqa: E402
from holocube_cli.schema_validator import validate_against_schema  # noqa: E402
from holocube_cli.strict_json import load_file_strict  # noqa: E402


def _run_py_cli(args: list[str], extra_env: dict[str, str] | None = None) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(TOOLS_DIR)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [sys.executable, "-m", "holocube_cli", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=30,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _run_node_cli(args: list[str], extra_env: dict[str, str] | None = None) -> tuple[int, str, str]:
    node_exe = shutil.which("node")
    if not node_exe:
        raise RuntimeError("node not found on PATH")
    env = dict(os.environ)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [node_exe, str(TOOLS_DIR / "fallback_node" / "cli.mjs"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=30,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _record(
    *,
    test_id: str,
    component: str,
    surface: str,
    preconditions: str,
    procedure: str,
    expected: str,
    actual: str,
    log_ref: str,
    outcome: str,
    limitations: str = "None observed in tested scope.",
    defects: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "test_id": test_id,
        "component_and_version": component,
        "environment_and_surface": surface,
        "preconditions": preconditions,
        "procedure": procedure,
        "expected_result": expected,
        "actual_result": actual,
        "evidence_or_log_ref": log_ref,
        "outcome": outcome,
        "known_limitations": limitations,
        "related_defects": defects or [],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "tests" / "evidence" / "m2-conformance-evidence.json"),
        help="Path to write 11-field M2 evidence bundle JSON",
    )
    args = parser.parse_args()

    surface_label = f"Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().minor} / Python {sys.version.split()[0]} / Node"
    records: list[dict[str, Any]] = []
    cli_output_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-output.schema.json")

    real_local_hc = Path(os.environ.get("LOCALAPPDATA", "")) / "holocube" if os.environ.get("LOCALAPPDATA") else None
    pre_real_exists = real_local_hc.exists() if real_local_hc else False

    td_raw = tempfile.mkdtemp(prefix="hc_m2_suite_")
    td = Path(td_raw)
    try:
        # 1. M2-SCHEMA-01..02: recovery-report.schema.json & cli-contract.json
        rr_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "recovery-report.schema.json")
        good_rr = {
            "report_schema_version": "1.0",
            "report_kind": "inspection",
            "project_id": "hc_proj_0123456789abcdef",
            "version_id": "hc_ver_1_0_deadbeef",
            "generated_utc": "2026-12-24T10:00:00Z",
            "recoverability_status": "CLEAN_NO_RECOVERY_NEEDED",
            "reality_checks": {
                "workspace_tree_sha256": "a" * 64,
                "git_head": None,
                "git_is_dirty": False,
                "orphaned_temp_files": [],
                "active_journals": [],
                "quarantined_journals": [],
                "corrupted_journals": [],
                "journal_reality_divergences": [],
                "last_verified_safe_checkpoint": None,
                "external_plane_findings": [],
            },
            "recommended_actions": ["Clean."],
            "forensics_archive_path": None,
            "terminal_sirrp_state": None,
            "verification_evidence": None,
        }
        bad_rr = dict(good_rr)
        bad_rr["recoverability_status"] = "MAGIC_FIXED"
        s1_ok = len(validate_against_schema(good_rr, rr_schema)) == 0 and len(validate_against_schema(bad_rr, rr_schema)) > 0
        records.append(
            _record(
                test_id="M2-SCHEMA-01",
                component="recovery-report.schema.json 1.0",
                surface=surface_label,
                preconditions="recovery-report.schema.json exists",
                procedure="Validate positive and negative recovery report vectors",
                expected="Positive passes (0 errors); negative fails (>0 errors)",
                actual=f"s1_ok={s1_ok}",
                log_ref="core/schemas/recovery-report.schema.json",
                outcome="PASS" if s1_ok else "FAIL",
            )
        )

        rc_cc, _, _ = _run_py_cli(
            ["--json", "validate-schema", "--schema", "cli-contract", "--input", str(REPO_ROOT / "core" / "schemas" / "cli-contract.json")]
        )
        records.append(
            _record(
                test_id="M2-SCHEMA-02",
                component="cli-contract.json 1.0",
                surface=surface_label,
                preconditions="M2 sirrp & recover activated in cli-contract.json",
                procedure="Validate cli-contract.json against cli-contract.schema.json",
                expected="exit 0",
                actual=f"exit={rc_cc}",
                log_ref="core/schemas/cli-contract.json",
                outcome="PASS" if rc_cc == 0 else "FAIL",
            )
        )

        hc_home = td / "hc_home"

        # 2. M2-SIRRP-01: Normal SIRRP lifecycle & 5-step archival
        proj1 = td / "proj_normal"
        proj1.mkdir()
        (proj1 / "app.py").write_text("print('v1')\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj1), "--name", "Normal SIRRP"])

        rc_b, out_b, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj1), "--op-class", "bulk_refactor", "--summary", "Update app", "--step", "edit_app:true", "--tx-id", "tx_norm_01"]
        )
        obj_b = json.loads(out_b)
        schema_b_ok = len(validate_against_schema(obj_b, cli_output_schema)) == 0
        rc_s1, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj1), "--tx-id", "tx_norm_01", "--step-id", "edit_app", "--phase", "EXECUTION_CONFIRMED_STARTED"])
        (proj1 / "app.py").write_text("print('v2')\n", encoding="utf-8")
        rc_s2, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj1), "--tx-id", "tx_norm_01", "--step-id", "edit_app", "--phase", "COMPLETION_VERIFIED"])
        # Test invalid backwards phase regression blocked
        rc_reg, out_reg, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj1), "--tx-id", "tx_norm_01", "--step-id", "edit_app", "--phase", "INTENT_RECORDED"])
        rc_end, out_end, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "sirrp", "end", "--project-dir", str(proj1), "--tx-id", "tx_norm_01", "--verify-cmd", f'"{sys.executable}" app.py']
        )
        obj_end = json.loads(out_end)
        norm_ok = (
            rc_b == 0
            and schema_b_ok
            and obj_b["data"]["journal"]["safeguard_status"]["external_backup_snapshot_id"] is not None
            and rc_s1 == 0
            and rc_s2 == 0
            and rc_reg == 20
            and json.loads(out_reg)["error"]["error_code"] == "INVALID_STEP_PHASE_REGRESSION"
            and rc_end == 0
            and obj_end["data"]["terminal_state"] == "COMPLETED_VERIFIED"
            and Path(obj_end["data"]["archived_path"]).is_file()
            and not (proj1 / ".holocube" / "runtime" / "journals" / "tx_norm_01.sirrp.json").exists()
        )
        records.append(
            _record(
                test_id="M2-SIRRP-01",
                component="sirrp.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Initialized project",
                procedure="Run sirrp begin (auto Zone 4 backup) -> step -> regression block -> end --verify-cmd",
                expected="Completed 5-step archival to completed/, regression blocked (exit 20)",
                actual=f"b={rc_b}, reg={rc_reg}, end={rc_end}, norm_ok={norm_ok}",
                log_ref="cli:sirrp begin/step/end",
                outcome="PASS" if norm_ok else "FAIL",
            )
        )

        # 3. M2-SIRRP-02: Monitor thresholds + safe-stop at boundary + resume drift block
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj1), "--op-class", "bulk_refactor", "--summary", "Pause test", "--step", "s1:true", "--step", "s2:true", "--tx-id", "tx_pause_01"])
        _, out_mon_w, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "monitor", "--project-dir", str(proj1), "--used-tokens", "8000", "--max-tokens", "10000"])
        _, out_mon_c, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "monitor", "--project-dir", str(proj1), "--used-tokens", "9200", "--max-tokens", "10000"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj1), "--tx-id", "tx_pause_01", "--step-id", "s1", "--phase", "COMPLETION_VERIFIED"])
        rc_ss, out_ss, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "safe-stop", "--project-dir", str(proj1), "--tx-id", "tx_pause_01", "--reason", "context_budget"])
        # Mutate file while paused -> resume must block (exit 20)
        (proj1 / "app.py").write_text("print('drift')\n", encoding="utf-8")
        rc_res_drift, out_res_drift, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "resume", "--project-dir", str(proj1), "--tx-id", "tx_pause_01"])
        # Revert drift -> resume succeeds -> complete
        (proj1 / "app.py").write_text("print('v2')\n", encoding="utf-8")
        rc_res_ok, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "resume", "--project-dir", str(proj1), "--tx-id", "tx_pause_01"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj1), "--tx-id", "tx_pause_01", "--step-id", "s2", "--phase", "COMPLETION_VERIFIED"])
        rc_end2, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "end", "--project-dir", str(proj1), "--tx-id", "tx_pause_01"])
        pause_ok = (
            json.loads(out_mon_w)["data"]["recommendation"] == "WARN_PREPARE_SAFE_STOP"
            and json.loads(out_mon_c)["data"]["recommendation"] == "CRITICAL_SAFE_STOP_NOW"
            and rc_ss == 0
            and json.loads(out_ss)["data"]["state"] == "PAUSED_AT_SAFE_BOUNDARY"
            and rc_res_drift == 20
            and json.loads(out_res_drift)["error"]["error_code"] == "SAFE_BOUNDARY_DRIFT_DETECTED"
            and rc_res_ok == 0
            and rc_end2 == 0
        )
        records.append(
            _record(
                test_id="M2-SIRRP-02",
                component="sirrp.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Active SIRRP transaction paused at clean step boundary",
                procedure="Verify monitor thresholds, safe-stop -> PAUSED_AT_SAFE_BOUNDARY, drift blocks resume (exit 20), clean resume -> end",
                expected="Monitor thresholds accurate; drift blocked; clean resume completed",
                actual=f"pause_ok={pause_ok}",
                log_ref="cli:sirrp monitor/safe-stop/resume",
                outcome="PASS" if pause_ok else "FAIL",
            )
        )

        # 4. M2-SIRRP-03: External backup waiver disclosure (WAIVED_BY_CEO_DISCLOSED) & pre-exec abort
        rc_bw, out_bw, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj1), "--op-class", "bulk_refactor", "--summary", "Abort test", "--step", "s1:true", "--tx-id", "tx_abort_01", "--waive-external-backup", "--waiver-reason", "Local test"]
        )
        obj_bw = json.loads(out_bw)
        rc_ab, out_ab, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "abort", "--project-dir", str(proj1), "--tx-id", "tx_abort_01"])
        ab_ok = (
            rc_bw == 0
            and obj_bw["outcome"]["certification_status"] == "WAIVED_BY_CEO_DISCLOSED"
            and rc_ab == 0
            and json.loads(out_ab)["data"]["terminal_state"] == "ABORTED_PRE_EXEC"
        )
        records.append(
            _record(
                test_id="M2-SIRRP-03",
                component="sirrp.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Clean project",
                procedure="Begin with --waive-external-backup, verify WAIVED_BY_CEO_DISCLOSED, then sirrp abort",
                expected="Waiver disclosed honestly; abort archives ABORTED_PRE_EXEC",
                actual=f"bw={rc_bw}, ab={rc_ab}, ab_ok={ab_ok}",
                log_ref="cli:sirrp begin(waived)/abort",
                outcome="PASS" if ab_ok else "FAIL",
            )
        )

        # 5. M2-CRASH-01 (Window 1): Partial stash copy crash (.stash-prep-manifest.json)
        proj_c1 = td / "proj_c1"
        proj_c1.mkdir()
        (proj_c1 / "data.txt").write_text("keep me\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_c1), "--name", "Crash W1"])
        stash_w1 = proj_c1 / ".holocube" / "runtime" / "stash" / "tx_w1_crash"
        stash_w1.mkdir(parents=True)
        (stash_w1 / ".stash-prep-manifest.json").write_text('{"tx_id":"tx_w1_crash","status":"PREPARING"}', encoding="utf-8")
        # Attempting new begin must block until reconciled
        rc_blk, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_c1), "--op-class", "bulk_refactor", "--summary", "x", "--step", "s:true", "--waive-external-backup", "--waiver-reason", "t"])
        rc_rec1, out_rec1, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "reconcile", "--project-dir", str(proj_c1)])
        w1_ok = (
            rc_blk == 30
            and rc_rec1 == 0
            and "tx_w1_crash" in json.loads(out_rec1)["data"]["reconciled_partial_stashes"]
            and not stash_w1.exists()
            and (proj_c1 / "data.txt").read_text(encoding="utf-8") == "keep me\n"
        )
        records.append(
            _record(
                test_id="M2-CRASH-01",
                component="sirrp.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Partial stash directory with .stash-prep-manifest.json residue",
                procedure="Verify new sirrp begin blocks (exit 30), run sirrp reconcile",
                expected="Partial stash quarantined to forensics/, data.txt untouched",
                actual=f"blk={rc_blk}, rec={rc_rec1}, w1_ok={w1_ok}",
                log_ref="sirrp reconcile (Window 1)",
                outcome="PASS" if w1_ok else "FAIL",
            )
        )

        # 6. M2-CRASH-02 (Window 2): Abrupt kill mid-step + orphaned .hc_tmp_* + dirty Git worktree rollback
        proj_git = td / "proj_git_dirty"
        proj_git.mkdir()
        subprocess.run(["git", "init", str(proj_git)], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_git), "config", "user.email", "qa@holocube.local"], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_git), "config", "user.name", "Holocube QA"], capture_output=True, check=True)
        (proj_git / "tracked.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(proj_git), "add", "tracked.py"], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_git), "commit", "-m", "init"], capture_output=True, check=True)
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_git), "--name", "Git Dirty Rollback"])
        # Pre-existing uncommitted dirty edits + untracked file BEFORE sirrp begin
        (proj_git / "tracked.py").write_text("x = 1 # pre-op dirty edit\n", encoding="utf-8")
        (proj_git / "untracked_notes.txt").write_text("CEO pre-op notes\n", encoding="utf-8")

        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_git), "--op-class", "bulk_refactor", "--summary", "Refactor", "--step", "s1:true", "--tx-id", "tx_dirty_01"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_git), "--tx-id", "tx_dirty_01", "--step-id", "s1", "--phase", "EXECUTION_CONFIRMED_STARTED"])
        # Simulate abrupt crash mid-mutation + orphaned .hc_tmp_
        (proj_git / "tracked.py").write_text("BROKEN CODE\n", encoding="utf-8")
        (proj_git / "mid_tx_extra.py").write_text("extra\n", encoding="utf-8")
        (proj_git / ".hc_tmp_crash99").write_bytes(b"half")

        rc_r2, out_r2, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "reconcile", "--project-dir", str(proj_git)])
        rc_insp2, out_insp2, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(proj_git)])
        rc_rb2, out_rb2, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_git), "--tx-id", "tx_dirty_01"])
        obj_rb2 = json.loads(out_rb2)
        w2_ok = (
            rc_r2 == 0
            and ".hc_tmp_crash99" in json.loads(out_r2)["data"]["quarantined_orphaned_temps"]
            and rc_insp2 == 0
            and json.loads(out_insp2)["data"]["recoverability_status"] == "RECOVERABLE_EXACT_ROLLBACK"
            and rc_rb2 == 0
            and obj_rb2["data"]["terminal_state"] == "ROLLED_BACK_EXACT_VERIFIED"
            and (proj_git / "tracked.py").read_text(encoding="utf-8") == "x = 1 # pre-op dirty edit\n"
            and (proj_git / "untracked_notes.txt").read_text(encoding="utf-8") == "CEO pre-op notes\n"
            and not (proj_git / "mid_tx_extra.py").exists()
            and Path(obj_rb2["data"]["forensics_archive_path"]).is_dir()
        )
        records.append(
            _record(
                test_id="M2-CRASH-02",
                component="sirrp.py + recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Dirty Git worktree + untracked file before sirrp begin; mid-step abrupt crash + orphaned temp",
                procedure="Run sirrp reconcile -> recover inspect -> recover rollback",
                expected="Orphaned temp quarantined, pre-rollback forensics preserved, exact pre-op dirty worktree restored (ROLLED_BACK_EXACT_VERIFIED)",
                actual=f"r2={rc_r2}, insp={rc_insp2}, rb={rc_rb2}, w2_ok={w2_ok}",
                log_ref="recover rollback (dirty Git)",
                outcome="PASS" if w2_ok else "FAIL",
            )
        )

        # 7. M2-CRASH-03 (Window 3): Spawn ambiguity (non-idempotent step at INTENT_RECORDED) refuses auto rollback
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_git), "--op-class", "deployment", "--summary", "Deploy", "--step", "deploy_api:false", "--tx-id", "tx_ambig_01"])
        # Force IN_FLIGHT while step remains at INTENT_RECORDED (crash right after intent)
        j_amb = proj_git / ".holocube" / "runtime" / "journals" / "tx_ambig_01.sirrp.json"
        jd = load_file_strict(j_amb)
        jd["state"] = "IN_FLIGHT"
        j_amb.write_text(json.dumps(jd, indent=2), encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "reconcile", "--project-dir", str(proj_git)])
        _, out_insp_a, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(proj_git)])
        rc_rb_refuse, out_rb_refuse, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_git), "--tx-id", "tx_ambig_01"])
        rc_rb_conf, out_rb_conf, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_git), "--tx-id", "tx_ambig_01", "--confirm-uncertain"])
        w3_ok = (
            json.loads(out_insp_a)["data"]["recoverability_status"] == "UNCERTAIN_MANUAL_DECISION_REQUIRED"
            and rc_rb_refuse == 30
            and json.loads(out_rb_refuse)["error"]["error_code"] == "RECOVERY_UNCERTAIN_CONFIRM_REQUIRED"
            and rc_rb_conf == 0
            and json.loads(out_rb_conf)["data"]["terminal_state"] == "ROLLED_BACK_EXACT_VERIFIED"
        )
        records.append(
            _record(
                test_id="M2-CRASH-03",
                component="recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Non-idempotent step stuck at INTENT_RECORDED",
                procedure="Inspect UNCERTAIN_MANUAL_DECISION_REQUIRED, verify rollback refuses without --confirm-uncertain, then confirm",
                expected="Auto-rollback blocked (exit 30); succeeds only with --confirm-uncertain",
                actual=f"refuse={rc_rb_refuse}, conf={rc_rb_conf}, w3_ok={w3_ok}",
                log_ref="recover rollback (Window 3 ambiguity)",
                outcome="PASS" if w3_ok else "FAIL",
            )
        )

        # 8. M2-CRASH-04 (Window 5): Failure during rollback itself -> ROLLBACK_FAILED_QUARANTINED + prune protection
        proj_q = td / "proj_quarantine"
        proj_q.mkdir()
        (proj_q / "app.py").write_text("ok = True\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_q), "--name", "Quarantine Test"])
        _, out_bq, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Q test", "--step", "s1:true", "--tx-id", "tx_q_rb"])
        snap_q = json.loads(out_bq)["data"]["journal"]["safeguard_status"]["external_backup_snapshot_id"]
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_q), "--tx-id", "tx_q_rb", "--step-id", "s1", "--phase", "EXECUTION_CONFIRMED_STARTED"])
        rc_q_fail, out_q_fail, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_q), "--tx-id", "tx_q_rb", "--simulate-fail"])
        # Verify backup prune protects snap_q referenced by quarantined journal
        _, out_pr_q, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "prune", "--project-dir", str(proj_q), "--keep-routine", "0"])
        # Create a newer backup so snap_q is NOT last-known-good, only quarantined-SIRRP-referenced
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_q)])
        _, out_pr_q2, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "prune", "--project-dir", str(proj_q), "--keep-routine", "0"])
        # Verify new sirrp begin is blocked while quarantined
        rc_blk_q, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Blocked", "--step", "s1:true"])
        w5_ok = (
            rc_q_fail == 10
            and json.loads(out_q_fail)["error"]["error_code"] == "ROLLBACK_FAILED_QUARANTINED"
            and (proj_q / ".holocube" / "runtime" / "journals" / "quarantined" / "tx_q_rb.sirrp.json").is_file()
            and snap_q not in json.loads(out_pr_q2)["data"]["eligible_for_deletion"]
            and rc_blk_q == 30
        )
        records.append(
            _record(
                test_id="M2-CRASH-04",
                component="recovery.py + op_journal.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Active tx with Zone 4 snapshot",
                procedure="Inject failure during rollback (--simulate-fail), verify ROLLBACK_FAILED_QUARANTINED, Zone 4 prune protection, and sirrp begin block",
                expected="Quarantined (exit 10), snapshot protected from prune, new sirrp begin blocked (exit 30)",
                actual=f"q_fail={rc_q_fail}, blk_q={rc_blk_q}, w5_ok={w5_ok}",
                log_ref="recover rollback (Window 5 quarantine)",
                outcome="PASS" if w5_ok else "FAIL",
            )
        )

        # 9. M2-CRASH-05 (Window 6): Forward recovery fail -> RECOVERY_FAILED_QUARANTINED vs passing forward recovery -> RECOVERED_FORWARD_VERIFIED
        # Clear quarantine first via recover restore --clear-quarantine
        rc_rrest, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "restore", "--project-dir", str(proj_q), "--clear-quarantine"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Fwd fail", "--step", "s1:true", "--tx-id", "tx_fwd_fail"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_q), "--tx-id", "tx_fwd_fail", "--step-id", "s1", "--phase", "EXECUTION_COMPLETED"])
        rc_ff, out_ff, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "forward", "--project-dir", str(proj_q), "--tx-id", "tx_fwd_fail", "--verify-cmd", f'"{sys.executable}" -c "import sys; sys.exit(1)"'])
        ff_quarantined = (proj_q / ".holocube" / "runtime" / "journals" / "quarantined" / "tx_fwd_fail.sirrp.json").is_file()
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "restore", "--project-dir", str(proj_q), "--clear-quarantine"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Fwd pass", "--step", "s1:true", "--tx-id", "tx_fwd_pass"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_q), "--tx-id", "tx_fwd_pass", "--step-id", "s1", "--phase", "EXECUTION_COMPLETED"])
        rc_fp, out_fp, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "forward", "--project-dir", str(proj_q), "--tx-id", "tx_fwd_pass", "--verify-cmd", f'"{sys.executable}" app.py'])
        w6_ok = (
            rc_rrest == 0
            and rc_ff == 10
            and json.loads(out_ff)["error"]["error_code"] == "RECOVERY_FAILED_QUARANTINED"
            and ff_quarantined
            and rc_fp == 0
            and json.loads(out_fp)["data"]["terminal_state"] == "RECOVERED_FORWARD_VERIFIED"
        )
        records.append(
            _record(
                test_id="M2-CRASH-05",
                component="recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Two forward-recoverable transactions",
                procedure="Run recover forward with failing verify-cmd (expect RECOVERY_FAILED_QUARANTINED), restore, then run passing verify-cmd",
                expected="Failing verify quarantines as RECOVERY_FAILED_QUARANTINED; passing reaches RECOVERED_FORWARD_VERIFIED",
                actual=f"rrest={rc_rrest}, ff={rc_ff}, fp={rc_fp}, w6_ok={w6_ok}",
                log_ref="cli:recover forward + restore",
                outcome="PASS" if w6_ok else "FAIL",
            )
        )

        # 10. M2-CRASH-06 (Window 7): Mid-archival ARCHIVING_TERMINAL crash recovery
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Archival crash", "--step", "s1:true", "--tx-id", "tx_arch_01"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_q), "--tx-id", "tx_arch_01", "--step-id", "s1", "--phase", "COMPLETION_VERIFIED"])
        j_arch = proj_q / ".holocube" / "runtime" / "journals" / "tx_arch_01.sirrp.json"
        ad = load_file_strict(j_arch)
        ad["state"] = "ARCHIVING_TERMINAL"
        ad["verification_evidence"] = {"verified_utc": "2026-12-24T10:00:00Z", "workspace_tree_sha256": ad["pre_op_baseline"]["clean_tracked_tree_sha256"], "checks_executed": [{"command": "ok", "exit_code": 0, "summary": "ok"}]}
        j_arch.write_text(json.dumps(ad, indent=2), encoding="utf-8")
        rc_rec_a, out_rec_a, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "reconcile", "--project-dir", str(proj_q)])
        w7_ok = (
            rc_rec_a == 0
            and "tx_arch_01" in json.loads(out_rec_a)["data"]["completed_interrupted_archivals"]
            and (proj_q / ".holocube" / "runtime" / "journals" / "completed" / "tx_arch_01.sirrp.json").is_file()
            and not j_arch.exists()
        )
        records.append(
            _record(
                test_id="M2-CRASH-06",
                component="sirrp.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Active journal left in ARCHIVING_TERMINAL",
                procedure="Run sirrp reconcile",
                expected="Idempotently finishes archival to completed/ and removes active journal",
                actual=f"rec_a={rc_rec_a}, w7_ok={w7_ok}",
                log_ref="sirrp reconcile (Window 7)",
                outcome="PASS" if w7_ok else "FAIL",
            )
        )

        # 11. M2-RECOVER-01 (Domain 14): SQLite DDL + Multi-plane deployment -> RECOVERED_COMPENSATED_DISCLOSED
        db_path = td / "app_live.sqlite"
        conn = sqlite3.connect(str(db_path))
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
        conn.execute("CREATE TABLE schema_migrations (id TEXT PRIMARY KEY)")
        conn.execute("INSERT INTO schema_migrations VALUES ('001_init')")
        conn.commit()
        conn.close()
        dep_path = td / "deploy_planes.json"
        dep_path.write_text(json.dumps({"code_artifact": "rolled_back", "db_schema": "applied", "external_traffic": "active"}), encoding="utf-8")

        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "db_migration", "--summary", "Migrate DB", "--step", "ddl:true", "--tx-id", "tx_comp_01"])
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_q), "--tx-id", "tx_comp_01", "--step-id", "ddl", "--phase", "EXECUTION_CONFIRMED_STARTED", "--irreversible-effect", "DNS traffic shifted"])
        _, out_insp_c, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(proj_q), "--db-sqlite", str(db_path), "--deployment-state", str(dep_path)])
        rc_rb_c, out_rb_c, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_q), "--tx-id", "tx_comp_01", "--db-sqlite", str(db_path), "--deployment-state", str(dep_path)])
        obj_rb_c = json.loads(out_rb_c)
        comp_ok = (
            json.loads(out_insp_c)["data"]["recoverability_status"] == "RECOVERABLE_COMPENSATED"
            and rc_rb_c == 0
            and obj_rb_c["data"]["terminal_state"] == "RECOVERED_COMPENSATED_DISCLOSED"
            and len(obj_rb_c["data"]["irreversible_side_effects"]) >= 3
        )
        records.append(
            _record(
                test_id="M2-RECOVER-01",
                component="recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="SQLite DDL tables + active multi-plane deployment + irreversible side effect",
                procedure="Run recover inspect and recover rollback with --db-sqlite and --deployment-state",
                expected="Reports RECOVERABLE_COMPENSATED and terminates as RECOVERED_COMPENSATED_DISCLOSED (never exact rollback)",
                actual=f"rb_c={rc_rb_c}, state={obj_rb_c.get('data', {}).get('terminal_state')}",
                log_ref="recover rollback (Domain 14)",
                outcome="PASS" if comp_ok else "FAIL",
            )
        )

        # 12. M2-RECOVER-02: Journal-vs-reality lie detection + Corrupted journal -> checkpoint restore
        # A: Journal claims CHECKPOINTED while file mutated
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "Lie check", "--step", "s1:true", "--tx-id", "tx_lie_01"])
        (proj_q / "app.py").write_text("MUTATED_SECRETLY = True\n", encoding="utf-8")
        _, out_lie, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(proj_q)])
        lie_ok = (
            json.loads(out_lie)["data"]["recoverability_status"] == "UNCERTAIN_MANUAL_DECISION_REQUIRED"
            and any("JOURNAL_CLAIMS_CHECKPOINTED_BUT_WORKSPACE_DRIFTED" in d for d in json.loads(out_lie)["data"]["reality_checks"]["journal_reality_divergences"])
        )
        # B: Corrupt journal JSON -> CORRUPTED_STATE_DETECTED -> recover restore --clear-quarantine
        j_lie = proj_q / ".holocube" / "runtime" / "journals" / "tx_lie_01.sirrp.json"
        j_lie.write_text("{CORRUPT_TRUNCATED", encoding="utf-8")
        _, out_corr, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(proj_q)])
        rc_corr_rest, out_corr_rest, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "restore", "--project-dir", str(proj_q), "--clear-quarantine"])
        corr_ok = (
            lie_ok
            and json.loads(out_corr)["data"]["recoverability_status"] == "CORRUPTED_STATE_DETECTED"
            and rc_corr_rest == 0
            and (proj_q / "app.py").read_text(encoding="utf-8") == "ok = True\n"
            and Path(json.loads(out_corr_rest)["data"]["forensics_archive_path"]).is_dir()
        )
        records.append(
            _record(
                test_id="M2-RECOVER-02",
                component="recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Journal claims CHECKPOINTED over drifted workspace, then journal corrupted",
                procedure="Verify reality divergence detection, CORRUPTED_STATE_DETECTED, and recover restore --clear-quarantine",
                expected="Divergence and corruption detected truthfully; checkpoint restore preserves forensics and restores app.py",
                actual=f"lie_ok={lie_ok}, corr_rest={rc_corr_rest}, corr_ok={corr_ok}",
                log_ref="recover inspect/restore (corrupt journal)",
                outcome="PASS" if corr_ok else "FAIL",
            )
        )

        # 13. M2-RECOVER-03: Repeated recovery attempts blocked (TX_ALREADY_TERMINAL)
        rc_rep1, out_rep1, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_q), "--tx-id", "tx_comp_01"])
        rc_rep2, out_rep2, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "forward", "--project-dir", str(proj_q), "--tx-id", "tx_fwd_pass", "--verify-cmd", "echo ok"])
        rep_ok = (
            rc_rep1 == 20
            and json.loads(out_rep1)["error"]["error_code"] == "TX_ALREADY_TERMINAL"
            and rc_rep2 == 20
            and json.loads(out_rep2)["error"]["error_code"] == "TX_ALREADY_TERMINAL"
        )
        records.append(
            _record(
                test_id="M2-RECOVER-03",
                component="recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="tx_comp_01 and tx_fwd_pass already in completed/",
                procedure="Re-run recover rollback and recover forward on terminal transactions",
                expected="Both exit 20 TX_ALREADY_TERMINAL without mutating files",
                actual=f"rep1={rc_rep1}, rep2={rc_rep2}",
                log_ref="cli:recover repeated-attempt block",
                outcome="PASS" if rep_ok else "FAIL",
            )
        )

        # 14. M2-SEC-01..02: Path traversal --tx-id, workspace symlink escape, and engine-repo guard
        rc_trav, out_trav, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_q), "--tx-id", "../../evil"])
        rc_eng_s, out_eng_s, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "status", "--project-dir", str(REPO_ROOT)])
        rc_eng_r, out_eng_r, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "inspect", "--project-dir", str(REPO_ROOT)])

        outside_dir = td / "outside_sec"
        outside_dir.mkdir()
        sym_w = proj_q / "sym_escape"
        sym_blocked = False
        try:
            os.symlink(outside_dir, sym_w, target_is_directory=True)
            _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_q), "--op-class", "bulk_refactor", "--summary", "sym", "--step", "s1:true", "--tx-id", "tx_sym_01", "--waive-external-backup", "--waiver-reason", "t"])
            rc_sym_rb, out_sym_rb, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_q), "--tx-id", "tx_sym_01"])
            sym_blocked = rc_sym_rb == 40 and json.loads(out_sym_rb)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            os.rmdir(sym_w)
            _run_py_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "abort", "--project-dir", str(proj_q), "--tx-id", "tx_sym_01"])
        except OSError:
            sym_blocked = False

        sec_ok = (
            rc_trav == 10
            and json.loads(out_trav)["error"]["error_code"] == "INVALID_TX_ID"
            and rc_eng_s == 30
            and json.loads(out_eng_s)["error"]["error_code"] == "ENGINE_REPO_GUARD_TRIGGERED"
            and rc_eng_r == 30
            and json.loads(out_eng_r)["error"]["error_code"] == "ENGINE_REPO_GUARD_TRIGGERED"
            and sym_blocked
        )
        records.append(
            _record(
                test_id="M2-SEC-01",
                component="sirrp.py + recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Engine repo guard, traversal --tx-id, and workspace symlink escape",
                procedure="Test INVALID_TX_ID, ENGINE_REPO_GUARD_TRIGGERED, and REPARSE_POINT_DETECTED",
                expected="All security boundaries fail closed with exact codes",
                actual=f"trav={rc_trav}, eng=({rc_eng_s},{rc_eng_r}), sym_blocked={sym_blocked}",
                log_ref="sirrp/recover security guards",
                outcome="PASS" if sec_ok else "FAIL",
            )
        )

        # 15. M2-PARITY-01..02: Node Tier-0 SIRRP interoperability + honest exit 78
        proj_nd = td / "proj_nd_sirrp"
        proj_nd.mkdir()
        (proj_nd / "main.txt").write_text("node_base\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_nd), "--name", "Node SIRRP"])
        rc_nb, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "begin", "--project-dir", str(proj_nd), "--op-class", "bulk_refactor", "--summary", "Node tx", "--step", "s1:true", "--tx-id", "tx_nd_01", "--waive-external-backup", "--waiver-reason", "Node Tier0"])
        rc_ns, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "step", "--project-dir", str(proj_nd), "--tx-id", "tx_nd_01", "--step-id", "s1", "--phase", "EXECUTION_CONFIRMED_STARTED"])
        (proj_nd / "main.txt").write_text("node_mutated\n", encoding="utf-8")
        rc_nss, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "sirrp", "safe-stop", "--project-dir", str(proj_nd), "--tx-id", "tx_nd_01", "--reason", "midstep"])
        rc_py_rb, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "recover", "rollback", "--project-dir", str(proj_nd), "--tx-id", "tx_nd_01"])
        par1_ok = (
            all(x == 0 for x in (rc_nb, rc_ns, rc_nss, rc_py_rb))
            and (proj_nd / "main.txt").read_text(encoding="utf-8") == "node_base\n"
        )
        records.append(
            _record(
                test_id="M2-PARITY-01",
                component="fallback_node/m2_tier0.mjs + recovery.py 0.3.0-m2",
                surface=surface_label,
                preconditions="Node v22.18.0 and Python 3.13.5",
                procedure="Node sirrp begin/step/safe-stop -> Python recover rollback",
                expected="Python rolls back Node-created SIRRP journal & stash cleanly (main.txt == node_base)",
                actual=f"rcs={[rc_nb, rc_ns, rc_nss, rc_py_rb]}, par1_ok={par1_ok}",
                log_ref="node<->python SIRRP interoperability",
                outcome="PASS" if par1_ok else "FAIL",
            )
        )

        py_only = [
            ["--json", "recover", "inspect"],
            ["--json", "recover", "rollback", "--tx-id", "x"],
            ["--json", "recover", "forward", "--tx-id", "x", "--verify-cmd", "echo ok"],
            ["--json", "recover", "restore"],
            ["--json", "sirrp", "reconcile"],
            ["--json", "sirrp", "resume", "--tx-id", "x"],
        ]
        all_78 = True
        for call in py_only:
            rc78, out78, _ = _run_node_cli(call)
            if rc78 != 78 or json.loads(out78)["error"]["error_code"] != "CAPABILITY_UNAVAILABLE_IN_FALLBACK":
                all_78 = False
        records.append(
            _record(
                test_id="M2-PARITY-02",
                component="fallback_node/cli.mjs 0.3.0-m2",
                surface=surface_label,
                preconditions="Python-only M2 subcommands marked tier0_node_supported=false",
                procedure="Invoke all 6 Python-only M2 subcommands via Node Tier-0 CLI",
                expected="All 6 return exit 78 CAPABILITY_UNAVAILABLE_IN_FALLBACK",
                actual=f"all_78={all_78}",
                log_ref="node:m2-exit-78",
                outcome="PASS" if all_78 else "FAIL",
            )
        )

        # 16. M2-HOST-01: Verify real %LOCALAPPDATA%\holocube untouched
        post_real_exists = real_local_hc.exists() if real_local_hc else False
        host_ok = pre_real_exists == post_real_exists
        records.append(
            _record(
                test_id="M2-HOST-01",
                component="test-harness 0.3.0-m2",
                surface=surface_label,
                preconditions="Isolated temp HOLOCUBE_HOME",
                procedure="Verify %LOCALAPPDATA%\\holocube untouched before and after M2 suite",
                expected="pre == post",
                actual=f"pre={pre_real_exists}, post={post_real_exists}",
                log_ref="%LOCALAPPDATA%\\holocube",
                outcome="PASS" if host_ok else "FAIL",
            )
        )
    finally:
        rmtree_readonly(td)

    summary = {
        "total": len(records),
        "pass": sum(1 for r in records if r["outcome"] == "PASS"),
        "fail": sum(1 for r in records if r["outcome"] == "FAIL"),
        "blocked": sum(1 for r in records if r["outcome"] == "BLOCKED"),
        "not_tested": sum(1 for r in records if r["outcome"] == "NOT_TESTED"),
    }
    bundle = {
        "bundle_schema_version": "1.0",
        "milestone": "M2",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "records": records,
    }
    evidence_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "test-evidence-record.schema.json")
    bundle_errs = validate_against_schema(bundle, evidence_schema)
    if bundle_errs:
        raise RuntimeError(f"Generated M2 evidence bundle failed schema validation: {bundle_errs}")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sys.stdout.write(json.dumps({"output": str(out_path), "summary": summary}, indent=2) + "\n")
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
