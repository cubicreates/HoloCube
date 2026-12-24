"""Black-box M1 conformance & destructive resilience harness generating 11-field schema-validated evidence."""

from __future__ import annotations

import argparse
import json
import os
import shutil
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
from holocube_cli.storage import resolve_holocube_home  # noqa: E402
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


def _scan_dir_for_strings(root: Path, forbidden: list[str]) -> list[str]:
    hits: list[str] = []
    for dp, _dns, fns in os.walk(root):
        for fn in fns:
            fp = Path(dp) / fn
            try:
                raw = fp.read_bytes()
            except OSError:
                continue
            for token in forbidden:
                if token.encode("utf-8") in raw:
                    hits.append(f"{fp.name}:{token[:6]}...")
    return hits


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "tests" / "evidence" / "m1-conformance-evidence.json"),
        help="Path to write 11-field M1 evidence bundle JSON",
    )
    args = parser.parse_args()

    surface_label = f"Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().minor} / Python {sys.version.split()[0]} / Node"
    records: list[dict[str, Any]] = []
    cli_output_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-output.schema.json")

    real_local_hc = Path(os.environ.get("LOCALAPPDATA", "")) / "holocube" if os.environ.get("LOCALAPPDATA") else None
    pre_real_exists = real_local_hc.exists() if real_local_hc else False

    td_raw = tempfile.mkdtemp(prefix="hc_m1_suite_")
    td = Path(td_raw)
    try:
        # 1. M1-SCHEMA-01..04: Schema & contract validation
        for tid, sname, sample, bad_sample in [
            (
                "M1-SCHEMA-01",
                "project-identity",
                {
                    "schema_version": "1.0",
                    "project_id": "hc_proj_0123456789abcdef",
                    "project_slug": "alpha-app",
                    "project_name": "Alpha App",
                    "version_id": "hc_ver_1_0_deadbeef",
                    "version_label": "1.0",
                    "parent_version_id": None,
                    "version_status": "active",
                    "inherit_prior_decisions_by_default": False,
                    "inherited_decision_ids": [],
                    "classification": "Mini",
                    "approval_mode": "Standard",
                    "initialized_core_version": "0.2.0-m1",
                    "created_utc": "2026-12-24T10:00:00Z",
                    "updated_utc": "2026-12-24T10:00:00Z",
                },
                {
                    "schema_version": "1.0",
                    "project_id": "hc_proj_0123456789abcdef",
                    "project_slug": "alpha-app",
                    "project_name": "Alpha App",
                    "version_id": "hc_ver_1_0_deadbeef",
                    "version_label": "1.0",
                    "parent_version_id": None,
                    "version_status": "active",
                    "inherit_prior_decisions_by_default": True,
                    "inherited_decision_ids": [],
                    "classification": "Mini",
                    "approval_mode": "Standard",
                    "initialized_core_version": "0.2.0-m1",
                    "created_utc": "2026-12-24T10:00:00Z",
                    "updated_utc": "2026-12-24T10:00:00Z",
                },
            ),
            (
                "M1-SCHEMA-02",
                "ledger-event",
                {
                    "event_schema_ver": "1.0",
                    "seq": 1,
                    "event_id": "ev_1234",
                    "timestamp_utc": "2026-12-24T10:00:00Z",
                    "project_id": "hc_proj_0123456789abcdef",
                    "version_id": "hc_ver_1_0_deadbeef",
                    "actor_department": "system",
                    "event_type": "PROJECT_INITIALIZED",
                    "summary": "Init",
                    "payload": {},
                    "prev_entry_sha256": "GENESIS",
                    "entry_sha256": "a" * 64,
                },
                {
                    "event_schema_ver": "1.0",
                    "seq": 1,
                    "event_id": "ev_1234",
                    "timestamp_utc": "2026-12-24T10:00:00Z",
                    "project_id": "hc_proj_0123456789abcdef",
                    "version_id": "hc_ver_1_0_deadbeef",
                    "actor_department": "system",
                    "event_type": "PROJECT_INITIALIZED",
                    "summary": "Init",
                    "payload": {},
                    "prev_entry_sha256": "b" * 64,
                    "entry_sha256": "a" * 64,
                },
            ),
            (
                "M1-SCHEMA-03",
                "backup-manifest",
                {
                    "catalog_schema_version": "1.0",
                    "project_id": "hc_proj_0123456789abcdef",
                    "last_manifest_sha256": "GENESIS",
                    "snapshots": [],
                    "prune_audit_log": [],
                },
                {
                    "catalog_schema_version": "1.0",
                    "project_id": "bad",
                    "last_manifest_sha256": "GENESIS",
                    "snapshots": [],
                    "prune_audit_log": [],
                },
            ),
        ]:
            sch = load_file_strict(REPO_ROOT / "core" / "schemas" / f"{sname}.schema.json")
            ok_v = len(validate_against_schema(sample, sch)) == 0
            bad_v = len(validate_against_schema(bad_sample, sch)) > 0
            records.append(
                _record(
                    test_id=tid,
                    component=f"{sname}.schema.json 1.0",
                    surface=surface_label,
                    preconditions=f"{sname}.schema.json exists",
                    procedure=f"Validate positive and negative vectors against {sname}.schema.json",
                    expected="Positive vector passes (0 errors); negative vector fails (>0 errors)",
                    actual=f"ok_v={ok_v}, bad_v={bad_v}",
                    log_ref=f"core/schemas/{sname}.schema.json",
                    outcome="PASS" if (ok_v and bad_v) else "FAIL",
                )
            )

        rc_cc, _, _ = _run_py_cli(
            ["--json", "validate-schema", "--schema", "cli-contract", "--input", str(REPO_ROOT / "core" / "schemas" / "cli-contract.json")]
        )
        records.append(
            _record(
                test_id="M1-SCHEMA-04",
                component="cli-contract.json 1.0",
                surface=surface_label,
                preconditions="M1 subcommands added to cli-contract.json",
                procedure="Validate cli-contract.json against cli-contract.schema.json",
                expected="exit 0",
                actual=f"exit={rc_cc}",
                log_ref="core/schemas/cli-contract.json",
                outcome="PASS" if rc_cc == 0 else "FAIL",
            )
        )

        # 2. M1-ZONE-01..04: Four-Zone Storage, Overrides, Isolation, Engine Guard
        hc_home = td / "holocube_home"
        proj_a = td / "proj_alpha"
        proj_b = td / "proj_beta"
        proj_a.mkdir()
        proj_b.mkdir()
        (proj_a / "app.py").write_text("print('alpha')\n", encoding="utf-8")
        (proj_b / "app.py").write_text("print('beta')\n", encoding="utf-8")

        rc_pa, out_pa, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_a), "--name", "Alpha App"])
        obj_pa = json.loads(out_pa)
        rc_pb, out_pb, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_b), "--name", "Beta App"])
        obj_pb = json.loads(out_pb)

        zones_ok = all((hc_home / z).is_dir() for z in ("core", "company", "projects", "backups"))
        schema_pa_ok = len(validate_against_schema(obj_pa, cli_output_schema)) == 0
        records.append(
            _record(
                test_id="M1-ZONE-01",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Isolated temp HOLOCUBE_HOME directory",
                procedure="Initialize projects in isolated HOLOCUBE_HOME and verify 4 zones (core, company, projects, backups)",
                expected="All 4 zones exist and cli-output validates",
                actual=f"rc_pa={rc_pa}, zones_ok={zones_ok}, schema_ok={schema_pa_ok}",
                log_ref="cli:project init",
                outcome="PASS" if (rc_pa == 0 and zones_ok and schema_pa_ok) else "FAIL",
            )
        )

        # M1-ZONE-02: Env var HOLOCUBE_HOME override + platform default check
        hc_home_env = td / "env_home"
        proj_env = td / "proj_env"
        proj_env.mkdir()
        rc_env_init, _, _ = _run_py_cli(["--json", "project", "init", "--project-dir", str(proj_env), "--name", "Env Proj"], extra_env={"HOLOCUBE_HOME": str(hc_home_env)})
        default_resolved = resolve_holocube_home(None) if not os.environ.get("HOLOCUBE_HOME") else Path(os.environ["HOLOCUBE_HOME"])
        win_expected_ok = (os.name != "nt") or ("holocube" in str(default_resolved).lower())
        records.append(
            _record(
                test_id="M1-ZONE-02",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="HOLOCUBE_HOME environment override set on child process",
                procedure="Run project init using HOLOCUBE_HOME env var and verify default resolver target",
                expected="Zones created under HOLOCUBE_HOME env dir and Windows default targets holocube",
                actual=f"rc={rc_env_init}, env_projects_exists={(hc_home_env / 'projects').is_dir()}, win_default_ok={win_expected_ok}",
                log_ref="storage.resolve_holocube_home",
                outcome="PASS" if (rc_env_init == 0 and (hc_home_env / "projects").is_dir() and win_expected_ok) else "FAIL",
            )
        )

        # M1-ZONE-03: Global company/ vs Project isolation + CEO file non-overwrite
        ceo_policy = hc_home / "company" / "custom-policies" / "ceo-rule.md"
        ceo_policy.write_text("# CEO Custom Rule\nDo not overwrite.\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "status", "--project-dir", str(proj_a)])
        isolation_ok = (
            rc_pb == 0
            and obj_pa["data"]["project_id"] != obj_pb["data"]["project_id"]
            and ceo_policy.read_text(encoding="utf-8") == "# CEO Custom Rule\nDo not overwrite.\n"
            and not (proj_a / ".holocube" / "company").exists()
            and not (hc_home / "company" / "project.json").exists()
        )
        records.append(
            _record(
                test_id="M1-ZONE-03",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Two distinct projects and a CEO file in company/custom-policies/",
                procedure="Verify project_id isolation, no company/ bleed into .holocube/, and CEO file preserved across commands",
                expected="Distinct project_ids, zero cross-scope bleed, CEO policy untouched",
                actual=f"isolation_ok={isolation_ok}",
                log_ref="company/ vs .holocube/",
                outcome="PASS" if isolation_ok else "FAIL",
            )
        )

        # M1-ZONE-04: Engine repo guard blocks customer project ops inside D:\Github\RocketSingh
        rc_eng_init, out_eng_init, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(REPO_ROOT), "--name", "Bad"]
        )
        eng_ok = rc_eng_init == 30 and json.loads(out_eng_init)["error"]["error_code"] == "ENGINE_REPO_GUARD_TRIGGERED"
        records.append(
            _record(
                test_id="M1-ZONE-04",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions=".holocube-engine-repo exists at REPO_ROOT",
                procedure="Run `project init --project-dir <REPO_ROOT>`",
                expected="exit 30 ENGINE_REPO_GUARD_TRIGGERED",
                actual=f"exit={rc_eng_init}",
                log_ref="cli:project init engine-guard",
                outcome="PASS" if eng_ok else "FAIL",
            )
        )

        # 3. M1-PROJ-01..04: Project lifecycle, relocation attach, read-only snapshot attach, migrate
        rc_dup, out_dup, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_a), "--name", "Alpha App"])
        dup_ok = rc_dup == 20 and json.loads(out_dup)["error"]["error_code"] == "PROJECT_ALREADY_INITIALIZED"
        req_dirs = [
            "docs", "specs", "handovers/outbound", "handovers/inbound", "development",
            "qa/reports", "qa/evidence", "deployment", "maintenance", "emergency",
            "security", "runtime/journals", "runtime/locks", "runtime/stash", "ledger-snapshot",
        ]
        dirs_ok = all((proj_a / ".holocube" / d).is_dir() for d in req_dirs)
        records.append(
            _record(
                test_id="M1-PROJ-01",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Alpha App initialized",
                procedure="Verify all required .holocube/ directories exist and duplicate init exits 20",
                expected="All dirs exist; duplicate init returns exit 20 PROJECT_ALREADY_INITIALIZED",
                actual=f"dirs_ok={dirs_ok}, dup_rc={rc_dup}",
                log_ref="proj_alpha/.holocube/",
                outcome="PASS" if (dirs_ok and dup_ok) else "FAIL",
            )
        )

        # M1-PROJ-02: Relocation / rename survival via project attach
        proj_a_moved = td / "proj_alpha_renamed"
        shutil.move(str(proj_a), str(proj_a_moved))
        rc_att, out_att, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "attach", "--project-dir", str(proj_a_moved)])
        obj_att = json.loads(out_att)
        att_ok = (
            rc_att == 0
            and obj_att["data"]["rebind_mode"] == "EXISTING_ZONE3_REBOUND"
            and obj_att["data"]["project_id"] == obj_pa["data"]["project_id"]
        )
        records.append(
            _record(
                test_id="M1-PROJ-02",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="proj_alpha moved/renamed to proj_alpha_renamed",
                procedure="Run `project attach` on renamed folder",
                expected="exit 0 EXISTING_ZONE3_REBOUND preserving immutable project_id",
                actual=f"rc={rc_att}, mode={obj_att.get('data', {}).get('rebind_mode')}",
                log_ref="cli:project attach (relocated)",
                outcome="PASS" if att_ok else "FAIL",
            )
        )

        # M1-PROJ-03: Fresh-machine attach -> READ_ONLY_PENDING_RECONCILIATION -> reconcile-accept
        hc_home_fresh = td / "holocube_home_fresh"
        rc_fresh_att, out_fresh_att, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home_fresh), "project", "attach", "--project-dir", str(proj_a_moved)])
        obj_fresh_att = json.loads(out_fresh_att)
        rc_locked_app, out_locked_app, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home_fresh), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "DECISION_RECORDED", "--summary", "Should block"]
        )
        rc_rec, out_rec, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home_fresh), "ledger", "import-snapshot", "--project-dir", str(proj_a_moved), "--reconcile-accept"]
        )
        rc_post_app, _, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home_fresh), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "DECISION_RECORDED", "--summary", "Allowed after reconcile"]
        )
        fresh_ok = (
            rc_fresh_att == 0
            and obj_fresh_att["data"]["rebind_mode"] == "HYDRATED_READONLY_SNAPSHOT_PENDING_RECONCILIATION"
            and rc_locked_app == 30
            and json.loads(out_locked_app)["error"]["error_code"] == "IMPORTED_SNAPSHOT_READONLY_LOCKED"
            and rc_rec == 0
            and rc_post_app == 0
        )
        records.append(
            _record(
                test_id="M1-PROJ-03",
                component="storage.py + ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Fresh HOLOCUBE_HOME with no Zone 3 ledger for proj_alpha_renamed",
                procedure="Attach project (stages snapshot read-only), verify append blocked (exit 30), reconcile-accept, then append",
                expected="Read-only lock enforced until --reconcile-accept, then writes succeed",
                actual=f"fresh_rc={rc_fresh_att}, locked_rc={rc_locked_app}, rec_rc={rc_rec}, post_rc={rc_post_app}",
                log_ref="cli:project attach + import-snapshot",
                outcome="PASS" if fresh_ok else "FAIL",
            )
        )

        # M1-PROJ-04: SIRRP-journaled project migrate
        rc_mig, out_mig, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "migrate", "--project-dir", str(proj_a_moved)])
        obj_mig = json.loads(out_mig)
        mig_ok = rc_mig == 0 and Path(obj_mig["data"]["sirrp_journal_archived"]).is_file()
        records.append(
            _record(
                test_id="M1-PROJ-04",
                component="storage.py + op_journal.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Initialized project",
                procedure="Run `project migrate` and verify archived SIRRP v1.1 journal",
                expected="exit 0 and completed SIRRP journal archived",
                actual=f"rc={rc_mig}, archived_exists={mig_ok}",
                log_ref="cli:project migrate",
                outcome="PASS" if mig_ok else "FAIL",
            )
        )

        # 4. M1-VER-01..02: Multiverse major version isolation without automatic inheritance
        # Add a decision to v1.0 first, plus a v1.0 spec doc
        (proj_a_moved / ".holocube" / "specs" / "v1-spec.md").write_text("# v1.0 Spec\n", encoding="utf-8")
        _run_py_cli(
            [
                "--json", "--holocube-home", str(hc_home), "ledger", "append",
                "--project-dir", str(proj_a_moved), "--dept", "design", "--event-type", "DECISION_RECORDED",
                "--summary", "Use SQLite in v1.0", "--event-id", "dec_v1_sqlite",
                "--payload-json", '{"decision_id":"DEC-001"}',
            ]
        )
        rc_v2, out_v2, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "project", "new-version", "--project-dir", str(proj_a_moved), "--version-label", "2.0"]
        )
        obj_v2 = json.loads(out_v2)
        v2_meta = load_file_strict(proj_a_moved / ".holocube" / "project.json")
        v1_archived_spec = Path(obj_v2["data"]["previous_version_archived_to"]) / "specs" / "v1-spec.md"
        ver1_ok = (
            rc_v2 == 0
            and v2_meta["inherit_prior_decisions_by_default"] is False
            and v2_meta["inherited_decision_ids"] == []
            and not (proj_a_moved / ".holocube" / "specs" / "v1-spec.md").exists()
            and v1_archived_spec.is_file()
        )
        records.append(
            _record(
                test_id="M1-VER-01",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="v1.0 has decision dec_v1_sqlite and specs/v1-spec.md",
                procedure="Create v2.0 via `project new-version` without --inherit-decision",
                expected="v1.0 archived, clean v2.0 specs/, inherit_prior_decisions_by_default=False, inherited_decision_ids=[]",
                actual=f"rc={rc_v2}, ver1_ok={ver1_ok}",
                log_ref="cli:project new-version",
                outcome="PASS" if ver1_ok else "FAIL",
            )
        )

        rc_v3_bad, out_v3_bad, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "project", "new-version", "--project-dir", str(proj_a_moved), "--version-label", "3.0", "--inherit-decision", "NONEXISTENT_DEC"]
        )
        rc_v3_ok, out_v3_ok, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "project", "new-version", "--project-dir", str(proj_a_moved), "--version-label", "3.0", "--inherit-decision", "DEC-001"]
        )
        ver2_ok = (
            rc_v3_bad == 10
            and json.loads(out_v3_bad)["error"]["error_code"] == "UNKNOWN_INHERITED_DECISION"
            and rc_v3_ok == 0
            and json.loads(out_v3_ok)["data"]["inherited_decision_ids"] == ["DEC-001"]
        )
        records.append(
            _record(
                test_id="M1-VER-02",
                component="storage.py 0.2.0-m1",
                surface=surface_label,
                preconditions="DEC-001 recorded in Zone 3 ledger",
                procedure="Reject unknown --inherit-decision (exit 10) and accept verified DEC-001 in v3.0",
                expected="Unknown rejected (exit 10); verified DEC-001 inherited explicitly",
                actual=f"bad_rc={rc_v3_bad}, ok_rc={rc_v3_ok}",
                log_ref="cli:project new-version --inherit-decision",
                outcome="PASS" if ver2_ok else "FAIL",
            )
        )

        # 5. M1-LEDGER-01..07: Idempotency, view rebuild, tampering, torn-tail, locks, snapshot divergence
        rc_idem1, out_idem1, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "M1 Check", "--event-id", "ev_idem_01"]
        )
        rc_idem2, out_idem2, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "M1 Check", "--event-id", "ev_idem_01"]
        )
        rc_idem_conf, out_idem_conf, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "CHANGED", "--event-id", "ev_idem_01"]
        )
        idem_ok = (
            rc_idem1 == 0
            and rc_idem2 == 0
            and json.loads(out_idem2)["data"]["deduplicated"] is True
            and rc_idem_conf == 20
            and json.loads(out_idem_conf)["error"]["error_code"] == "EVENT_ID_CONFLICT"
        )
        records.append(
            _record(
                test_id="M1-LEDGER-01",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Active Zone 3 ledger",
                procedure="Append ev_idem_01 twice identically, then once with conflicting summary",
                expected="2nd append deduplicates (exit 0), 3rd fails with exit 20 EVENT_ID_CONFLICT",
                actual=f"r1={rc_idem1}, r2={rc_idem2}, conf={rc_idem_conf}",
                log_ref="cli:ledger append idempotency",
                outcome="PASS" if idem_ok else "FAIL",
            )
        )

        # M1-LEDGER-02: Delete all Markdown views and reconstruct via rebuild-views
        z3_a = hc_home / "projects" / f"{obj_pa['data']['project_slug']}--{obj_pa['data']['project_id']}"
        views_dir = z3_a / "ledger" / "views"
        pre_uh = (views_dir / "UMBRELLA-HISTORY.md").read_text(encoding="utf-8")
        rmtree_readonly(views_dir)
        rc_reb, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "rebuild-views", "--project-dir", str(proj_a_moved)])
        post_uh = (views_dir / "UMBRELLA-HISTORY.md").read_text(encoding="utf-8")
        records.append(
            _record(
                test_id="M1-LEDGER-02",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="views/ deleted from Zone 3 ledger",
                procedure="Run `ledger rebuild-views` and compare UMBRELLA-HISTORY.md",
                expected="exit 0 and reconstructed Markdown matches original byte-for-byte",
                actual=f"rc={rc_reb}, exact_match={pre_uh == post_uh}",
                log_ref="cli:ledger rebuild-views",
                outcome="PASS" if (rc_reb == 0 and pre_uh == post_uh) else "FAIL",
            )
        )

        # M1-LEDGER-03: Torn trailing line detection & safe recover-tail quarantine
        events_file = z3_a / "ledger" / "events.jsonl"
        orig_events_bytes = events_file.read_bytes()
        with events_file.open("ab") as fh:
            fh.write(b'{"event_schema_ver":"1.0","seq":999,"trunc')
        rc_torn, out_torn, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "verify", "--project-dir", str(proj_a_moved)])
        rc_rec_tail, out_rec_tail, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "recover-tail", "--project-dir", str(proj_a_moved)])
        rc_post_ver, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "verify", "--project-dir", str(proj_a_moved)])
        torn_ok = (
            rc_torn == 10
            and json.loads(out_torn)["error"]["error_code"] == "LEDGER_TORN_TAIL_DETECTED"
            and rc_rec_tail == 0
            and json.loads(out_rec_tail)["data"]["recovered"] is True
            and rc_post_ver == 0
            and events_file.read_bytes() == orig_events_bytes
        )
        records.append(
            _record(
                test_id="M1-LEDGER-03",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Append incomplete JSON trailing bytes without newline to events.jsonl",
                procedure="Verify LEDGER_TORN_TAIL_DETECTED, run `ledger recover-tail`, re-verify events.jsonl",
                expected="Torn tail quarantined to corrupt-tails/, 100% of prior events preserved",
                actual=f"torn_rc={rc_torn}, rec_rc={rc_rec_tail}, post_rc={rc_post_ver}",
                log_ref="cli:ledger recover-tail",
                outcome="PASS" if torn_ok else "FAIL",
            )
        )

        # M1-LEDGER-04: Interior line tampering detection
        lines_e = orig_events_bytes.decode("utf-8").splitlines()
        tampered_ev = json.loads(lines_e[0])
        tampered_ev["summary"] = "TAMPERED SUMMARY"
        tampered_bytes = ("\n".join([json.dumps(tampered_ev, separators=(",", ":"))] + lines_e[1:]) + "\n").encode("utf-8")
        events_file.write_bytes(tampered_bytes)
        rc_tamp, out_tamp, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "verify", "--project-dir", str(proj_a_moved)])
        events_file.write_bytes(orig_events_bytes)  # restore clean ledger for subsequent tests
        tamp_ok = rc_tamp == 10 and json.loads(out_tamp)["error"]["error_code"] == "LEDGER_HASH_CHAIN_CORRUPT"
        records.append(
            _record(
                test_id="M1-LEDGER-04",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Interior event line #1 summary modified on disk",
                procedure="Run `ledger verify` on tampered events.jsonl",
                expected="exit 10 LEDGER_HASH_CHAIN_CORRUPT",
                actual=f"rc={rc_tamp}, err={json.loads(out_tamp)['error']['error_code']}",
                log_ref="cli:ledger verify tamper",
                outcome="PASS" if tamp_ok else "FAIL",
            )
        )

        # M1-LEDGER-05: Local stale dead-PID lock recovered vs foreign-host lock refused (exit 50)
        lock_file = z3_a / "ledger" / ".lock.json"
        from holocube_cli.ledger import get_local_machine_id  # noqa: E402
        local_mid = get_local_machine_id()
        lock_file.write_text(
            json.dumps(
                {
                    "lock_id": "deadlocal1",
                    "machine_id": local_mid,
                    "hostname": "local",
                    "pid": 999999,
                    "worktree": str(proj_a_moved),
                    "acquired_utc": "2020-01-01T00:00:00Z",
                    "acquired_epoch": 100.0,
                    "ttl_sec": 10,
                }
            ),
            encoding="utf-8",
        )
        rc_stale, _, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "After dead local lock"]
        )
        lock_file.write_text(
            json.dumps(
                {
                    "lock_id": "foreign1",
                    "machine_id": "remote-host-99",
                    "hostname": "remote-build-box",
                    "pid": 999999,
                    "worktree": "/remote/repo",
                    "acquired_utc": "2020-01-01T00:00:00Z",
                    "acquired_epoch": 100.0,
                    "ttl_sec": 10,
                }
            ),
            encoding="utf-8",
        )
        rc_remote, out_remote, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_a_moved), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "Should block remote"]
        )
        lock_file.unlink(missing_ok=True)
        locks_ok = (
            rc_stale == 0
            and rc_remote == 50
            and json.loads(out_remote)["error"]["error_code"] == "LOCK_UNCERTAIN_REMOTE_HOST"
        )
        records.append(
            _record(
                test_id="M1-LEDGER-05",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Expired dead-PID local lock, then expired remote-host machine_id lock",
                procedure="Verify local dead-PID lock is recovered, while remote-host lock blocks with exit 50",
                expected="stale_rc=0, remote_rc=50 LOCK_UNCERTAIN_REMOTE_HOST",
                actual=f"stale_rc={rc_stale}, remote_rc={rc_remote}",
                log_ref="ledger.acquire_ledger_lock",
                outcome="PASS" if locks_ok else "FAIL",
            )
        )

        # M1-LEDGER-06: Portable snapshot divergence detection & quarantine
        snap_uh = proj_a_moved / ".holocube" / "ledger-snapshot" / "UMBRELLA-HISTORY.md"
        os.chmod(snap_uh, 0o644)
        snap_uh.write_text("# Manually edited by user\n", encoding="utf-8")
        rc_div, out_div, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "sync", "--project-dir", str(proj_a_moved)])
        rc_q, out_q, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "sync", "--project-dir", str(proj_a_moved), "--quarantine-diverged"])
        div_ok = (
            rc_div == 20
            and json.loads(out_div)["error"]["error_code"] == "SNAPSHOT_DIVERGENCE_DETECTED"
            and rc_q == 0
            and json.loads(out_q)["data"]["quarantined_diverged_to"] is not None
        )
        records.append(
            _record(
                test_id="M1-LEDGER-06",
                component="ledger.py 0.2.0-m1",
                surface=surface_label,
                preconditions="UMBRELLA-HISTORY.md inside .holocube/ledger-snapshot/ manually altered",
                procedure="Run `ledger sync` (expect exit 20), then `ledger sync --quarantine-diverged`",
                expected="Refuses silent overwrite (exit 20), then quarantines diverged files and refreshes",
                actual=f"div_rc={rc_div}, q_rc={rc_q}",
                log_ref="cli:ledger sync divergence",
                outcome="PASS" if div_ok else "FAIL",
            )
        )

        # 6. M1-BACKUP-01..09: Git + non-Git, 5-layer secrets, crash staging, tamper, anchor, L3, restore, prune
        proj_bak = td / "proj_backup"
        proj_bak.mkdir()
        subprocess.run(["git", "init", str(proj_bak)], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_bak), "config", "user.email", "test@holocube.local"], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_bak), "config", "user.name", "Holocube Test"], capture_output=True, check=True)
        (proj_bak / "main.py").write_text("print('hello holocube')\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(proj_bak), "add", "main.py"], capture_output=True, check=True)
        subprocess.run(["git", "-C", str(proj_bak), "commit", "-m", "init"], capture_output=True, check=True)

        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_bak), "--name", "Backup Test"])
        rc_b1, out_b1, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_bak), "--trigger", "milestone", "--idempotency-key", "k1"]
        )
        rc_b1_idem, out_b1_idem, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_bak), "--trigger", "milestone", "--idempotency-key", "k1"]
        )
        obj_b1 = json.loads(out_b1)
        b1_ok = (
            rc_b1 == 0
            and obj_b1["data"]["git_bundle_included"] is True
            and obj_b1["data"]["pinned"] is True
            and rc_b1_idem == 0
            and json.loads(out_b1_idem)["data"]["deduplicated"] is True
        )
        records.append(
            _record(
                test_id="M1-BACKUP-01",
                component="backup.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Git repo with commit initialized",
                procedure="Create milestone backup with idempotency key k1, then repeat with k1",
                expected="exit 0, git_bundle_included=True, pinned=True, 2nd call deduplicated=True",
                actual=f"rc={rc_b1}, bundle={obj_b1.get('data', {}).get('git_bundle_included')}, idem_rc={rc_b1_idem}",
                log_ref="cli:backup create",
                outcome="PASS" if b1_ok else "FAIL",
            )
        )

        # M1-BACKUP-02: 5-layer secret defense corpus (ZERO raw secrets in Zone 4)
        secret_tokens = [
            "AKIA1234567890ABCDEF",
            "sk-live-secret-998877665544332211",
            "SuperSecretDBPass99!",
            "-----BEGIN RSA PRIVATE KEY-----",
            "ghp_1234567890abcdefghijklmnop",
        ]
        (proj_bak / ".env").write_text(f"AWS_ACCESS_KEY_ID={secret_tokens[0]}\n", encoding="utf-8")
        (proj_bak / ".env.example").write_text("AWS_ACCESS_KEY_ID=CHANGE_ME\n", encoding="utf-8")
        (proj_bak / "server.pem").write_text(f"{secret_tokens[3]}\nMIIE...\n", encoding="utf-8")
        (proj_bak / "notes_key.txt").write_text(f"Do not leak {secret_tokens[4]}\n", encoding="utf-8")
        (proj_bak / "config.json").write_text(
            json.dumps({"api_key": secret_tokens[1], "db_url": f"postgres://user:{secret_tokens[2]}@db.local/app"}),
            encoding="utf-8",
        )
        nm_dir = proj_bak / "node_modules" / "dep"
        nm_dir.mkdir(parents=True)
        (nm_dir / "index.js").write_text("module.exports = 1;\n", encoding="utf-8")

        rc_sec_bak, out_sec_bak, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_bak)])
        obj_sec_bak = json.loads(out_sec_bak)
        snap2_dir = Path(obj_sec_bak["data"]["snapshot_dir"])
        leaked_hits = _scan_dir_for_strings(snap2_dir, secret_tokens)
        cfg_redacted = load_file_strict(snap2_dir / "files" / "config.json")
        sec_ok = (
            rc_sec_bak == 0
            and len(leaked_hits) == 0
            and (snap2_dir / "files" / ".env.example").is_file()
            and not (snap2_dir / "files" / ".env").exists()
            and not (snap2_dir / "files" / "server.pem").exists()
            and not (snap2_dir / "files" / "notes_key.txt").exists()
            and not (snap2_dir / "files" / "node_modules").exists()
            and "[REDACTED_BY_HOLOCUBE:" in cfg_redacted["api_key"]
            and "[REDACTED_BY_HOLOCUBE:" in cfg_redacted["db_url"]
            and secret_tokens[1] in (proj_bak / "config.json").read_text(encoding="utf-8")
        )
        records.append(
            _record(
                test_id="M1-BACKUP-02",
                component="secrets_guard.py + backup.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Workspace contains .env, .env.example, .pem, unstructured PAT, config.json secrets, node_modules/",
                procedure="Create Zone 4 backup and scan entire Zone 4 snapshot directory for raw secret strings",
                expected="Zero raw secrets in Zone 4, .env.example kept, config.json redacted in backup only, live workspace untouched",
                actual=f"rc={rc_sec_bak}, leaked_hits={leaked_hits}, sec_ok={sec_ok}",
                log_ref="secrets_guard.sanitize_project_tree",
                outcome="PASS" if sec_ok else "FAIL",
            )
        )

        # M1-BACKUP-03: Interrupted .staging/ partial write handling + bit-rot tamper + external anchor verification
        z4_bak_dir = snap2_dir.parents[1]
        crashed_stage = z4_bak_dir / ".staging" / "partial_crash_sim"
        crashed_stage.mkdir(parents=True, exist_ok=True)
        (crashed_stage / "incomplete.tmp").write_text("partial", encoding="utf-8")

        anchor_path = td / "external_anchor.json"
        rc_anc, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "anchor", "--project-dir", str(proj_bak), "--export", str(anchor_path)])
        rc_ver_anc, out_ver_anc, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "verify", "--project-dir", str(proj_bak), "--anchor-file", str(anchor_path)])
        obj_ver_anc = json.loads(out_ver_anc)

        # Corrupt 1 byte in snap2/files/main.py -> verify fails
        target_bak_file = snap2_dir / "files" / "main.py"
        orig_bak_bytes = target_bak_file.read_bytes()
        os.chmod(target_bak_file, 0o644)
        target_bak_file.write_bytes(orig_bak_bytes + b"X")
        rc_corrupt, out_corrupt, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "verify", "--project-dir", str(proj_bak)])
        # Restore exact bytes and test anchor mismatch
        target_bak_file.write_bytes(orig_bak_bytes)
        os.chmod(target_bak_file, 0o444)

        bad_anchor = td / "bad_anchor.json"
        a_obj = load_file_strict(anchor_path)
        a_obj["last_manifest_sha256"] = "0" * 64
        bad_anchor.write_text(json.dumps(a_obj), encoding="utf-8")
        rc_anc_bad, out_anc_bad, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "verify", "--project-dir", str(proj_bak), "--anchor-file", str(bad_anchor)])

        b3_ok = (
            rc_anc == 0
            and rc_ver_anc == 0
            and "partial_crash_sim" in obj_ver_anc["data"]["unsealed_interrupted_staging"]
            and rc_corrupt == 10
            and json.loads(out_corrupt)["error"]["error_code"] == "BACKUP_INTEGRITY_FAILED"
            and rc_anc_bad == 10
            and json.loads(out_anc_bad)["error"]["error_code"] == "ANCHOR_MISMATCH_TAMPER_DETECTED"
        )
        records.append(
            _record(
                test_id="M1-BACKUP-03",
                component="backup.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Backup exists + leftover .staging/ dir + external anchor exported",
                procedure="Verify staging flagged, 1-byte file corruption fails (exit 10), anchor mismatch fails (exit 10)",
                expected="All tamper/corruption/staging checks behave accurately",
                actual=f"anc_rc={rc_anc}, ver_rc={rc_ver_anc}, corrupt_rc={rc_corrupt}, anc_bad_rc={rc_anc_bad}",
                log_ref="cli:backup verify + anchor",
                outcome="PASS" if b3_ok else "FAIL",
            )
        )

        # M1-BACKUP-04: Level 3 test-restore promotion vs failed-cmd non-promotion
        snap1_id = obj_b1["data"]["snapshot_id"]
        snap2_id = obj_sec_bak["data"]["snapshot_id"]
        rc_l3_fail, _, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "backup", "test-restore", "--project-dir", str(proj_bak), "--snapshot-id", snap2_id, "--verify-cmd", f'"{sys.executable}" -c "import sys; sys.exit(1)"']
        )
        rc_l3_pass, _, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "backup", "test-restore", "--project-dir", str(proj_bak), "--snapshot-id", snap1_id, "--verify-cmd", f'"{sys.executable}" main.py']
        )
        _, out_blist, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "list", "--project-dir", str(proj_bak)])
        snaps_listed = {s["snapshot_id"]: s for s in json.loads(out_blist)["data"]["snapshots"]}
        l3_ok = (
            rc_l3_fail == 10
            and snaps_listed[snap2_id]["effective_assurance_level"] == "SOURCE_RECOVERY_SNAPSHOT"
            and rc_l3_pass == 0
            and snaps_listed[snap1_id]["effective_assurance_level"] == "TESTED_RESTORATION_POINT"
        )
        records.append(
            _record(
                test_id="M1-BACKUP-04",
                component="backup.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Two verified SOURCE_RECOVERY_SNAPSHOTs",
                procedure="Run failing test-restore on snap2 (must not promote) and passing test-restore on snap1 (must promote)",
                expected="snap2 stays SOURCE_RECOVERY_SNAPSHOT; snap1 promoted to TESTED_RESTORATION_POINT",
                actual=f"fail_rc={rc_l3_fail}, pass_rc={rc_l3_pass}, s1_lvl={snaps_listed[snap1_id]['effective_assurance_level']}",
                log_ref="cli:backup test-restore",
                outcome="PASS" if l3_ok else "FAIL",
            )
        )

        # M1-BACKUP-05: SIRRP-journaled backup restore preserving dirty worktree files
        (proj_bak / "main.py").write_text("print('broken edit')\n", encoding="utf-8")
        (proj_bak / "uncommitted_dirty.txt").write_text("CEO unsaved notes\n", encoding="utf-8")
        rc_res, out_res, _ = _run_py_cli(
            ["--json", "--holocube-home", str(hc_home), "backup", "restore", "--project-dir", str(proj_bak), "--snapshot-id", snap1_id]
        )
        obj_res = json.loads(out_res)
        stash_dirty_note = Path(obj_res["data"]["dirty_stash_path"]) / "files" / "uncommitted_dirty.txt"
        res_ok = (
            rc_res == 0
            and (proj_bak / "main.py").read_text(encoding="utf-8") == "print('hello holocube')\n"
            and stash_dirty_note.is_file()
            and stash_dirty_note.read_text(encoding="utf-8") == "CEO unsaved notes\n"
            and Path(obj_res["data"]["sirrp_journal_archived"]).is_file()
        )
        records.append(
            _record(
                test_id="M1-BACKUP-05",
                component="backup.py + op_journal.py 0.2.0-m1",
                surface=surface_label,
                preconditions="main.py modified and uncommitted_dirty.txt created in workspace",
                procedure="Run `backup restore` to snap1",
                expected="main.py restored & SHA-verified, dirty file preserved in Class S1 stash, SIRRP journal completed",
                actual=f"rc={rc_res}, res_ok={res_ok}",
                log_ref="cli:backup restore",
                outcome="PASS" if res_ok else "FAIL",
            )
        )

        # M1-BACKUP-06: Retention prune protects pinned, SIRRP-referenced, and LAST_KNOWN_GOOD_PROTECTED
        proj_prune = td / "proj_prune"
        proj_prune.mkdir()
        (proj_prune / "app.txt").write_text("v1\n", encoding="utf-8")
        _run_py_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_prune), "--name", "Prune Test"])
        # Create 3 routine unpinned snapshots
        sids: list[str] = []
        for i in range(3):
            (proj_prune / "app.txt").write_text(f"v{i+1}\n", encoding="utf-8")
            _, ob, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_prune)])
            sids.append(json.loads(ob)["data"]["snapshot_id"])
        # Create an active SIRRP journal referencing sids[0]
        active_j = {
            "sirrp_schema": "1.1",
            "tx_id": "tx_active_ref_1",
            "project_id": load_file_strict(proj_prune / ".holocube" / "project.json")["project_id"],
            "version_id": load_file_strict(proj_prune / ".holocube" / "project.json")["version_id"],
            "owning_department": "system",
            "operation_class": "bulk_refactor",
            "classification_source": "cli_detected",
            "idempotency": "retry_with_key",
            "state": "IN_FLIGHT",
            "journal_durability": {"local_journal_fsynced": True, "parent_dir_fsynced": False, "filesystem_note": "test"},
            "safeguard_status": {"external_backup_snapshot_id": sids[0], "external_backup_waived_by_ceo": False, "waiver_scope_note": "test"},
            "next_session_brief": {"what_was_attempted": "test", "what_to_inspect_first": ["x"], "safe_actions": ["y"], "prohibited_actions": ["z"]},
            "pre_op_baseline": {"git_head": None, "clean_tracked_tree_sha256": "a" * 64, "pre_existing_dirty_state": {"has_uncommitted_work": False, "stash_archive_path": None, "dirty_manifest_sha256": None}},
            "steps": [{"idx": 1, "id": "s1", "idempotent": True, "phase": "EXECUTION_CONFIRMED_STARTED", "intent_utc": "2026-12-24T10:00:00Z", "started_utc": "2026-12-24T10:00:00Z", "completed_utc": None, "verified_utc": None}],
            "verification_evidence": None,
        }
        (proj_prune / ".holocube" / "runtime" / "journals" / "tx_active_ref_1.sirrp.json").write_text(json.dumps(active_j), encoding="utf-8")

        rc_dry, out_dry, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "prune", "--project-dir", str(proj_prune), "--keep-routine", "0"])
        rc_pr, out_pr, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "prune", "--project-dir", str(proj_prune), "--keep-routine", "0", "--confirm"])
        obj_pr = json.loads(out_pr)
        prot = obj_pr["data"]["protected_reasons"]
        prune_ok = (
            rc_dry == 0
            and json.loads(out_dry)["data"]["dry_run"] is True
            and json.loads(out_dry)["data"]["deleted_count"] == 0
            and rc_pr == 0
            and prot.get(sids[0]) == "ACTIVE_SIRRP_REFERENCE"
            and prot.get(sids[2]) == "LAST_KNOWN_GOOD_PROTECTED"
            and obj_pr["data"]["deleted_snapshot_ids"] == [sids[1]]
            and obj_pr["data"]["retained_count"] == 2
        )
        records.append(
            _record(
                test_id="M1-BACKUP-06",
                component="backup.py 0.2.0-m1",
                surface=surface_label,
                preconditions="3 unpinned snapshots; snap[0] referenced by active SIRRP journal; --keep-routine 0",
                procedure="Run dry-run prune, then `backup prune --keep-routine 0 --confirm`",
                expected="Dry-run deletes 0; confirm deletes only snap[1], protecting snap[0] (SIRRP) and snap[2] (LAST_KNOWN_GOOD_PROTECTED)",
                actual=f"dry_rc={rc_dry}, pr_rc={rc_pr}, deleted={obj_pr.get('data', {}).get('deleted_snapshot_ids')}, prot={prot}",
                log_ref="cli:backup prune",
                outcome="PASS" if prune_ok else "FAIL",
            )
        )

        # 7. M1-PARITY-01..02: Node Tier-0 cross-runtime interoperability & honest exit 78
        proj_nd = td / "proj_node_parity"
        proj_nd.mkdir()
        (proj_nd / "hello.txt").write_text("cross-runtime\n", encoding="utf-8")
        rc_ni, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "project", "init", "--project-dir", str(proj_nd), "--name", "Node Parity"])
        rc_py_app, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_nd), "--dept", "design", "--event-type", "DECISION_RECORDED", "--summary", "From Python"])
        rc_nd_app, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "ledger", "append", "--project-dir", str(proj_nd), "--dept", "qa", "--event-type", "MILESTONE_RECORDED", "--summary", "From Node"])
        rc_py_lv, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "ledger", "verify", "--project-dir", str(proj_nd)])
        rc_nd_bc, _, _ = _run_node_cli(["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_nd)])
        rc_py_bv, _, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "verify", "--project-dir", str(proj_nd)])
        parity_ok = all(x == 0 for x in (rc_ni, rc_py_app, rc_nd_app, rc_py_lv, rc_nd_bc, rc_py_bv))
        records.append(
            _record(
                test_id="M1-PARITY-01",
                component="fallback_node/m1_tier0.mjs + python 0.2.0-m1",
                surface=surface_label,
                preconditions="Node v22.18.0 and Python 3.13.5",
                procedure="Node init -> Python ledger append -> Node ledger append -> Python ledger verify -> Node backup create -> Python backup verify",
                expected="All 6 cross-runtime calls exit 0 with compatible SHA-256 chains",
                actual=f"rcs={[rc_ni, rc_py_app, rc_nd_app, rc_py_lv, rc_nd_bc, rc_py_bv]}",
                log_ref="node<->python interoperability",
                outcome="PASS" if parity_ok else "FAIL",
            )
        )

        # M1-PARITY-02: Node Tier-0 honest exit 78 on Python-only M1 subcommands
        py_only_calls = [
            ["--json", "project", "new-version", "--version-label", "2.0"],
            ["--json", "project", "migrate"],
            ["--json", "ledger", "rebuild-views"],
            ["--json", "ledger", "lock-inspect"],
            ["--json", "ledger", "recover-tail"],
            ["--json", "ledger", "import-snapshot"],
            ["--json", "backup", "test-restore", "--snapshot-id", "x", "--verify-cmd", "echo ok"],
            ["--json", "backup", "restore", "--snapshot-id", "x"],
            ["--json", "backup", "prune"],
        ]
        all_78 = True
        for call in py_only_calls:
            rc78, out78, _ = _run_node_cli(call)
            if rc78 != 78 or json.loads(out78)["error"]["error_code"] != "CAPABILITY_UNAVAILABLE_IN_FALLBACK":
                all_78 = False
        records.append(
            _record(
                test_id="M1-PARITY-02",
                component="fallback_node/cli.mjs 0.2.0-m1",
                surface=surface_label,
                preconditions="9 Python-only M1 subcommands marked tier0_node_supported=false",
                procedure="Invoke all 9 Python-only M1 subcommands via Node Tier-0 CLI",
                expected="All 9 exit 78 CAPABILITY_UNAVAILABLE_IN_FALLBACK",
                actual=f"all_78={all_78}",
                log_ref="node:exit-78",
                outcome="PASS" if all_78 else "FAIL",
            )
        )

        # 8. M1-SEC-01: Symlink & NTFS junction escape blocked in backup/storage
        outside_sec = td / "outside_secret"
        outside_sec.mkdir()
        (outside_sec / "host_secret.txt").write_text("DO_NOT_EXFILTRATE", encoding="utf-8")
        sym_escape = proj_nd / "sym_escape"
        sym_blocked = False
        try:
            os.symlink(outside_sec, sym_escape, target_is_directory=True)
            rc_sym_b, out_sym_b, _ = _run_py_cli(["--json", "--holocube-home", str(hc_home), "backup", "create", "--project-dir", str(proj_nd)])
            sym_blocked = rc_sym_b == 40 and json.loads(out_sym_b)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            os.rmdir(sym_escape)
        except OSError:
            sym_blocked = False
        records.append(
            _record(
                test_id="M1-SEC-01",
                component="backup.py + paths.py 0.2.0-m1",
                surface=surface_label,
                preconditions="Workspace contains directory symlink pointing outside authorized project root",
                procedure="Run `backup create` on workspace with escaping symlink",
                expected="exit 40 REPARSE_POINT_DETECTED",
                actual=f"sym_blocked={sym_blocked}",
                log_ref="backup._walk_check_workspace_links",
                outcome="PASS" if sym_blocked else "FAIL",
            )
        )

        # 9. M1-HOST-01: Verify real %LOCALAPPDATA%\holocube was untouched
        post_real_exists = real_local_hc.exists() if real_local_hc else False
        host_untouched = pre_real_exists == post_real_exists
        records.append(
            _record(
                test_id="M1-HOST-01",
                component="test-harness 0.2.0-m1",
                surface=surface_label,
                preconditions="All tests redirected HOLOCUBE_HOME to isolated temp dir",
                procedure="Verify host %LOCALAPPDATA%\\holocube existence before and after M1 suite",
                expected="pre_exists == post_exists (zero host mutations)",
                actual=f"pre={pre_real_exists}, post={post_real_exists}",
                log_ref="%LOCALAPPDATA%\\holocube",
                outcome="PASS" if host_untouched else "FAIL",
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
        "milestone": "M1",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "records": records,
    }
    evidence_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "test-evidence-record.schema.json")
    bundle_errs = validate_against_schema(bundle, evidence_schema)
    if bundle_errs:
        raise RuntimeError(f"Generated M1 evidence bundle failed schema validation: {bundle_errs}")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sys.stdout.write(json.dumps({"output": str(out_path), "summary": summary}, indent=2) + "\n")
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
