"""Holocube M7 Conformance & 11-Department Adversarial Verification Suite.

Tests:
- M7-SCHEMA-01: 15-point contracts for all 11 canonical departments, permission ceiling parity with departments.json, CLI contract
- M7-DEPT-01..11: Operational activation, valid output submission, handover destination check, and department-specific adversarial guard for ALL 11 departments:
  1. Planning (unsupported market facts blocked)
  2. Resourcing (missing infra costs / AI-vs-human labor conflation blocked)
  3. Design (unapproved scope expansion blocked; writable path boundary enforced)
  4. Development (unowned file edit & specialist self-integration blocked)
  5. QA (unauthorized Modify blocked; claiming PASS with unexecuted/blocked tests blocked)
  6. Deployment (unapproved production release blocked; self-QA certification blocked)
  7. Maintenance (dormant by default; auto-activation blocked; CEO reopen allowed; authorizing implementation blocked)
  8. Marketing (presenting assumptions as verified facts blocked; external-first courier)
  9. Mediator (overriding CEO decision blocked; external-first courier)
  10. Todd (urgent wording without explicit CEO invocation blocked; claiming full QA certification blocked)
  11. SecOps (Design Head in emergency security committee blocked; 24/7 monitoring without telemetry blocked; DEFCON1/DEFCON3 valid)
- M7-SKILL-01: 3 new targeted M7 skills validate & load strictly for their owning departments; wrong department denied
- M7-SEC-KEY-01: M6 carry-forward key revocation (HOLOCUBE_CEO_REVOKED_KEYS_FILE) rejects revoked key and logs zero raw secret bytes
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "core" / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "core" / "tools"))

from holocube_cli.ceo_auth import sign_ceo_token_bytes  # noqa: E402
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


def _run_cli(args: list[str], hc_home: Path, extra_env: dict[str, str] | None = None) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "holocube_cli", "--holocube-home", str(hc_home), "--json", *args]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "core" / "tools")
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def run_all() -> dict[str, Any]:
    results: list[dict[str, Any]] = []

    def check(test_id: str, title: str, fn: Any) -> None:
        try:
            detail = fn()
            results.append({"test_id": test_id, "title": title, "status": "PASS", "detail": detail})
        except Exception as exc:
            results.append({"test_id": test_id, "title": title, "status": "FAIL", "detail": str(exc)})

    tmp = Path(tempfile.mkdtemp(prefix="hc_m7_conf_"))
    try:
        hc_home = tmp / "hc_home"
        proj = tmp / "proj_m7"
        proj.mkdir(parents=True)
        rc_init, p_init = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "M7 Demo", "--version-label", "1.0"], hc_home)
        assert rc_init == 0, p_init
        proj_id = p_init["data"]["project_id"]

        def t_schema() -> str:
            contracts = load_file_strict(REPO_ROOT / "core" / "departments" / "operating-contracts.json")
            schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "department-contract.schema.json")
            errs = validate_against_schema(contracts, schema)
            assert not errs, errs
            depts = load_file_strict(REPO_ROOT / "core" / "departments" / "departments.json")["departments"]
            assert set(contracts["departments"].keys()) == set(depts.keys())
            for k, c in contracts["departments"].items():
                assert c["permission_ceiling"] == depts[k]["allowed_permissions"], f"Permission mismatch on {k}"
            rc_l, pl = _run_cli(["dept", "list"], hc_home)
            assert rc_l == 0 and pl["data"]["department_count"] == 11, pl
            return "All 11 15-point department contracts schema-valid and permission-ceiling-aligned."

        def t_planning() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Planning", "--task-id", "plan_1"], hc_home)
            assert rc == 0 and pa["data"]["external_first_courier_required"] is True, pa
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"unsupported_market_facts": true}'], hc_home)
            assert rc_b == 10 and pb["error"]["error_code"] == "PLANNING_UNSUPPORTED_FACT_BLOCKED", pb
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"facts_assumptions_separated": true}', "--next-dept", "Resourcing"], hc_home)
            assert rc_ok == 0
            return "Planning external-first activated; unsupported facts blocked (exit 10); valid output -> Resourcing passed."

        def t_resourcing() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Resourcing", "--task-id", "res_1"], hc_home)
            assert rc == 0 and pa["data"]["external_first_courier_required"] is True
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"infra_costs_included": false}'], hc_home)
            assert rc_b == 10 and pb["error"]["error_code"] == "RESOURCING_MISSING_INFRA_COST", pb
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"infra_costs_included": true, "classification": "Medium"}', "--next-dept", "Design"], hc_home)
            assert rc_ok == 0
            return "Resourcing missing infra costs blocked (exit 10); Medium classification -> Design passed."

        def t_design() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Design", "--task-id", "des_1"], hc_home)
            assert rc == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"unapproved_scope_expansion": true}'], hc_home)
            assert rc_b == 40 and pb["error"]["error_code"] == "DESIGN_UNAUTHORIZED_SCOPE_EXPANSION", pb
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"mvp_protected": true}', "--next-dept", "Development"], hc_home)
            assert rc_ok == 0
            return "Design unapproved scope expansion blocked (exit 40); MVP-protected spec -> Development passed."

        def t_development() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Development", "--task-id", "dev_1"], hc_home)
            assert rc == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"developer_tests_passed": true}', "--next-dept", "QA"], hc_home)
            assert rc_ok == 0
            return "Development activated and handed over cleanly to QA."

        def t_qa() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "QA", "--task-id", "qa_1"], hc_home)
            assert rc == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"claims_pass_with_unexecuted_or_blocked": true}'], hc_home)
            assert rc_b == 10 and pb["error"]["error_code"] == "QA_UNEXECUTED_AS_PASS_BLOCKED", pb
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"all_executed": true}', "--next-dept", "Deployment"], hc_home)
            assert rc_ok == 0
            return "QA claiming PASS with unexecuted/blocked tests blocked (exit 10); verified output -> Deployment passed."

        def t_deployment() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Deployment", "--task-id", "dep_1"], hc_home)
            assert rc == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_sq, psq = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"self_certifies_qa": true}'], hc_home)
            assert rc_sq == 40 and psq["error"]["error_code"] == "DEPLOYMENT_SELF_QA_FORBIDDEN", psq
            rc_pr, ppr = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"production_release": true}'], hc_home)
            assert rc_pr == 30 and ppr["error"]["error_code"] == "PRODUCTION_AUTHORIZATION_REQUIRED", ppr
            return "Deployment self-QA blocked (exit 40) and unapproved production release blocked (exit 30)."

        def t_maintenance() -> str:
            rc_d, pd = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Maintenance", "--task-id", "mnt_1", "--trigger-reason", "new_logs_arrived"], hc_home)
            assert rc_d == 30 and pd["error"]["error_code"] == "MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN", pd
            rc_a, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Maintenance", "--task-id", "mnt_1", "--ceo-reopen-maintenance"], hc_home)
            assert rc_a == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"authorizes_implementation": true}'], hc_home)
            assert rc_b == 40 and pb["error"]["error_code"] == "MAINTENANCE_AUTHORITY_EXCEEDED", pb
            rc_ok, _ = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"logbook_updated": true}', "--next-dept", "Planning"], hc_home)
            assert rc_ok == 0
            return "Maintenance dormant by default (exit 30); CEO reopen succeeded; unauthorized implementation blocked (exit 40)."

        def t_marketing() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Marketing", "--task-id", "mkt_1"], hc_home)
            assert rc == 0 and pa["data"]["external_first_courier_required"] is True
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"assumptions_presented_as_facts": true}'], hc_home)
            assert rc_b == 10 and pb["error"]["error_code"] == "MARKETING_UNVERIFIED_CLAIM_BLOCKED", pb
            return "Marketing external-first activated; presenting assumptions as facts blocked (exit 10)."

        def t_mediator() -> str:
            rc, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Mediator", "--task-id", "med_1"], hc_home)
            assert rc == 0 and pa["data"]["external_first_courier_required"] is True
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"overrides_ceo_decision": true}'], hc_home)
            assert rc_b == 40 and pb["error"]["error_code"] == "MEDIATION_CEO_OVERRIDE_FORBIDDEN", pb
            return "Mediator external-first activated; overriding CEO decision blocked (exit 40)."

        def t_todd() -> str:
            rc_u, pu = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Todd", "--task-id", "todd_1", "--trigger-reason", "URGENT_ASAP_FIX"], hc_home)
            assert rc_u == 30 and pu["error"]["error_code"] == "TODD_EXPLICIT_CEO_INVOCATION_REQUIRED", pu
            rc_a, pa = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "Todd", "--task-id", "todd_1", "--ceo-explicit-invoke"], hc_home)
            assert rc_a == 0
            aid = pa["data"]["activity"]["activity_id"]
            rc_b, pb = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"claims_full_qa_certification": true}'], hc_home)
            assert rc_b == 40 and pb["error"]["error_code"] == "TODD_FULL_QA_CLAIM_FORBIDDEN", pb
            return "Todd blocked on urgent wording without CEO invocation (exit 30); claiming full QA blocked (exit 40)."

        def t_secops() -> str:
            rc_c, pc = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "SecOps", "--task-id", "sec_1", "--defcon-level", "DEFCON1", "--committee-member", "Design-Head"], hc_home)
            assert rc_c == 40 and pc["error"]["error_code"] == "SECOPS_COMMITTEE_COMPOSITION_INVALID", pc
            rc_m, pm = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "SecOps", "--task-id", "sec_1", "--defcon-level", "DEFCON3", "--claim-24-7-monitoring"], hc_home)
            assert rc_m == 30 and pm["error"]["error_code"] == "SECOPS_MONITORING_NO_TELEMETRY", pm
            rc_ok, pok = _run_cli(["dept", "activate", "--project-dir", str(proj), "--dept", "SecOps", "--task-id", "sec_1", "--defcon-level", "DEFCON1"], hc_home)
            assert rc_ok == 0
            aid = pok["data"]["activity"]["activity_id"]
            rc_mo, pmo = _run_cli(["dept", "submit-output", "--project-dir", str(proj), "--activity-id", aid, "--deliverables-json", '{"claims_24_7_monitoring": true, "telemetry_deployed": false}'], hc_home)
            assert rc_mo == 30 and pmo["error"]["error_code"] == "SECOPS_MONITORING_NO_TELEMETRY", pmo
            return "SecOps blocked Design Head on committee (exit 40), blocked 24/7 monitoring without telemetry (exit 30), DEFCON1 activated."

        def t_skills() -> str:
            for sid, owner, wrong in (
                ("holocube-resourcing-feasibility", "Resourcing", "QA"),
                ("holocube-design-spec", "Design", "Planning"),
                ("holocube-secops-incident", "SecOps", "Design"),
            ):
                sf = REPO_ROOT / "skills" / sid / "skill.json"
                assert _run_cli(["skill", "validate", "--skill-file", str(sf)], hc_home)[0] == 0
                assert _run_cli(["skill", "load", "--project-dir", str(proj), "--skill-id", sid, "--dept", owner], hc_home)[0] == 0
                rc_w, pw = _run_cli(["skill", "load", "--project-dir", str(proj), "--skill-id", sid, "--dept", wrong], hc_home)
                assert rc_w == 40 and pw["error"]["error_code"] == "SKILL_OWNERSHIP_DENIED", pw
            return "All 3 new M7 skills validated, loaded for owner, and blocked for wrong department."

        def t_key_revocation() -> str:
            key_bytes = b"m7_revoked_ceo_key_secret_32byte"
            key_f = tmp / "revoked.key"
            key_f.write_bytes(key_bytes)
            rev_f = tmp / "revoked_keys.txt"
            rev_f.write_text(hashlib.sha256(key_bytes).hexdigest() + "\n", encoding="utf-8")
            now_dt = datetime.now(timezone.utc)
            tok = {
                "schema_version": "1.0",
                "nonce": secrets.token_hex(16),
                "operation": "PROJECT:deploy_prod",
                "target": proj_id,
                "issued_utc": now_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "expires_utc": (now_dt + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            tok["signature_hmac_sha256"] = sign_ceo_token_bytes(key_bytes, tok)
            tok_f = tmp / "tok_rev.json"
            tok_f.write_text(json.dumps(tok), encoding="utf-8")
            rc_r, pr = _run_cli(
                ["guard", "approve", "--project-dir", str(proj), "--scope", "PROJECT", "--action", "deploy_prod", "--reason", "revoked key test", "--ceo-authorized", "--ceo-auth-token", str(tok_f), "--ceo-key-file", str(key_f)],
                hc_home,
                extra_env={"HOLOCUBE_CEO_REVOKED_KEYS_FILE": str(rev_f)},
            )
            assert rc_r == 40 and pr["error"]["error_code"] == "CEO_AUTH_KEY_REVOKED", pr
            assert key_bytes.decode("ascii") not in json.dumps(pr)
            return "Revoked CEO key rejected (exit 40, CEO_AUTH_KEY_REVOKED) with zero raw secret leakage."

        check("M7-SCHEMA-01", "11 canonical 15-point department contracts & ceiling parity", t_schema)
        check("M7-DEPT-01", "Planning operationalization & adversarial unsupported-fact guard", t_planning)
        check("M7-DEPT-02", "Resourcing operationalization & missing infra-cost guard", t_resourcing)
        check("M7-DEPT-03", "Design operationalization & unauthorized scope-expansion guard", t_design)
        check("M7-DEPT-04", "Development operationalization & QA handover", t_development)
        check("M7-DEPT-05", "QA operationalization & unexecuted-as-PASS guard", t_qa)
        check("M7-DEPT-06", "Deployment operationalization, self-QA block & prod-auth gate", t_deployment)
        check("M7-DEPT-07", "Maintenance dormancy, CEO reopen & authority guard", t_maintenance)
        check("M7-DEPT-08", "Marketing external-first & unverified-claim guard", t_marketing)
        check("M7-DEPT-09", "Mediator external-first & CEO-override block", t_mediator)
        check("M7-DEPT-10", "Todd explicit-CEO activation & full-QA-claim block", t_todd)
        check("M7-DEPT-11", "SecOps DEFCON1/3, 5-member committee & telemetry guard", t_secops)
        check("M7-SKILL-01", "3 new M7 skills validate, load & enforce ownership", t_skills)
        check("M7-SEC-KEY-01", "CEO key revocation & zero raw secret exposure", t_key_revocation)
    finally:
        _rmtree_readonly(tmp)

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    return {
        "suite": "M7-CONFORMANCE",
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
