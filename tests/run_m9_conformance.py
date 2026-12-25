"""Holocube M9 Conformance Suite — Deployment, Maintenance, SecOps & M8 Integration.

Uses disposable projects and environments only; NEVER deploys to production.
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


def _rmtree_readonly(path: Path) -> None:
    def _onerr(func: Any, p: str, _exc: Any) -> None:
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except OSError:
            pass

    if path.exists():
        shutil.rmtree(path, onerror=_onerr)


def _run_cli(args: list[str], hc_home: Path) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "holocube_cli", "--holocube-home", str(hc_home), "--json", *args]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "core" / "tools")
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def _init_git_proj(proj: Path, hc_home: Path, name: str) -> tuple[str, str]:
    proj.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=str(proj), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.email", "ceo@holocube.local"], cwd=str(proj), capture_output=True, check=True)
    subprocess.run(["git", "config", "user.name", "CEO"], cwd=str(proj), capture_output=True, check=True)
    (proj / "src").mkdir(exist_ok=True)
    (proj / "src" / "app.py").write_text("print('m9')\n", encoding="utf-8")
    subprocess.run(["git", "add", "src/app.py"], cwd=str(proj), capture_output=True, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(proj), capture_output=True, check=True)
    rc, pay = _run_cli(["project", "init", "--project-dir", str(proj), "--name", name, "--version-label", "1.0"], hc_home)
    assert rc == 0, pay
    return pay["data"]["project_id"], pay["data"]["version_id"]


def run_all() -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def check(tid: str, title: str, fn: Any) -> None:
        try:
            detail = fn()
            results.append({"test_id": tid, "title": title, "status": "PASS", "detail": detail})
        except Exception as exc:
            results.append({"test_id": tid, "title": title, "status": "FAIL", "detail": str(exc)})

    tmp = Path(tempfile.mkdtemp(prefix="hc_m9_conf_"))
    try:
        hc_home = tmp / "hc_home"
        proj = tmp / "proj_m9"
        _pid, v1_id = _init_git_proj(proj, hc_home, "CloudDesk M9")
        rc_bk, pbk = _run_cli(["backup", "create", "--project-dir", str(proj), "--trigger", "pre_release"], hc_home)
        assert rc_bk == 0, pbk
        snap_id = pbk["data"]["snapshot_id"]

        def t_deploy_gates() -> str:
            # Invalid env rejected
            rc_ie, pie = _run_cli(["deploy", "env-register", "--project-dir", str(proj), "--env", "mars", "--target", "local"], hc_home)
            assert rc_ie == 10 and pie["error"]["error_code"] == "INVALID_ENVIRONMENT"
            # Plaintext secret rejected
            rc_ps, pps = _run_cli(["deploy", "env-register", "--project-dir", str(proj), "--env", "staging", "--target", "password=supersecret"], hc_home)
            assert rc_ps == 40 and pps["error"]["error_code"] == "PLAINTEXT_SECRET_FORBIDDEN"
            # Register staging + production cleanly (references only)
            assert _run_cli(["deploy", "env-register", "--project-dir", str(proj), "--env", "staging", "--target", "disposable-staging", "--secret-ref", "ENV:DB_URL"], hc_home)[0] == 0
            assert _run_cli(["deploy", "env-register", "--project-dir", str(proj), "--env", "production", "--target", "prod-descriptor-only", "--secret-ref", "VAULT:PROD_DB"], hc_home)[0] == 0
            # Missing secret ref rejected
            rc_ms, pms = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "staging", "--build-verified", "--backup-snapshot-id", snap_id, "--rollback-plan", "Restore snap"], hc_home)
            assert rc_ms == 30 and pms["error"]["error_code"] == "MISSING_SECRET_REFERENCE"
            # Irreversible migration rejected
            rc_mig, pmig = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "staging", "--build-verified", "--secret-ref", "ENV:DB_URL", "--has-migration", "--backup-snapshot-id", snap_id, "--rollback-plan", "Restore snap"], hc_home)
            assert rc_mig == 10 and pmig["error"]["error_code"] == "MIGRATION_PLAN_INVALID"
            # Missing backup checkpoint rejected
            rc_nb, pnb = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "staging", "--build-verified", "--secret-ref", "ENV:DB_URL", "--rollback-plan", "Restore snap"], hc_home)
            assert rc_nb == 30 and pnb["error"]["error_code"] == "RECOVERY_CHECKPOINT_MISSING"
            return "Invalid env, plaintext secret, missing secret ref, irreversible migration, and missing backup checkpoint all blocked."

        def t_deploy_exec_rollback_and_prod_gate() -> str:
            # Valid staging readiness -> failed deploy simulation -> rollback verified
            rc_r1, pr1 = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "staging", "--build-verified", "--secret-ref", "ENV:DB_URL", "--has-migration", "--migration-reversible", "--backup-snapshot-id", snap_id, "--rollback-plan", "Revert schema and restore snapshot"], hc_home)
            assert rc_r1 == 0, pr1
            rel1 = pr1["data"]["release"]["release_id"]
            rc_sf, psf = _run_cli(["deploy", "execute", "--project-dir", str(proj), "--release-id", rel1, "--simulate-fail"], hc_home)
            assert rc_sf == 20 and "rollback_verified=True" in psf["error"]["message"], psf

            # Valid staging execution + handover to Maintenance (keeping Maintenance DORMANT!)
            rc_r2, pr2 = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "staging", "--build-verified", "--secret-ref", "ENV:DB_URL", "--backup-snapshot-id", snap_id, "--rollback-plan", "Restore snapshot"], hc_home)
            rel2 = pr2["data"]["release"]["release_id"]
            rc_ok, pok = _run_cli(["deploy", "execute", "--project-dir", str(proj), "--release-id", rel2], hc_home)
            assert rc_ok == 0 and pok["data"]["release"]["status"] == "EXECUTED_VERIFIED"
            rc_ho, pho = _run_cli(["deploy", "handover-maintenance", "--project-dir", str(proj), "--release-id", rel2], hc_home)
            assert rc_ho == 0 and pho["data"]["maintenance_auto_activated"] is False

            # Production readiness allowed, but production execution denied without auth AND denied with simulated approval!
            rc_pr, ppr = _run_cli(["deploy", "readiness", "--project-dir", str(proj), "--env", "production", "--build-verified", "--secret-ref", "VAULT:PROD_DB", "--backup-snapshot-id", snap_id, "--rollback-plan", "Restore prod snapshot"], hc_home)
            assert rc_pr == 0
            rel_prod = ppr["data"]["release"]["release_id"]
            rc_pno, ppno = _run_cli(["deploy", "execute", "--project-dir", str(proj), "--release-id", rel_prod], hc_home)
            assert rc_pno == 30 and ppno["error"]["error_code"] == "CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED"
            rc_psim, ppsim = _run_cli(["deploy", "execute", "--project-dir", str(proj), "--release-id", rel_prod, "--fixture-simulated-approval"], hc_home)
            assert rc_psim == 40 and ppsim["error"]["error_code"] == "SIMULATED_APPROVAL_FORBIDDEN_FOR_PROD"
            return "Staging failure rollback verified, staging execute+handover passed, production blocked without auth and with simulated approval."

        def t_maint_dormancy_and_lifecycle() -> str:
            # Default dormancy preserved after init, project status, deploy handover, and version branch creation!
            assert _run_cli(["maint", "status", "--project-dir", str(proj)], hc_home)[1]["data"]["state"] == "DORMANT"
            assert _run_cli(["version-branch", "create", "--project-dir", str(proj), "--version-label", "2.0"], hc_home)[0] == 0
            assert _run_cli(["maint", "status", "--project-dir", str(proj)], hc_home)[1]["data"]["state"] == "DORMANT"
            # Opening without CEO flag blocked
            rc_no, pno = _run_cli(["maint", "open", "--project-dir", str(proj), "--reason", "auto"], hc_home)
            assert rc_no == 30 and pno["error"]["error_code"] == "MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN"
            # Explicit CEO reopen succeeds
            assert _run_cli(["maint", "open", "--project-dir", str(proj), "--ceo-reopen-maintenance", "--reason", "Review v1 feedback"], hc_home)[0] == 0
            # Log evidence + duplicate rejection + cross-version + security ref
            rc_l1, pl1 = _run_cli(["maint", "log", "--project-dir", str(proj), "--event-id", "ev_m1", "--source", "secops", "--summary", "Shared auth bug", "--affected-version", "hc_ver_2_0_ref", "--security-ref", "hc_inc_ref01"], hc_home)
            assert rc_l1 == 0 and pl1["data"]["cross_version"] is True
            rc_dup, pdup = _run_cli(["maint", "log", "--project-dir", str(proj), "--event-id", "ev_m1", "--source", "qa", "--summary", "Dup"], hc_home)
            assert rc_dup == 20 and pdup["error"]["error_code"] == "DUPLICATE_MAINTENANCE_EVENT"
            # Cannot prioritize features or authorize implementation
            rc_ex, pex = _run_cli(["maint", "handover-planning", "--project-dir", str(proj), "--summary", "Build now", "--authorizes-implementation"], hc_home)
            assert rc_ex == 40 and pex["error"]["error_code"] == "MAINTENANCE_AUTHORITY_EXCEEDED"
            # Valid Planning handover + close returns to DORMANT!
            assert _run_cli(["maint", "handover-planning", "--project-dir", str(proj), "--summary", "Forward consolidated evidence to Planning"], hc_home)[0] == 0
            rc_cl, pcl = _run_cli(["maint", "close", "--project-dir", str(proj), "--reason", "Triage complete"], hc_home)
            assert rc_cl == 0 and pcl["data"]["state"] == "DORMANT"
            assert _run_cli(["maint", "status", "--project-dir", str(proj)], hc_home)[1]["data"]["state"] == "DORMANT"
            return "Dormancy preserved across init/deploy/version-switch, explicit CEO reopen, dedup, cross-version/secops links, Planning handover, and return to DORMANT verified."

        def t_secops_10_state_lifecycle() -> str:
            # Committee modification rejected
            rc_cm, pcm = _run_cli(["secops", "create", "--project-dir", str(proj), "--severity", "high", "--summary", "Auth bypass", "--committee-member", "Design-Head"], hc_home)
            assert rc_cm == 40 and pcm["error"]["error_code"] == "SECOPS_COMMITTEE_COMPOSITION_INVALID"
            # Telemetry monitoring without telemetry rejected
            rc_tm, ptm = _run_cli(["secops", "create", "--project-dir", str(proj), "--severity", "high", "--summary", "Auth bypass", "--monitoring-mode", "telemetry_backed"], hc_home)
            assert rc_tm == 30 and ptm["error"]["error_code"] == "SECOPS_MONITORING_NO_TELEMETRY"
            # Valid incident creation
            rc_cr, pcr = _run_cli(["secops", "create", "--project-dir", str(proj), "--severity", "critical", "--summary", "Token replay flaw", "--evidence-ref", ".holocube/security/ev1.log"], hc_home)
            assert rc_cr == 0 and pcr["data"]["state"] == "DETECTED"
            inc_id = pcr["data"]["incident_id"]
            # Illegal skip transition rejected
            rc_sk, psk = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "CLOSED", "--actor", "SecOps-Head", "--reason", "skip"], hc_home)
            assert rc_sk == 20 and psk["error"]["error_code"] == "INVALID_INCIDENT_TRANSITION"
            # Advance to CONTAINMENT_REQUIRED
            for st in ("TRIAGED", "INVESTIGATING", "CONTAINMENT_REQUIRED"):
                assert _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", st, "--actor", "SecOps-Head", "--reason", f"Step {st}"], hc_home)[0] == 0
            # Unauthorized Todd containment blocked
            rc_tu, ptu = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "CONTAINED", "--actor", "Todd", "--reason", "Hotfix"], hc_home)
            assert rc_tu == 30 and ptu["error"]["error_code"] == "TODD_EXPLICIT_CEO_INVOCATION_REQUIRED"
            # Authorized Todd containment -> DEFCON1
            rc_tok, ptok = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "CONTAINED", "--actor", "Todd", "--reason", "CEO-authorized temporary containment", "--ceo-explicit-invoke-todd"], hc_home)
            assert rc_tok == 0 and ptok["data"]["defcon_level"] == "DEFCON1"
            assert _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "RECOVERY_REQUIRED", "--actor", "SecOps-Head", "--reason", "Permanent fix required"], hc_home)[0] == 0
            # Permanent remediation MUST be Development (not Todd/SecOps!)
            rc_np, pnp = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "RECOVERED", "--actor", "SecOps", "--reason", "SecOps patched"], hc_home)
            assert rc_np == 40 and pnp["error"]["error_code"] == "PERMANENT_REMEDIATION_MUST_BE_DEVELOPMENT"
            assert _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "RECOVERED", "--actor", "Development", "--reason", "Permanent fix implemented"], hc_home)[0] == 0
            assert _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "VERIFICATION_REQUIRED", "--actor", "Development", "--reason", "Ready for QA+SecOps"], hc_home)[0] == 0
            # Independent verification requires BOTH QA and SecOps
            rc_iv, piv = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "VERIFIED", "--actor", "SecOps-Head", "--reason", "Only SecOps", "--verified-by-secops"], hc_home)
            assert rc_iv == 30 and piv["error"]["error_code"] == "INDEPENDENT_VERIFICATION_REQUIRED"
            assert _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "VERIFIED", "--actor", "QA-Head", "--reason", "Independent QA + SecOps verified", "--verified-by-qa", "--verified-by-secops"], hc_home)[0] == 0
            # Close -> DEFCON3, Maintenance stays DORMANT!
            rc_cl, pcl = _run_cli(["secops", "transition", "--project-dir", str(proj), "--incident-id", inc_id, "--to-state", "CLOSED", "--actor", "SecOps-Head", "--reason", "Incident formally closed"], hc_home)
            assert rc_cl == 0 and pcl["data"]["defcon_level"] == "DEFCON3"
            assert _run_cli(["maint", "status", "--project-dir", str(proj)], hc_home)[1]["data"]["state"] == "DORMANT"
            return "Full 10-state SecOps lifecycle, DEFCON1->DEFCON3, committee/telemetry/Todd/Development/QA+SecOps gates, and Maintenance dormancy verified."

        def t_m8_integration() -> str:
            rc_c, pc = _run_cli(["workflow", "create", "--project-dir", str(proj), "--idea", "M9 Integrated Flow", "--methodology", "Iterative"], hc_home)
            assert rc_c == 0
            wf_id = pc["data"]["workflow"]["workflow_id"]
            # Maintenance remains blocked in M8 workflow without explicit CEO reopen
            rc_mb, pmb = _run_cli(["workflow", "route", "--project-dir", str(proj), "--workflow-id", wf_id, "--dept", "Maintenance"], hc_home)
            assert rc_mb == 30 and pmb["error"]["error_code"] == "MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN"
            # Pause & resume preserves dormancy
            assert _run_cli(["workflow", "pause", "--project-dir", str(proj), "--workflow-id", wf_id, "--reason", "Pause check"], hc_home)[0] == 0
            assert _run_cli(["workflow", "resume", "--project-dir", str(proj), "--workflow-id", wf_id, "--reason", "Resume check"], hc_home)[0] == 0
            assert _run_cli(["maint", "status", "--project-dir", str(proj)], hc_home)[1]["data"]["state"] == "DORMANT"
            # SecOps routing in M8 works cleanly
            assert _run_cli(["workflow", "route", "--project-dir", str(proj), "--workflow-id", wf_id, "--dept", "SecOps", "--defcon-level", "DEFCON1"], hc_home)[0] == 0
            return "M8 orchestration integration with Deployment, Maintenance dormancy, and SecOps verified."

        check("M9-DEPLOY-01", "Deployment env/secret/migration/backup readiness gates", t_deploy_gates)
        check("M9-DEPLOY-02", "Deployment non-prod rollback, execution, handover & production CEO gate", t_deploy_exec_rollback_and_prod_gate)
        check("M9-MAINT-01", "Maintenance dormancy, explicit CEO reopen, dedup, cross-version & Planning handover", t_maint_dormancy_and_lifecycle)
        check("M9-SECOPS-01", "SecOps 10-state lifecycle, DEFCON1->DEFCON3, committee, Todd & QA+SecOps verification", t_secops_10_state_lifecycle)
        check("M9-INTEG-01", "M8 orchestration integration preserving dormancy & SecOps routing", t_m8_integration)
    finally:
        _rmtree_readonly(tmp)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {
        "suite": "M9-CONFORMANCE",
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
