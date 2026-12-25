"""Holocube M12 Conformance Suite (v1.0.25.12.26):
Rich External Mega Prompts + Inbound Parser, Stack Strix Playbooks, Optional Tool Probes,
Zero-Dep CEO Dashboard, and Full Clean Install Lifecycle from `holocube-1.0.25.12.26.zip`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
EXPECTED_VERSION = "1.0.25.12.26"


def _run_cli(args: list[str], *, hc_home: Path | None = None) -> tuple[int, dict[str, Any]]:
    cmd = [sys.executable, "-m", "core.tools.holocube_cli"]
    if hc_home is not None:
        cmd.extend(["--holocube-home", str(hc_home)])
    cmd.extend(["--json", *args])
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(cmd, cwd=str(REPO_ROOT), capture_output=True, text=True, env=env, check=False)
    try:
        payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
    except Exception:
        payload = {"raw_stdout": proc.stdout, "raw_stderr": proc.stderr}
    return proc.returncode, payload


def test_m12_version_assets_01() -> dict[str, Any]:
    ver = json.loads((REPO_ROOT / "core/version.json").read_text(encoding="utf-8"))
    assert ver["engine_version"] == EXPECTED_VERSION, f"Expected {EXPECTED_VERSION}, got {ver}"

    for rel in (
        ".antigravity-plugin/plugin.json",
        ".claude-plugin/plugin.json",
        ".codex-plugin/plugin.json",
    ):
        doc = json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))
        assert doc["version"] == EXPECTED_VERSION, f"{rel} version mismatch: {doc}"

    for rel in (
        "core/templates/mega-prompts/planning.md",
        "core/templates/mega-prompts/resourcing.md",
        "core/templates/mega-prompts/marketing.md",
        "core/templates/mega-prompts/mediator.md",
        "resources/security-playbooks/stacks/nextjs_react.md",
        "resources/security-playbooks/stacks/fastapi_django.md",
        "resources/security-playbooks/stacks/supabase_firebase.md",
        "resources/security-playbooks/stacks/llm_agentic.md",
    ):
        fp = REPO_ROOT / rel
        assert fp.is_file() and fp.stat().st_size > 150, f"Missing/empty M12 asset: {rel}"

    rc, env_pl = _run_cli(["env"])
    assert rc == 0, f"env failed: {env_pl}"
    opt = env_pl["data"].get("optional_plugins", {})
    for k in ("agent_reach", "agent_browser", "docker", "uv"):
        assert k in opt and isinstance(opt[k].get("installed"), bool), f"Missing optional probe {k}: {opt}"

    return {"version": EXPECTED_VERSION, "optional_probes": sorted(opt.keys())}


def test_m12_megaprompt_inbound_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home_mp"
    proj = tmp / "proj_mp"
    proj.mkdir(parents=True)
    rc, pl = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "MegaDemo", "--classification", "Medium"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pl}"
    project_id = pl["data"]["project_id"]
    version_id = pl["data"]["version_id"]

    ho_input = tmp / "ho_in.json"
    ho_input.write_text(
        json.dumps(
            {
                "handover_id": "HO-PLAN-001",
                "project_id": project_id,
                "version_id": version_id,
                "sender_department": "Holocube-HQ",
                "recipient_department": "Planning",
                "workflow_stage": "idea_discovery",
                "previous_handovers": [],
                "completed_work": ["CEO submitted initial SaaS invoice tracker idea."],
                "decisions_made": ["Target solo freelancers first."],
                "open_questions": ["Should recurring invoices be in v1?"],
                "known_risks_and_blockers": ["Scope creep on tax localization."],
                "evidence_refs": [],
                "permission_and_scope_requirements": {"required_permissions": ["Read", "Analyse"], "scope": "PROJECT", "approval_mode_required": "Standard"},
                "required_outputs": ["PRD", "Non-goals list", "WHEN/THEN user flows"],
                "expected_next_action": "Run external Planning session and return fenced holocube-envelope PRD.",
                "recommended_attachments": [],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    rc, cr = _run_cli(["handover", "create", "--project-dir", str(proj), "--input", str(ho_input)], hc_home=hc_home)
    assert rc == 0, f"handover create failed: {cr}"

    rc, mp = _run_cli(["handover", "mega-prompt", "--project-dir", str(proj), "--handover-id", "HO-PLAN-001"], hc_home=hc_home)
    assert rc == 0 and mp["data"]["rubric_included"] is True, f"mega-prompt failed: {mp}"
    mp_text = Path(mp["data"]["mega_prompt_path"]).read_text(encoding="utf-8")
    assert "Head of Planning" in mp_text and "Mandatory Return Envelope Instructions" in mp_text

    # Simulate external chatbot reply containing a fenced holocube-envelope JSON block
    reply_md = tmp / "external_reply.md"
    inbound_env = {
        "protocol": "holocube_envelope_v1",
        "schema_version": "1.0",
        "envelope_kind": "inbound_handover",
        "handover_id": "HO-PLAN-001",
        "handover_type": "planning_to_hq",
        "project_id": project_id,
        "project_slug": "megademo",
        "version_id": version_id,
        "version_label": "v1",
        "project_classification": "Medium",
        "sender_department": "Planning",
        "recipient_department": "Holocube-HQ",
        "part": 1,
        "total_parts": 1,
        "completeness_status": "complete",
        "attachment_attestations": [],
        "decisions_count": 1,
        "open_questions_blocking": False,
    }
    reply_md.write_text(
        f"# Planning PRD\n\nHere is the agreed PRD.\n\n```holocube-envelope\n{json.dumps(inbound_env, indent=2)}\n```\n",
        encoding="utf-8",
    )
    rc, parsed = _run_cli(["handover", "parse-inbound", "--project-dir", str(proj), "--reply-file", str(reply_md)], hc_home=hc_home)
    assert rc == 0 and parsed["data"]["handover_id"] == "HO-PLAN-001", f"parse-inbound failed: {parsed}"
    assert Path(parsed["data"]["saved_envelope_path"]).is_file()

    # Cross-project reply must be rejected (exit 20)
    bad_env = dict(inbound_env, project_id="proj-foreign-999")
    bad_md = tmp / "bad_reply.md"
    bad_md.write_text(f"```holocube-envelope\n{json.dumps(bad_env)}\n```\n", encoding="utf-8")
    rc, bad_res = _run_cli(["handover", "parse-inbound", "--project-dir", str(proj), "--reply-file", str(bad_md)], hc_home=hc_home)
    assert rc == 20 and bad_res.get("error", {}).get("error_code") == "CROSS_PROJECT_INBOUND_DENIED", f"Expected cross-project block: {rc} {bad_res}"

    return {"rubric_included": True, "inbound_parsed": True}


def test_m12_dashboard_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home_dash"
    proj = tmp / "proj_dash"
    proj.mkdir(parents=True)
    rc, pl = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "DashDemo", "--classification", "Mini"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pl}"

    # Add a backlog item + memory containing HTML characters to verify XSS escaping
    rc, _ = _run_cli(["backlog", "create", "--project-dir", str(proj), "--title", "Ship <script>alert(1)</script> safe UI"], hc_home=hc_home)
    assert rc == 0
    rc, _ = _run_cli(["remember", "--project-dir", str(proj), "--key", "ui-stack", "--note", "Use Next.js + Tailwind"], hc_home=hc_home)
    assert rc == 0

    out_html = tmp / "cockpit.html"
    rc, exp = _run_cli(["dashboard", "export", "--project-dir", str(proj), "--output", str(out_html)], hc_home=hc_home)
    assert rc == 0 and exp["data"]["exported"] is True, f"dashboard export failed: {exp}"
    content = out_html.read_text(encoding="utf-8")
    assert "Holocube CEO Cockpit" in content and "ui-stack" in content
    assert "<script>alert(1)</script>" not in content and "&lt;script&gt;alert(1)&lt;/script&gt;" in content

    # Non-loopback serve must be denied fail-closed (exit 40)
    rc, bad_srv = _run_cli(["dashboard", "serve", "--project-dir", str(proj), "--host", "0.0.0.0", "--port", "8765"], hc_home=hc_home)
    assert rc == 40 and bad_srv.get("error", {}).get("error_code") == "DASHBOARD_NON_LOOPBACK_DENIED", f"Expected loopback guard: {rc} {bad_srv}"

    return {"exported_bytes": exp["data"]["bytes"], "xss_escaped": True, "loopback_enforced": True}


def test_m12_release_install_e2e_01(tmp: Path) -> dict[str, Any]:
    out_dir = tmp / "dist_1025"
    rc, bld = _run_cli(["release", "build", "--output-dir", str(out_dir)])
    assert rc == 0, f"release build failed: {bld}"
    arch = bld["data"]["archive_path"]
    assert f"holocube-{EXPECTED_VERSION}.zip" in arch, f"Unexpected archive name: {arch}"

    rc, ver = _run_cli(["release", "verify", "--archive", arch, "--manifest", bld["data"]["manifest_path"], "--sums", bld["data"]["sha256sums_path"]])
    assert rc == 0 and ver["data"]["verified"] is True, f"release verify failed: {ver}"

    # Clean install from the built ZIP -> diag -> uninstall
    hc_home = tmp / "clean_install_home"
    rc, inst = _run_cli(["install", "--source-dir", arch], hc_home=hc_home)
    assert rc == 0 and inst["data"]["engine_version"] == EXPECTED_VERSION, f"install failed: {inst}"

    rc, dg = _run_cli(["diag"], hc_home=hc_home)
    assert rc == 0 and dg["data"]["overall_status"] == "Healthy", f"diag failed: {dg}"

    rc, un = _run_cli(["uninstall"], hc_home=hc_home)
    assert rc == 0, f"uninstall failed: {un}"

    return {
        "archive": Path(arch).name,
        "member_count": ver["data"]["member_count"],
        "archive_sha256": ver["data"]["archive_sha256"],
        "install_diag_uninstall": "PASS",
    }


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="hc_m12_") as td:
        tmp = Path(td)
        tests = [
            ("M12-VERSION-ASSETS-01", lambda: test_m12_version_assets_01()),
            ("M12-MEGAPROMPT-INBOUND-01", lambda: test_m12_megaprompt_inbound_01(tmp)),
            ("M12-DASHBOARD-01", lambda: test_m12_dashboard_01(tmp)),
            ("M12-RELEASE-INSTALL-E2E-01", lambda: test_m12_release_install_e2e_01(tmp)),
        ]
        results = []
        failed = 0
        for tid, fn in tests:
            try:
                detail = fn()
                results.append({"test_id": tid, "status": "PASS", "detail": detail})
                print(f"[PASS] {tid}")
            except Exception as exc:
                failed += 1
                results.append({"test_id": tid, "status": "FAIL", "error": str(exc)})
                print(f"[FAIL] {tid}: {exc}")
        print(json.dumps({"suite": "M12", "version": EXPECTED_VERSION, "total": len(tests), "passed": len(tests) - failed, "failed": failed, "results": results}, indent=2))
        return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
