"""Holocube M11 Conformance Suite: Multi-Harness Plugin, Elephant-Goldfish Assets, Zero-Dep UI/UX Engine & Task/Memory CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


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


def test_m11_plugin_01() -> dict[str, Any]:
    required_json = [
        ".antigravity-plugin/plugin.json",
        ".claude-plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        ".codex-plugin/plugin.json",
        "hooks/hooks.json",
    ]
    for rel in required_json:
        fp = REPO_ROOT / rel
        assert fp.is_file(), f"Missing plugin manifest: {rel}"
        parsed = json.loads(fp.read_text(encoding="utf-8"))
        assert isinstance(parsed, dict) and parsed, f"Empty/invalid JSON: {rel}"

    required_files = [
        "hooks/run-hook.cmd",
        "hooks/session-start",
        "skills/using-holocube/SKILL.md",
        "skills/holocube-design-spec/SKILL.md",
        "skills/holocube-dev-implement/SKILL.md",
        "skills/holocube-qa-verify/SKILL.md",
        "skills/holocube-openspec/SKILL.md",
        "skills/holocube-planning-handover/SKILL.md",
        "agents/zoom_out.md",
        "agents/inventive_catalyst.md",
        "agents/comprehension.md",
        "agents/design_critic.md",
        "agents/structural.md",
        "agents/implementation_readiness.md",
        "agents/codebase_details.md",
        "agents/code_goldfish_reviewer.md",
        "agents/qa_counterevidence_judge.md",
        "resources/standards/design-review-standard.md",
        "resources/standards/implementation-readiness-standard.md",
        "resources/standards/code-goldfish-standard.md",
        "resources/security-playbooks/access_control_auth.md",
        "resources/security-playbooks/injection_server_side.md",
        "resources/security-playbooks/client_business_logic.md",
        "resources/security-playbooks/counterevidence.md",
    ]
    for rel in required_files:
        fp = REPO_ROOT / rel
        assert fp.is_file() and fp.stat().st_size > 100, f"Missing or empty asset: {rel}"

    return {"manifests_verified": len(required_json), "assets_verified": len(required_files)}


def test_m11_design_01() -> dict[str, Any]:
    rc, pl = _run_cli(["design", "stacks"])
    assert rc == 0, f"design stacks failed: {pl}"
    stacks_count = pl["data"]["count"]
    assert stacks_count >= 20, f"Expected >=20 UI stacks, got {pl['data']}"

    rc, pl = _run_cli(["design", "system", "fintech SaaS dashboard", "--project-name", "LedgerFlow", "--stack", "nextjs"])
    assert rc == 0, f"design system failed: {pl}"
    assert len(pl["data"]["design_system_text"]) > 200, "Design system output unexpectedly short"
    assert pl["data"]["stack"] == "nextjs" and pl["data"]["stack_guidance"] is not None

    # Invalid stack must fail closed with EXIT_VALIDATION_FAILED (10)
    rc, pl = _run_cli(["design", "system", "fintech SaaS", "--stack", "nonexistent-stack"])
    assert rc == 10 and pl.get("error", {}).get("error_code") == "UNSUPPORTED_DESIGN_STACK", f"Unexpected error: {rc} {pl}"

    return {"stacks_count": stacks_count, "nextjs_design_generated": True}


def test_m11_task_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home"
    proj = tmp / "proj_tasks"
    proj.mkdir(parents=True)
    rc, pl = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "TaskDemo", "--classification", "Mini"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pl}"

    # Create T1 (P0) and T2 (P1) blocked by T1
    rc, p1 = _run_cli(["backlog", "create", "--project-dir", str(proj), "--title", "Design schema", "--priority", "0"], hc_home=hc_home)
    assert rc == 0, f"backlog create T1 failed: {p1}"
    t1 = p1["data"]["task_id"]

    rc, p2 = _run_cli(["backlog", "create", "--project-dir", str(proj), "--title", "Implement API", "--priority", "1", "--blocked-by", t1], hc_home=hc_home)
    assert rc == 0, f"backlog create T2 failed: {p2}"
    t2 = p2["data"]["task_id"]

    # Subtask under T1
    rc, p1a = _run_cli(["backlog", "create", "--project-dir", str(proj), "--title", "Validate JSON vectors", "--parent-id", t1], hc_home=hc_home)
    assert rc == 0 and p1a["data"]["task_id"] == f"{t1}.1", f"subtask failed: {p1a}"

    # Cycle detection: T1 blocked by T2 must fail with EXIT_CONFLICT_OR_DIVERGENCE (20)
    rc, cyc = _run_cli(["backlog", "dep", "--project-dir", str(proj), "--blocked", t1, "--blocker", t2], hc_home=hc_home)
    assert rc == 20 and cyc.get("error", {}).get("error_code") == "TASK_DEPENDENCY_CYCLE", f"Expected cycle block, got {rc} {cyc}"

    # Ready queue must contain T1 and T1.1, NOT T2
    rc, rdy = _run_cli(["backlog", "ready", "--project-dir", str(proj)], hc_home=hc_home)
    assert rc == 0
    ready_ids = [t["task_id"] for t in rdy["data"]["ready_tasks"]]
    assert t1 in ready_ids and t2 not in ready_ids, f"Unexpected ready queue: {ready_ids}"

    # Claiming blocked T2 must fail
    rc, blk = _run_cli(["backlog", "claim", "--project-dir", str(proj), "--task-id", t2, "--owner", "Development"], hc_home=hc_home)
    assert rc == 30 and blk.get("error", {}).get("error_code") == "TASK_BLOCKED_BY_DEPENDENCIES"

    # Claim T1, double-claim must fail with EXIT_CONFLICT_OR_DIVERGENCE (20)
    rc, clm = _run_cli(["backlog", "claim", "--project-dir", str(proj), "--task-id", t1, "--owner", "Development"], hc_home=hc_home)
    assert rc == 0 and clm["data"]["status"] == "IN_PROGRESS"
    rc, dbl = _run_cli(["backlog", "claim", "--project-dir", str(proj), "--task-id", t1, "--owner", "QA"], hc_home=hc_home)
    assert rc == 20 and dbl.get("error", {}).get("error_code") == "TASK_ALREADY_CLAIMED_OR_CLOSED"

    # Close T1 -> T2 becomes newly unblocked
    rc, cls = _run_cli(["backlog", "close", "--project-dir", str(proj), "--task-id", t1, "--note", "Schema locked"], hc_home=hc_home)
    assert rc == 0 and t2 in cls["data"]["newly_unblocked"]

    # Close T2 and T1.1, then compact
    for tid in (t2, f"{t1}.1"):
        rc, _ = _run_cli(["backlog", "close", "--project-dir", str(proj), "--task-id", tid], hc_home=hc_home)
        assert rc == 0
    rc, cmp = _run_cli(["backlog", "compact", "--project-dir", str(proj)], hc_home=hc_home)
    assert rc == 0 and cmp["data"]["compacted_this_run"] == 3 and cmp["data"]["remaining_active_tasks"] == 0

    return {"t1": t1, "t2": t2, "compacted": cmp["data"]["compacted_this_run"]}


def test_m11_mem_prime_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home_mem"
    proj = tmp / "proj_mem"
    proj.mkdir(parents=True)
    rc, pl = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "PrimeDemo", "--classification", "Medium"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pl}"

    # Create OpenSpec change dir
    (proj / ".holocube" / "changes" / "add-auth").mkdir(parents=True, exist_ok=True)

    # Remember & recall
    rc, rem = _run_cli(["remember", "--project-dir", str(proj), "--key", "auth-cookie", "--note", "Always set HttpOnly and SameSite=Lax"], hc_home=hc_home)
    assert rc == 0, f"remember failed: {rem}"

    rc, rec = _run_cli(["recall", "--project-dir", str(proj), "--key", "auth-cookie"], hc_home=hc_home)
    assert rc == 0 and rec["data"]["count"] == 1

    rc, prm = _run_cli(["prime", "--project-dir", str(proj)], hc_home=hc_home)
    assert rc == 0, f"prime failed: {prm}"
    data = prm["data"]
    assert "add-auth" in data["active_openspec_changes"]
    assert any(f["key"] == "auth-cookie" for f in data["durable_memories"])
    assert "D-07" in data["sidebar_token_rule"]

    return {"openspec_changes": data["active_openspec_changes"], "memories": len(data["durable_memories"])}


def test_m11_release_01(tmp: Path) -> dict[str, Any]:
    out_dir = tmp / "m11_release"
    rc, bld = _run_cli(["release", "build", "--output-dir", str(out_dir)])
    assert rc == 0, f"release build failed: {bld}"
    arch = bld["data"]["archive_path"]
    manifest = bld["data"]["manifest_path"]
    sums = bld["data"]["sha256sums_path"]

    rc, ver = _run_cli(["release", "verify", "--archive", arch, "--manifest", manifest, "--sums", sums])
    assert rc == 0 and ver["data"]["verified"] is True, f"release verify failed: {ver}"
    assert ver["data"]["member_count"] > 140, f"Expected full M11 plugin bundle in archive, got {ver['data']['member_count']}"

    return {"member_count": ver["data"]["member_count"], "sha256": ver["data"]["archive_sha256"]}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="hc_m11_") as td:
        tmp = Path(td)
        tests = [
            ("M11-PLUGIN-01", lambda: test_m11_plugin_01()),
            ("M11-DESIGN-01", lambda: test_m11_design_01()),
            ("M11-TASK-01", lambda: test_m11_task_01(tmp)),
            ("M11-MEM-PRIME-01", lambda: test_m11_mem_prime_01(tmp)),
            ("M11-RELEASE-01", lambda: test_m11_release_01(tmp)),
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
        print(json.dumps({"suite": "M11", "total": len(tests), "passed": len(tests) - failed, "failed": failed, "results": results}, indent=2))
        return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
