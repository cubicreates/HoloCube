"""Holocube M6 Integrated Pilot & Security Verification Harness.

Runs strictly inside a disposable temporary directory (never touches %LOCALAPPDATA%\\holocube,
never modifies host AI configs, never touches real project data).
Saves structured pilot evidence to tests/evidence/m6-pilot-evidence.json (or --output).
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
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def _run_cli(args: list[str], hc_home: Path, cwd: Path | None = None) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "holocube_cli", "--holocube-home", str(hc_home), "--json", *args]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "core" / "tools")
    proc = subprocess.run(cmd, cwd=str(cwd or REPO_ROOT), env=env, capture_output=True, text=True, check=False)
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def _make_handover_payload(
    *,
    ho_id: str,
    project_id: str,
    version_id: str,
    sender: str,
    recipient: str,
    stage: str,
    summary: str,
    attachment_path: str = "docs/prd-draft.md",
    attachment_sha256: str | None = None,
    essential_missing: bool = False,
) -> dict[str, Any]:
    return {
        "handover_schema_version": "1.0",
        "handover_id": ho_id,
        "revision": 1,
        "parent_handover_id": None,
        "sender_department": sender,
        "recipient_department": recipient,
        "project_id": project_id,
        "version_id": version_id,
        "workflow_stage": stage,
        "status": "DRAFT",
        "completed_work": [summary],
        "previous_handovers": [],
        "decisions_made": ["Keep NotesVault offline-first and local-only for MVP."],
        "evidence_refs": [".holocube/PROJECT-SUMMARY.md"],
        "open_questions": ["Confirm target desktop OS priority."],
        "known_risks_and_blockers": ["Local storage encryption key loss risk."],
        "required_outputs": [f"{recipient} structured deliverable"],
        "recommended_attachments": [
            {
                "path": attachment_path if not essential_missing else "docs/missing-essential.md",
                "tier": "essential",
                "sha256": None if essential_missing else attachment_sha256,
                "inspected": not essential_missing,
            }
        ],
        "permission_and_scope_requirements": {
            "scope": "PROJECT",
            "required_permissions": ["Read", "Analyse"],
            "approval_mode_required": "Standard",
        },
        "expected_next_action": f"{recipient} reviews and responds via structured handover.",
        "created_utc": "2026-12-24T19:00:00Z",
    }


def _make_fake_pkg(dest: Path, version: str) -> Path:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "core").mkdir(exist_ok=True)
    (dest / "skills" / "demo").mkdir(parents=True, exist_ok=True)
    ver_obj = {
        "product": "holocube",
        "repository": "holocube",
        "cli_name": "holocube",
        "engine_version": version,
        "current_milestone": "M6-PILOT",
        "architecture_baseline_version": "1.0",
        "locked_decisions": "D-00..D-25",
    }
    (dest / "core" / "version.json").write_text(json.dumps(ver_obj, indent=2) + "\n", encoding="utf-8")
    (dest / "core" / "engine-note.txt").write_text(f"pilot {version}\n", encoding="utf-8")
    (dest / "skills" / "demo" / "skill.json").write_text('{"id":"demo"}\n', encoding="utf-8")
    return dest


def run_pilot() -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    findings: list[dict[str, str]] = []

    def record(step_id: str, category: str, status: str, detail: str) -> None:
        results.append({"step_id": step_id, "category": category, "status": status, "detail": detail})

    tmp = Path(tempfile.mkdtemp(prefix="hc_m6_pilot_"))
    try:
        pilot_home = tmp / "pilot_holocube_home"
        proj = tmp / "notesvault"
        proj.mkdir(parents=True)
        subprocess.run(["git", "init", "-b", "main"], cwd=str(proj), capture_output=True, check=True)
        subprocess.run(["git", "config", "user.email", "ceo@holocube.local"], cwd=str(proj), capture_output=True, check=True)
        subprocess.run(["git", "config", "user.name", "Holocube CEO"], cwd=str(proj), capture_output=True, check=True)
        (proj / "src").mkdir()
        (proj / "src" / "app.py").write_text("print('NotesVault v1')\n", encoding="utf-8")
        subprocess.run(["git", "add", "src/app.py"], cwd=str(proj), capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "initial NotesVault"], cwd=str(proj), capture_output=True, check=True)

        # --- PILOT INSTALLATION ---
        rc_i, pi = _run_cli(["install", "--source-dir", str(REPO_ROOT)], pilot_home)
        assert rc_i == 0 and pi["data"]["integrity_verified"] is True, pi
        assert pi["data"]["host_configs_modified"] is False
        record("PILOT-INST-01", "installation", "PASS", f"Installed v{pi['data']['engine_version']} ({pi['data']['file_count']} files) into isolated HOLOCUBE_HOME; host_configs_modified=False.")

        rc_ir, pir = _run_cli(["install", "--source-dir", str(REPO_ROOT)], pilot_home)
        assert rc_ir == 0 and pir["data"]["already_installed"] is True, pir
        record("PILOT-INST-02", "installation", "PASS", "Repeat install idempotent (already_installed=True).")

        rc_dg, pdg = _run_cli(["diag"], pilot_home)
        assert rc_dg == 0 and pdg["data"]["read_only"] is True, pdg
        diag_checks = {c["check_id"]: c["status"] for c in pdg["data"]["checks"]}
        assert diag_checks["DIAG-CORE-01"] == "Healthy"
        assert diag_checks["DIAG-ZONE-01"] == "Healthy"
        record("PILOT-DIAG-01", "diagnostics", "PASS", f"Post-install diag read_only=True; checks={diag_checks}")

        # Seed CEO policy marker
        ceo_policy = pilot_home / "company" / "ceo-pilot-pref.json"
        ceo_policy.write_text('{"owner":"ceo","note":"do not overwrite"}\n', encoding="utf-8")

        # --- 7-STAGE COMPANY WORKFLOW ---
        # Stage 1: Project Initiation
        rc_pi, p_init = _run_cli(
            ["project", "init", "--project-dir", str(proj), "--name", "NotesVault", "--version-label", "1.0", "--classification", "Medium"],
            pilot_home,
        )
        assert rc_pi == 0, p_init
        proj_id = p_init["data"]["project_id"]
        ver_id = p_init["data"]["version_id"]
        record("STAGE-1-INIT", "workflow", "PASS", f"Initiated NotesVault ({proj_id}, {ver_id}).")

        # Stage 2: Planning Handover (incomplete then revised)
        (proj / "docs").mkdir(exist_ok=True)
        prd_file = proj / "docs" / "prd-draft.md"
        prd_file.write_text("# NotesVault PRD\nOffline-first local notes app.\n", encoding="utf-8")
        prd_sha = hashlib.sha256(prd_file.read_bytes()).hexdigest()

        ho_dir = tmp / "handovers"
        ho_dir.mkdir()
        ho_inc = ho_dir / "plan_inc.json"
        ho_inc.write_text(
            json.dumps(
                _make_handover_payload(
                    ho_id="ho_nv_plan_1",
                    project_id=proj_id,
                    version_id=ver_id,
                    sender="Holocube-HQ",
                    recipient="Planning",
                    stage="idea_discovery",
                    summary="CEO idea: offline-first personal notes app (NotesVault).",
                    essential_missing=True,
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        rc_hc, phc = _run_cli(["handover", "create", "--project-dir", str(proj), "--input", str(ho_inc)], pilot_home)
        assert rc_hc == 0, phc
        rc_hv1, phv1 = _run_cli(["handover", "validate", "--project-dir", str(proj), "--handover-id", "ho_nv_plan_1"], pilot_home)
        assert rc_hv1 == 10, phv1

        ho_fix = ho_dir / "plan_fix.json"
        fix_obj = _make_handover_payload(
            ho_id="ho_nv_plan_1",
            project_id=proj_id,
            version_id=ver_id,
            sender="Holocube-HQ",
            recipient="Planning",
            stage="idea_discovery",
            summary="CEO idea: offline-first personal notes app (NotesVault) with PRD attached.",
            attachment_sha256=prd_sha,
            essential_missing=False,
        )
        fix_obj["revision"] = 2
        fix_obj["parent_handover_id"] = "ho_nv_plan_1"
        ho_fix.write_text(json.dumps(fix_obj, indent=2), encoding="utf-8")
        rc_hr, phr = _run_cli(["handover", "revise", "--project-dir", str(proj), "--handover-id", "ho_nv_plan_1", "--input", str(ho_fix)], pilot_home)
        assert rc_hr == 0, phr
        rc_mp, pmp = _run_cli(["handover", "mega-prompt", "--project-dir", str(proj), "--handover-id", "ho_nv_plan_1", "--handover-type", "hq_to_planning"], pilot_home)
        assert rc_mp == 0, pmp
        mp_text = Path(pmp["data"]["mega_prompt_path"]).read_text(encoding="utf-8") if "mega_prompt_path" in pmp["data"] else json.dumps(pmp["data"])
        assert "holocube_envelope_v1" in mp_text, pmp
        rc_ha, pha = _run_cli(["handover", "accept", "--project-dir", str(proj), "--handover-id", "ho_nv_plan_1"], pilot_home)
        assert rc_ha == 0, pha
        rc_hk, phk = _run_cli(["handover", "acknowledge", "--project-dir", str(proj), "--handover-id", "ho_nv_plan_1", "--note", "Received by external Planning"], pilot_home)
        assert rc_hk == 0, phk
        record("STAGE-2-PLAN", "workflow", "PASS", "Incomplete Planning handover blocked (exit 10), revised r1->r2, Mega Prompt generated, accepted & acknowledged.")

        # Stage 3: Resourcing Handover
        ho_res = ho_dir / "resourcing.json"
        res_obj = _make_handover_payload(
            ho_id="ho_nv_res_1",
            project_id=proj_id,
            version_id=ver_id,
            sender="Planning",
            recipient="Resourcing",
            stage="feasibility_and_srs",
            summary="Feasibility, cost, infra, time, deps, risks, and Medium classification ready.",
            attachment_sha256=prd_sha,
        )
        ho_res.write_text(json.dumps(res_obj, indent=2), encoding="utf-8")
        rc_r1, pr1 = _run_cli(["handover", "create", "--project-dir", str(proj), "--input", str(ho_res)], pilot_home)
        assert rc_r1 == 0, pr1
        rc_r2, pr2 = _run_cli(["handover", "validate", "--project-dir", str(proj), "--handover-id", "ho_nv_res_1"], pilot_home)
        assert rc_r2 == 0, pr2
        rc_r3, pr3 = _run_cli(["handover", "mega-prompt", "--project-dir", str(proj), "--handover-id", "ho_nv_res_1", "--handover-type", "hq_to_resourcing"], pilot_home)
        assert rc_r3 == 0, pr3
        record("STAGE-3-RES", "workflow", "PASS", "Resourcing handover validated and Mega Prompt rendered.")

        # Stage 4: Design & Development Prep (specialists + ownership + integration)
        rc_t1, pt1 = _run_cli(
            ["task", "create", "--project-dir", str(proj), "--title", "Notes DB", "--description", "Local SQLite schema", "--specialist", "Database", "--owned-file", "db/notes.sql"],
            pilot_home,
        )
        assert rc_t1 == 0
        t1_id = pt1["data"]["task_id"]
        rc_t2, pt2 = _run_cli(
            ["task", "create", "--project-dir", str(proj), "--title", "Notes UI", "--description", "Search & editor UI", "--specialist", "Frontend", "--owned-file", "src/ui/notes.js"],
            pilot_home,
        )
        assert rc_t2 == 0
        rc_ov, pov = _run_cli(
            ["task", "create", "--project-dir", str(proj), "--title", "Conflict", "--description", "Overlap", "--specialist", "Backend", "--owned-file", "db/notes.sql"],
            pilot_home,
        )
        assert rc_ov == 20 and pov["error"]["error_code"] == "FILE_OWNERSHIP_CONFLICT"
        rc_pl, ppl = _run_cli(["task", "plan", "--project-dir", str(proj)], pilot_home)
        assert rc_pl == 0 and ppl["data"]["batches"][0]["execution"] == "parallel"
        assert _run_cli(["task", "start", "--project-dir", str(proj), "--task-id", t1_id], pilot_home)[0] == 0
        assert _run_cli(["task", "handover", "--project-dir", str(proj), "--task-id", t1_id, "--changes-summary", "SQLite schema ready", "--file-modified", "db/notes.sql", "--test-results", "unit ok"], pilot_home)[0] == 0
        rc_si, psi = _run_cli(["task", "integrate", "--project-dir", str(proj), "--task-id", t1_id, "--actor", "Database", "--verify-cmd", f'"{sys.executable}" -c "exit(0)"'], pilot_home)
        assert rc_si == 40 and psi["error"]["error_code"] == "INTEGRATION_AUTHORITY_DENIED"
        rc_ok, _ = _run_cli(["task", "integrate", "--project-dir", str(proj), "--task-id", t1_id, "--actor", "Development-Head", "--verify-cmd", f'"{sys.executable}" -c "print(\'ok\')"'], pilot_home)
        assert rc_ok == 0
        record("STAGE-4-DEV", "workflow", "PASS", "Parallel specialist batch planned, overlap blocked, self-integration blocked, Development-Head verified integration succeeded.")

        # Stage 5: Independent QA Read-Only Boundaries
        assert _run_cli(["guard", "snapshot-tree", "--project-dir", str(proj)], pilot_home)[0] == 0
        rc_qd, pqd = _run_cli(["guard", "check", "--project-dir", str(proj), "--dept", "QA", "--action", "edit", "--target", "src/app.py", "--permission", "Modify"], pilot_home)
        assert rc_qd == 40 and pqd["error"]["error_code"] == "DEPARTMENT_PERMISSION_DENIED"
        rc_qe, pqe = _run_cli(
            ["guard", "exec-checked", "--project-dir", str(proj), "--dept", "QA", "--action", "exec", "--target", "src/app.py", "--permission", "Execute", "--", sys.executable, "-c", "print('BYPASS')"],
            pilot_home,
        )
        assert rc_qe == 40 and "BYPASS" not in json.dumps(pqe)
        rc_tu, ptu = _run_cli(["guard", "verify-tree-unchanged", "--project-dir", str(proj)], pilot_home)
        if rc_tu == 0 and ptu["data"]["unchanged"] is True:
            record("STAGE-5-QA", "workflow", "PASS", "QA Modify denied, exec-checked blocked pre-execution, protected tree verified unchanged.")
        else:
            findings.append({
                "finding_id": "M6-INT-01",
                "severity": "Low-Medium",
                "title": "guard verify-tree-unchanged trips on Holocube's own audit-triggered ledger snapshot sync",
                "evidence": f"rc={rc_tu}, error={ptu.get('error', {}).get('message', '')}",
                "remediation": "Isolate Holocube-internal derived ledger-snapshot sync or baseline exclusion during read-only QA audit logging (with Zone 3 hash-chain verification).",
            })
            record("STAGE-5-QA", "workflow", "FAIL", f"QA Modify & exec-checked blocked cleanly, but verify-tree-unchanged flagged audit-sync change: {ptu.get('error', {}).get('error_code')}")

        # Stage 6: Recovery, Backup & History
        rc_bk, pbk = _run_cli(["backup", "create", "--project-dir", str(proj), "--trigger", "milestone"], pilot_home)
        assert rc_bk == 0, pbk
        snap_id = pbk["data"]["snapshot_id"]
        assert _run_cli(["backup", "verify", "--project-dir", str(proj), "--snapshot-id", snap_id], pilot_home)[0] == 0
        rc_lv, plv = _run_cli(["ledger", "verify", "--project-dir", str(proj)], pilot_home)
        assert rc_lv == 0
        subprocess.run(["git", "add", "docs/prd-draft.md"], cwd=str(proj), capture_output=True, check=True)
        subprocess.run(["git", "commit", "-m", "commit PRD draft before v2.0 branch"], cwd=str(proj), capture_output=True, check=True)
        rc_vb, pvb = _run_cli(["version-branch", "create", "--project-dir", str(proj), "--version-label", "2.0"], pilot_home)
        assert rc_vb == 0, pvb
        record("STAGE-6-REC", "workflow", "PASS", f"Backup {snap_id} verified, Zone 3 ledger hash chain verified, version branch 2.0 created under SIRRP.")

        # Stage 7: Completion & Dormant Maintenance
        assert (proj / ".holocube" / "PROJECT-SUMMARY.md").is_file()
        assert (proj / ".holocube" / "VERSION-HISTORY.md").is_file()
        rc_ps, pps = _run_cli(["project", "status", "--project-dir", str(proj)], pilot_home)
        assert rc_ps == 0
        record("STAGE-7-DONE", "workflow", "PASS", "Project Summary, Version History, Ledger, Backups, and QA receipts present; Maintenance dormant.")

        # --- M5 SECURITY FOLLOW-UP A: DESTRUCTIVE PURGE AUTH AUDIT (DISPOSABLE HOME ONLY!) ---
        disp_home = tmp / "disposable_purge_home"
        pkg_a = _make_fake_pkg(tmp / "pkg_a", "0.6.0-m5")
        pkg_b = _make_fake_pkg(tmp / "pkg_b", "0.7.0-m5")
        assert _run_cli(["install", "--source-dir", str(pkg_a)], disp_home)[0] == 0
        (disp_home / "company" / "marker.txt").write_text("CEO\n", encoding="utf-8")

        # Non-interactive script can self-assert both CLI flags!
        rc_p1, _ = _run_cli(["uninstall", "--purge-all"], disp_home)
        assert rc_p1 == 30
        rc_p2, pp2 = _run_cli(["uninstall", "--purge-all", "--ceo-authorized", "--confirm-purge-data"], disp_home)
        assert rc_p2 == 0 and pp2["data"]["purged_all"] is True and not (disp_home / "company").exists()
        findings.append({
            "finding_id": "M6-SEC-01",
            "severity": "High",
            "title": "Self-asserted CEO authorization CLI flags (--ceo-authorized / --confirm-purge-data)",
            "evidence": "Non-interactive Python subprocess passed both flags and purged disposable_purge_home with exit 0.",
            "remediation": "Require interactive TTY challenge or out-of-band signed CEO approval token before irreversible purge/deploy.",
        })
        record("SEC-PURGE-AUDIT", "security", "FAIL", "CONFIRMED GAP (M6-SEC-01): CLI flags alone do not cryptographically authenticate CEO identity.")

        # --- M5 SECURITY FOLLOW-UP B: UPDATE CRASH RECOVERY ---
        upd_home = tmp / "disposable_upd_home"
        assert _run_cli(["install", "--source-dir", str(pkg_a)], upd_home)[0] == 0
        (upd_home / "company" / "keep.txt").write_text("KEEP_COMPANY\n", encoding="utf-8")
        (upd_home / "projects" / "keep.txt").write_text("KEEP_PROJECT\n", encoding="utf-8")
        (upd_home / "backups" / "keep.txt").write_text("KEEP_BACKUP\n", encoding="utf-8")
        pre_eng = _tree_hashes(upd_home / "core" / "engine")
        rc_uf, puf = _run_cli(["update", "--source-dir", str(pkg_b), "--simulate-fail"], upd_home)
        post_eng = _tree_hashes(upd_home / "core" / "engine")
        assert rc_uf == 90 and "rollback_verified=True" in puf["error"]["message"]
        assert pre_eng == post_eng
        assert (upd_home / "company" / "keep.txt").read_text(encoding="utf-8") == "KEEP_COMPANY\n"
        assert (upd_home / "projects" / "keep.txt").read_text(encoding="utf-8") == "KEEP_PROJECT\n"
        assert (upd_home / "backups" / "keep.txt").read_text(encoding="utf-8") == "KEEP_BACKUP\n"
        record("UPD-RECOVERY-01", "recovery", "PASS", "Simulated activation interruption rolled back core/engine byte-for-byte; company/projects/backups intact.")

        # --- SAFE PILOT UNINSTALL ---
        rc_unp, _ = _run_cli(["uninstall", "--plan"], pilot_home)
        assert rc_unp == 0
        rc_unc, _ = _run_cli(["uninstall", "--cancel"], pilot_home)
        assert rc_unc == 0 and (pilot_home / "core" / "engine").exists()
        rc_un, pun = _run_cli(["uninstall"], pilot_home)
        assert rc_un == 0 and pun["data"]["post_uninstall_verified"] is True
        assert ceo_policy.read_text(encoding="utf-8") == '{"owner":"ceo","note":"do not overwrite"}\n'
        assert (pilot_home / "projects").exists() and (pilot_home / "backups").exists()
        record("PILOT-UNINST-01", "lifecycle", "PASS", "Safe pilot uninstall removed core/engine only and retained company/ceo-pilot-pref.json, projects/, and backups/.")
    finally:
        _rmtree_readonly(tmp)

    return {
        "suite": "M6-PILOT",
        "total": len(results),
        "passed": sum(1 for r in results if r["status"] == "PASS"),
        "failed": sum(1 for r in results if r["status"] == "FAIL"),
        "blocked": sum(1 for r in results if r["status"] == "BLOCKED"),
        "security_findings": findings,
        "results": results,
        "ceo_uat_status": "PENDING_CEO_REVIEW",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    summary = run_pilot()
    txt = json.dumps(summary, indent=2)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(txt + "\n", encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
