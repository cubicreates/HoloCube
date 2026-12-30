#!/usr/bin/env python3
"""Holocube v2.0 MNC-Grade Black-Box Verification Suite.

Zero mocks, zero self-grading milestone theater. Verifies real runtime behavior:
1. Strict JSON duplicate-key rejection
2. Atomic write & path-traversal defense
3. Outbound DLP secret-redaction firewall (PEM, AWS, GitHub, API keys, URI creds)
4. Workspace init (`external` & `enterprise` modes) & compact `prime`
5. Single Beads Task DAG (dependency blocking, atomic claim, close unblocking, compact) + memory
6. Anti-slop BM25 UI/UX design engine (`design system` & `design stacks`)
7. Outbound Mega Prompt generation with live DLP redaction & enterprise air-gap flag
8. Unified One-Plugin Capability Broker (`doctor`)
9. Multi-harness plugin manifest & skill integrity (zero orphan skill.json folders)
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "core" / "tools"))

from holocube_cli.errors import HolocubeError
from holocube_cli.paths import validate_path
from holocube_cli.secrets_guard import scrub_outbound_text
from holocube_cli.strict_json import loads_strict
from holocube_cli.updater import check_for_update, format_pip_style_notice


def _run_cli(*args: str) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [sys.executable, "-m", "core.tools.holocube_cli", "--json", *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout.strip(), f"Empty stdout for {args}. stderr={proc.stderr}"
    payload = json.loads(proc.stdout)
    return proc.returncode, payload


def test_strict_json_rejects_duplicate_keys() -> None:
    try:
        loads_strict('{"a": 1, "a": 2}')
    except HolocubeError as exc:
        assert exc.error_code == "DUPLICATE_JSON_KEY"
        return
    raise AssertionError("Duplicate JSON key was not rejected")


def test_path_traversal_blocked() -> None:
    with tempfile.TemporaryDirectory(prefix="hc_path_") as td:
        root = Path(td).resolve()
        try:
            validate_path(root / ".." / "escape.txt", [root])
        except HolocubeError:
            return
        raise AssertionError("Path traversal outside workspace root was not blocked")


def test_dlp_outbound_firewall() -> None:
    raw = (
        "aws_key=AKIAIOSFODNN7EXAMPLE\n"
        "gh=ghp_1234567890abcdefghij1234567890\n"
        "openai=sk-proj_1234567890abcdefghijklmnop\n"
        "db=postgres://admin:supersecretpass@db.internal:5432/prod\n"
        '{"api_key": "live-secret-999"}\n'
        "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA\n-----END RSA PRIVATE KEY-----\n"
    )
    scrubbed, rules = scrub_outbound_text(raw)
    for leaked in ("AKIAIOSFODNN7EXAMPLE", "ghp_1234567890", "sk-proj_1234567890", "supersecretpass", "live-secret-999", "MIIEowIBAAKCAQEA"):
        assert leaked not in scrubbed, f"Secret leaked through DLP firewall: {leaked}"
    assert "REDACT_PEM_PRIVATE_KEY" in rules
    assert "REDACT_AWS_KEY" in rules
    assert "REDACT_URI_PASSWORD" in rules


def test_cli_init_backlog_memory_prime() -> None:
    with tempfile.TemporaryDirectory(prefix="hc_proj_") as td:
        rc, init_out = _run_cli("init", "--project-dir", td, "--name", "Tesla Test App", "--mode", "external")
        assert rc == 0 and init_out["ok"] is True
        assert init_out["data"]["project"]["mode"] == "external"
        assert init_out["data"]["front_foot_pinned"] is True
        assert not (Path(td) / "AGENTS.md").exists(), "Holocube must not drop AGENTS.md into repo root"
        agents_text = (Path(td) / ".holocube" / "AGENTS.md").read_text(encoding="utf-8")
        assert "HOLOCUBE_FRONT_FOOT_START" in agents_text and "using-holocube" in agents_text

        # Create root task + dependent task
        rc, t1 = _run_cli("backlog", "create", "--project-dir", td, "--title", "Build API", "--priority", "1")
        assert rc == 0
        t1_id = t1["data"]["task_id"]

        rc, t2 = _run_cli(
            "backlog", "create", "--project-dir", td, "--title", "Build UI", "--depends-on", t1_id, "--priority", "2"
        )
        assert rc == 0
        t2_id = t2["data"]["task_id"]

        # Only t1 should be ready
        rc, rdy = _run_cli("backlog", "ready", "--project-dir", td)
        assert rc == 0
        ready_ids = [t["task_id"] for t in rdy["data"]["ready_tasks"]]
        assert ready_ids == [t1_id], f"Expected only {t1_id} ready, got {ready_ids}"

        # Claim & close t1 -> t2 unblocks
        rc, clm = _run_cli("backlog", "claim", "--project-dir", td, "--task-id", t1_id, "--owner", "worker-1")
        assert rc == 0 and clm["data"]["owner"] == "worker-1"

        rc, cls = _run_cli("backlog", "close", "--project-dir", td, "--task-id", t1_id, "--summary", "Done")
        assert rc == 0

        rc, rdy2 = _run_cli("backlog", "ready", "--project-dir", td)
        assert rc == 0
        assert [t["task_id"] for t in rdy2["data"]["ready_tasks"]] == [t2_id]

        # Durable memory + prime
        rc, rem = _run_cli("remember", "--project-dir", td, "--key", "auth-model", "--note", "Use short-lived JWTs")
        assert rc == 0
        rc, rec = _run_cli("recall", "--project-dir", td, "--key", "auth-model")
        assert rc == 0 and rec["data"]["facts"][0]["key"] == "auth-model"

        rc, prm = _run_cli("prime", "--project-dir", td)
        assert rc == 0 and prm["data"]["project"]["project_slug"] == "tesla-test-app"


def test_cli_prompt_dlp_and_enterprise_mode() -> None:
    with tempfile.TemporaryDirectory(prefix="hc_pr_") as td:
        rc, _ = _run_cli("init", "--project-dir", td, "--name", "Corp Internal", "--mode", "enterprise")
        assert rc == 0

        rc, gen = _run_cli(
            "prompt", "generate",
            "--project-dir", td,
            "--dept", "planning",
            "--no-copy",
            "--idea", "Build internal telemetry tool using key sk-secret1234567890abcdef",
        )
        assert rc == 0 and gen["ok"] is True
        assert gen["data"]["prompt_file_uri"].startswith("file:///")
        assert gen["data"]["copied_to_clipboard"] is False
        assert gen["data"]["privacy_mode"] == "enterprise"
        assert gen["data"]["dlp_clean"] is False
        assert "REDACT_API_SK" in gen["data"]["dlp_redactions_applied"]

        written = Path(gen["data"]["prompt_path"]).read_text(encoding="utf-8")
        assert "sk-secret1234567890abcdef" not in written
        assert "ENTERPRISE AIR-GAP NOTICE" in written
        assert "ISO/IEC/IEEE 29148" in written
        assert "HOLOCUBE PLANNING HANDOVER — PRD" in written

        # Create visible holocube/PRD.md and verify Resourcing auto-attaches it and includes MNC Bargaining + TELOS + FMEA
        prd_path = Path(td) / "holocube" / "PRD.md"
        prd_path.write_text("# PRD\nBuild an artificial sun.\n", encoding="utf-8")
        rc, res_gen = _run_cli("prompt", "generate", "--project-dir", td, "--dept", "resourcing", "--no-copy")
        assert rc == 0 and "holocube/PRD.md" in res_gen["data"]["attachments"]
        res_text = Path(res_gen["data"]["prompt_path"]).read_text(encoding="utf-8")
        assert "MNC Bargaining Rule" in res_text
        assert "TELOS Feasibility" in res_text
        assert "FMEA Risk Register" in res_text
        assert "```" not in res_text, "Resourcing prompt must not contain nested triple-backtick fences"

        # Verify Stitch fallback prompt generates cleanly
        rc, st_gen = _run_cli("prompt", "generate", "--project-dir", td, "--dept", "stitch", "--no-copy", "--idea", "Clean dark telemetry UI")
        assert rc == 0 and st_gen["data"]["dlp_clean"] is True
        st_text = Path(st_gen["data"]["prompt_path"]).read_text(encoding="utf-8")
        assert "Zero Generic AI Slop" in st_text


def test_cli_design_and_doctor() -> None:
    rc, stacks = _run_cli("design", "stacks")
    assert rc == 0 and stacks["data"]["count"] >= 20

    rc, ds = _run_cli("design", "system", "fintech analytics dashboard", "--stack", "nextjs")
    assert rc == 0 and len(ds["data"]["design_system_text"]) > 100

    rc, doc = _run_cli("doctor", "--project-dir", str(REPO_ROOT))
    assert rc == 0
    cap_ids = {c["id"] for c in doc["data"]["capabilities"]}
    for required in ("ui_ux_pro_max", "stitch", "ruflo", "beads_task_memory", "elephant_goldfish_model", "openspec", "strix_security_qa", "agent_browser", "claude_video_watch", "agent_reach", "graphify_knowledge_graph", "context7_live_docs", "dlp_secrets_guard", "git_vcs"):
        assert required in cap_ids, f"Missing capability in broker: {required}"


def test_plugin_manifests_and_skills_integrity() -> None:
    for rel in (".antigravity-plugin/plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
        p = REPO_ROOT / rel
        assert p.is_file(), f"Missing plugin manifest: {rel}"
        data = loads_strict(p.read_text(encoding="utf-8"))
        assert data["name"] == "holocube" and data["version"] == "1.3.27.12.26"

    assert (REPO_ROOT / "hooks.json").is_file(), "Missing root hooks.json for Antigravity"
    assert (REPO_ROOT / "rules" / "AGENTS.md").is_file(), "Missing plugin rules/AGENTS.md front-foot priority rule"
    assert (REPO_ROOT / "mcp_config.json").is_file(), "Missing root mcp_config.json for bundled Context7 MCP"
    mcp_cfg = loads_strict((REPO_ROOT / "mcp_config.json").read_text(encoding="utf-8"))
    assert "context7" in mcp_cfg.get("mcpServers", {}), "context7 MCP server missing from mcp_config.json"
    assert (REPO_ROOT / "hooks" / "session-start").is_file()

    skills_dir = REPO_ROOT / "skills"
    found_skills: set[str] = set()
    for d in skills_dir.iterdir():
        if d.is_dir():
            skill_md = d / "SKILL.md"
            assert skill_md.is_file(), f"Orphan skill folder missing SKILL.md: {d.name}"
            assert not (d / "skill.json").exists(), f"Legacy proprietary skill.json still present in {d.name}"
            text = skill_md.read_text(encoding="utf-8")
            assert text.startswith("---\nname:"), f"Missing YAML frontmatter in {d.name}/SKILL.md"
            found_skills.add(d.name)

    required_departments = {
        "using-holocube",
        "holocube-planning-handover",
        "holocube-resourcing",
        "holocube-design-spec",
        "holocube-dev-implement",
        "holocube-qa-verify",
        "holocube-deploy",
        "holocube-maintenance",
        "holocube-override",
        "holocube-openspec",
        "holocube-graph",
        "holocube-docs",
        "holocube-watch",
    }
    missing = required_departments - found_skills
    assert not missing, f"Missing required department skills: {sorted(missing)}"
    assert "holocube-hive" not in found_skills, "Stale holocube-hive skill should be removed"


def test_end_to_end_mnc_sdlc_flow() -> None:
    """Dogfood the full MNC SDLC flow: Init -> Planning -> PRD -> Resourcing -> SRS -> Design -> Stitch -> Backlog -> Compact -> Prime."""
    with tempfile.TemporaryDirectory(prefix="hc_e2e_") as td:
        p = Path(td)
        rc, _ = _run_cli("init", "--project-dir", td, "--name", "SpaceX Music Player", "--mode", "external")
        assert rc == 0

        # 1. Planning Mega Prompt (with an accidental secret to verify DLP firewall)
        rc, pl = _run_cli(
            "prompt", "generate", "--project-dir", td, "--dept", "planning", "--no-copy",
            "--idea", "Offline hi-fi music player (test token ghp_1234567890abcdefghij1234567890)",
        )
        assert rc == 0 and "REDACT_GH_TOKEN" in pl["data"]["dlp_redactions_applied"]
        assert "ghp_1234567890" not in Path(pl["data"]["prompt_path"]).read_text(encoding="utf-8")

        # Verify "Hey, where were we?" remembers Planning prompt before PRD.md exists
        rc, prm_wait = _run_cli("prime", "--project-dir", td)
        assert rc == 0 and prm_wait["data"]["resume_state"]["stage"] == "AWAITING_PLANNING_HANDOVER"
        assert len(prm_wait["data"]["resume_state"]["prompts_generated"]) == 1

        # 2. Simulate user pasting Planning handover -> visible holocube/PRD.md saved
        (p / "holocube" / "PRD.md").write_text("# HOLOCUBE PLANNING HANDOVER — PRD\nFR-01: Play FLAC\n", encoding="utf-8")

        # 3. Resourcing Mega Prompt auto-attaches visible holocube/PRD.md
        rc, rs = _run_cli("prompt", "generate", "--project-dir", td, "--dept", "resourcing", "--no-copy")
        assert rc == 0 and "holocube/PRD.md" in rs["data"]["attachments"]

        # Verify "Hey, where were we?" remembers Resourcing prompt + PRD.md attachment before SRS.md exists
        rc, prm_res = _run_cli("prime", "--project-dir", td)
        assert rc == 0 and prm_res["data"]["resume_state"]["stage"] == "AWAITING_RESOURCING_HANDOVER"
        assert len(prm_res["data"]["resume_state"]["prompts_generated"]) == 2

        # 4. Simulate user pasting Resourcing handover -> visible holocube/SRS.md saved + classification locked
        (p / "holocube" / "SRS.md").write_text("# SRS\nAC-01: Audio output verified on real device\n", encoding="utf-8")
        rc, _ = _run_cli("init", "--project-dir", td, "--name", "SpaceX Music Player", "--classification", "Medium")
        assert rc == 0

        # 5. Design BM25 -> Stitch fallback prompt
        rc, ds = _run_cli("design", "system", "minimalist dark audio studio player", "--stack", "flutter")
        assert rc == 0 and len(ds["data"]["design_system_text"]) > 100
        rc, st = _run_cli("prompt", "generate", "--project-dir", td, "--dept", "stitch", "--no-copy", "--idea", "Audio player screens")
        assert rc == 0 and st["data"]["dlp_clean"] is True

        # 6. Coding Beads DAG -> claim -> close -> compact -> prime
        rc, b1 = _run_cli("backlog", "create", "--project-dir", td, "--title", "Audio engine", "--priority", "0")
        assert rc == 0
        b1_id = b1["data"]["task_id"]
        rc, _ = _run_cli("backlog", "claim", "--project-dir", td, "--task-id", b1_id, "--owner", "ruflo-bee-1")
        assert rc == 0
        rc, _ = _run_cli("backlog", "close", "--project-dir", td, "--task-id", b1_id, "--summary", "TDD + Code Goldfish PASS")
        assert rc == 0
        rc, cmp = _run_cli("backlog", "compact", "--project-dir", td)
        assert rc == 0 and cmp["data"]["compacted_this_run"] == 1

        # 7. Prime sees PRD.md, SRS.md, and Graphify report when present
        (p / "graphify-out").mkdir(parents=True, exist_ok=True)
        (p / "graphify-out" / "graph.json").write_text('{"nodes": [], "links": []}', encoding="utf-8")
        (p / "graphify-out" / "GRAPH_REPORT.md").write_text("# Graph Report\n", encoding="utf-8")
        rc, prm = _run_cli("prime", "--project-dir", td)
        assert rc == 0
        assert "PRD.md" in prm["data"]["docs_present"]
        assert "SRS.md" in prm["data"]["docs_present"]
        assert prm["data"]["graph_available"] is True
        assert prm["data"]["graph_report_path"].endswith("GRAPH_REPORT.md")


def test_external_customer_repo_wrapper_execution() -> None:
    """Prove the bundled OS wrapper runs cleanly from an external customer repo with NO `core/` folder."""
    wrapper = REPO_ROOT / "core" / "tools" / "wrappers" / ("holocube.cmd" if sys.platform == "win32" else "holocube")
    assert wrapper.is_file(), f"Missing CLI wrapper: {wrapper}"
    with tempfile.TemporaryDirectory(prefix="hc_ext_customer_") as td:
        for args in (
            ("--json", "init", "--project-dir", ".", "--name", "ExternalApp", "--mode", "external"),
            ("--json", "prompt", "generate", "--project-dir", ".", "--dept", "planning", "--no-copy", "--idea", "Music app"),
            ("--json", "doctor", "--project-dir", "."),
        ):
            proc = subprocess.run(
                [str(wrapper), *args],
                cwd=td,
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0, f"Wrapper failed in external repo for {args}: stderr={proc.stderr} stdout={proc.stdout}"
            payload = json.loads(proc.stdout)
            assert payload["ok"] is True


def test_updater_airgap_and_dry_run() -> None:
    res = check_for_update(enterprise_airgap=True)
    assert res["status"] == "SKIPPED_ENTERPRISE_AIRGAP"
    assert res["current_version"] == "1.3.27.12.26"
    assert res["update_available"] is False
    assert format_pip_style_notice(res) is None

    notice = format_pip_style_notice(
        {"version_mismatch": True, "current_version": "1.3.27.12.26", "latest_version": "1.4.0.0.0"}
    )
    assert notice is not None and "[notice] A new release of holocube is available: 1.3.27.12.26 -> 1.4.0.0.0" in notice
    assert "holocube update --apply" in notice

    rc, dry = _run_cli("update", "--apply", "--dry-run")
    assert rc == 0 and dry["ok"] is True
    assert dry["data"]["current_version"] == "1.3.27.12.26"
    assert dry["data"]["executed"] is False


def test_hidden_folder_and_git_exclude() -> None:
    """Verify hidden `.holocube/` (OS-hidden + .git/info/exclude) AND visible `holocube/` (auto-.gitignored)."""
    with tempfile.TemporaryDirectory(prefix="hc_hidden_") as td:
        subprocess.run(["git", "init", "-q"], cwd=td, check=True)
        rc, init_out = _run_cli("init", "--project-dir", td, "--name", "CleanRepo", "--mode", "external")
        assert rc == 0 and init_out["ok"] is True
        assert init_out["data"]["git_excluded"] is True
        assert init_out["data"]["docs_gitignored"] is True
        assert (Path(td) / "holocube").is_dir(), "Visible holocube/ docs folder was not created"
        gi_text = (Path(td) / ".gitignore").read_text(encoding="utf-8")
        assert "holocube/" in gi_text

        # Drop a visible PRD.md and verify git ignores BOTH `.holocube/` and `holocube/PRD.md`
        (Path(td) / "holocube" / "PRD.md").write_text("# PRD\n", encoding="utf-8")
        if sys.platform == "win32":
            import ctypes
            attrs = ctypes.windll.kernel32.GetFileAttributesW(str(Path(td) / ".holocube"))
            assert attrs != -1 and (attrs & 0x02), "Expected FILE_ATTRIBUTE_HIDDEN on .holocube on Windows"
            vis_attrs = ctypes.windll.kernel32.GetFileAttributesW(str(Path(td) / "holocube"))
            assert vis_attrs != -1 and not (vis_attrs & 0x02), "Visible holocube/ folder must NOT be OS-hidden"

        st = subprocess.run(["git", "status", "--short"], cwd=td, capture_output=True, text=True, check=True)
        assert not (Path(td) / "AGENTS.md").exists(), "AGENTS.md must live strictly inside .holocube/"
        assert (Path(td) / ".holocube" / "AGENTS.md").is_file()
        assert ".holocube" not in st.stdout, f".holocube leaked into git status: {st.stdout}"
        assert "holocube/PRD.md" not in st.stdout, f"Visible holocube/ leaked into git status: {st.stdout}"


def main() -> int:
    tests = [
        test_strict_json_rejects_duplicate_keys,
        test_path_traversal_blocked,
        test_dlp_outbound_firewall,
        test_cli_init_backlog_memory_prime,
        test_cli_prompt_dlp_and_enterprise_mode,
        test_cli_design_and_doctor,
        test_plugin_manifests_and_skills_integrity,
        test_end_to_end_mnc_sdlc_flow,
        test_external_customer_repo_wrapper_execution,
        test_updater_airgap_and_dry_run,
        test_hidden_folder_and_git_exclude,
    ]
    passed = 0
    for fn in tests:
        fn()
        passed += 1
        print(f"  [PASS] {fn.__name__}")
    print(f"\nALL {passed}/{len(tests)} MNC CONFORMANCE CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
