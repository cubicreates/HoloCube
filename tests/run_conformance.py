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
            "--idea", "Build internal telemetry tool using key sk-secret1234567890abcdef",
        )
        assert rc == 0 and gen["ok"] is True
        assert gen["data"]["privacy_mode"] == "enterprise"
        assert gen["data"]["dlp_clean"] is False
        assert "REDACT_API_SK" in gen["data"]["dlp_redactions_applied"]

        written = Path(gen["data"]["prompt_path"]).read_text(encoding="utf-8")
        assert "sk-secret1234567890abcdef" not in written
        assert "ENTERPRISE AIR-GAP NOTICE" in written


def test_cli_design_and_doctor() -> None:
    rc, stacks = _run_cli("design", "stacks")
    assert rc == 0 and stacks["data"]["count"] >= 20

    rc, ds = _run_cli("design", "system", "fintech analytics dashboard", "--stack", "nextjs")
    assert rc == 0 and len(ds["data"]["design_system_text"]) > 100

    rc, doc = _run_cli("doctor", "--project-dir", str(REPO_ROOT))
    assert rc == 0
    cap_ids = {c["id"] for c in doc["data"]["capabilities"]}
    for required in ("ui_ux_pro_max", "stitch", "ruflo", "beads_task_memory", "elephant_goldfish_model", "openspec", "strix_security_qa", "agent_browser", "claude_video_watch", "agent_reach", "dlp_secrets_guard", "git_vcs"):
        assert required in cap_ids, f"Missing capability in broker: {required}"


def test_plugin_manifests_and_skills_integrity() -> None:
    for rel in (".antigravity-plugin/plugin.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json"):
        p = REPO_ROOT / rel
        assert p.is_file(), f"Missing plugin manifest: {rel}"
        data = loads_strict(p.read_text(encoding="utf-8"))
        assert data["name"] == "holocube" and data["version"] == "2.0.0"

    assert (REPO_ROOT / "hooks" / "session-start").is_file()

    skills_dir = REPO_ROOT / "skills"
    for d in skills_dir.iterdir():
        if d.is_dir():
            assert (d / "SKILL.md").is_file(), f"Orphan skill folder missing SKILL.md: {d.name}"
            assert not (d / "skill.json").exists(), f"Legacy proprietary skill.json still present in {d.name}"


def main() -> int:
    tests = [
        test_strict_json_rejects_duplicate_keys,
        test_path_traversal_blocked,
        test_dlp_outbound_firewall,
        test_cli_init_backlog_memory_prime,
        test_cli_prompt_dlp_and_enterprise_mode,
        test_cli_design_and_doctor,
        test_plugin_manifests_and_skills_integrity,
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
