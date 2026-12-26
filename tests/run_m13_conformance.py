"""Holocube M13 Conformance Suite:
Queen-Bee Hierarchical Hive Coordinator, Disjoint Path-Ownership Locking,
3-Tier Execution Router, 4-Step Memory Distillation, Video Vision Probes & Mission Control Cockpit.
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


def test_m13_router_01() -> dict[str, Any]:
    # Tier 1 deterministic
    rc, r1 = _run_cli(["hive", "route", "--task", "validate schema checksum", "--files", "1"])
    assert rc == 0 and r1["data"]["execution_tier"] == "tier1_deterministic" and r1["data"]["execution_mode"] == "FAST_LANE"

    # Tier 3 frontier + Hive parallel
    rc, r3 = _run_cli(["hive", "route", "--task", "audit authentication security and idor", "--files", "5"])
    assert rc == 0 and r3["data"]["execution_tier"] == "tier3_frontier" and r3["data"]["execution_mode"] == "HIVE_PARALLEL"
    assert r3["data"]["recommended_worker_role"] == "strix-attacker"

    # Optional video probes present in env
    rc, env_pl = _run_cli(["env"])
    assert rc == 0
    opt = env_pl["data"]["optional_plugins"]
    assert "ffmpeg" in opt and "yt_dlp" in opt

    # M13 skills present
    for rel in ("skills/holocube-hive/SKILL.md", "skills/holocube-watch/SKILL.md"):
        assert (REPO_ROOT / rel).is_file(), f"Missing M13 skill: {rel}"

    return {"tier1": r1["data"]["execution_tier"], "tier3": r3["data"]["execution_tier"], "video_probes": ["ffmpeg", "yt_dlp"]}


def test_m13_hive_lifecycle_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home_hive"
    proj = tmp / "proj_hive"
    proj.mkdir(parents=True)
    rc, pl = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "HiveDemo", "--classification", "Medium"], hc_home=hc_home)
    assert rc == 0, f"project init failed: {pl}"

    # 1. External department must be blocked from running an in-IDE Hive (D-07)
    good_slices = tmp / "good_slices.json"
    good_slices.write_text(
        json.dumps(
            {
                "slices": [
                    {"title": "Implement backend API routes", "owned_paths": ["src/api"]},
                    {"title": "Implement frontend UI components", "owned_paths": ["src/ui"]},
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    rc, ext_blk = _run_cli(
        ["hive", "plan", "--project-dir", str(proj), "--dept", "Planning", "--goal", "Bad external hive", "--slices-json", str(good_slices)],
        hc_home=hc_home,
    )
    assert rc == 10 and ext_blk.get("error", {}).get("error_code") == "INVALID_HIVE_DEPARTMENT"

    # 2. Overlapping owned_paths must be rejected fail-closed (exit 20)
    overlap_slices = tmp / "overlap_slices.json"
    overlap_slices.write_text(
        json.dumps(
            {
                "slices": [
                    {"title": "Worker A", "owned_paths": ["src/api"]},
                    {"title": "Worker B", "owned_paths": ["src/api/auth.py"]},
                ]
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    rc, ov = _run_cli(
        ["hive", "plan", "--project-dir", str(proj), "--dept", "Development", "--goal", "Collision test", "--slices-json", str(overlap_slices)],
        hc_home=hc_home,
    )
    assert rc == 20 and ov.get("error", {}).get("error_code") == "HIVE_PATH_OWNERSHIP_COLLISION"

    # 3. Valid disjoint plan -> HIVE_PARALLEL
    rc, plan = _run_cli(
        ["hive", "plan", "--project-dir", str(proj), "--dept", "Development", "--goal", "Build MVP modules", "--slices-json", str(good_slices)],
        hc_home=hc_home,
    )
    assert rc == 0 and plan["data"]["execution_mode"] == "HIVE_PARALLEL", f"hive plan failed: {plan}"
    hive_id = plan["data"]["hive_id"]

    # 4. Atomic assign S1 & double-assign block
    rc, a1 = _run_cli(["hive", "assign", "--project-dir", str(proj), "--hive-id", hive_id, "--slice-id", "S1", "--worker-id", "bee-backend"], hc_home=hc_home)
    assert rc == 0 and a1["data"]["slice"]["status"] == "IN_PROGRESS"
    rc, dbl = _run_cli(["hive", "assign", "--project-dir", str(proj), "--hive-id", hive_id, "--slice-id", "S1", "--worker-id", "bee-2"], hc_home=hc_home)
    assert rc == 20 and dbl.get("error", {}).get("error_code") == "HIVE_SLICE_ALREADY_ASSIGNED"

    # 5. Boundary violation: S1 trying to report changed file in src/ui/ must be blocked (exit 40)
    rc, esc = _run_cli(
        [
            "hive",
            "complete-slice",
            "--project-dir",
            str(proj),
            "--hive-id",
            hive_id,
            "--slice-id",
            "S1",
            "--summary",
            "Escaped boundary",
            "--changed-file",
            "src/ui/button.tsx",
        ],
        hc_home=hc_home,
    )
    assert rc == 40 and esc.get("error", {}).get("error_code") == "HIVE_OWNERSHIP_BOUNDARY_VIOLATION"

    # 6. Legitimate completion of S1 and S2 -> READY_FOR_INTEGRATION
    rc, c1 = _run_cli(
        ["hive", "complete-slice", "--project-dir", str(proj), "--hive-id", hive_id, "--slice-id", "S1", "--summary", "API done", "--changed-file", "src/api/routes.py"],
        hc_home=hc_home,
    )
    assert rc == 0 and c1["data"]["hive_status"] == "ACTIVE"

    rc, _ = _run_cli(["hive", "assign", "--project-dir", str(proj), "--hive-id", hive_id, "--slice-id", "S2", "--worker-id", "bee-ui"], hc_home=hc_home)
    assert rc == 0
    rc, c2 = _run_cli(
        ["hive", "complete-slice", "--project-dir", str(proj), "--hive-id", hive_id, "--slice-id", "S2", "--summary", "UI done", "--changed-file", "src/ui/app.tsx"],
        hc_home=hc_home,
    )
    assert rc == 0 and c2["data"]["hive_status"] == "READY_FOR_INTEGRATION"

    # 7. Dashboard renders Queen-Bee Hives & Mission Control autonomy dial
    dash_html = tmp / "hive_cockpit.html"
    rc, dexp = _run_cli(["dashboard", "export", "--project-dir", str(proj), "--output", str(dash_html)], hc_home=hc_home)
    assert rc == 0
    content = dash_html.read_text(encoding="utf-8")
    assert "Queen-Bee Hives" in content and hive_id in content and "Take Back Control" in content

    return {"hive_id": hive_id, "final_status": c2["data"]["hive_status"]}


def test_m13_distill_01(tmp: Path) -> dict[str, Any]:
    hc_home = tmp / "hc_home_distill"
    proj = tmp / "proj_distill"
    proj.mkdir(parents=True)
    rc, _ = _run_cli(["project", "init", "--project-dir", str(proj), "--name", "DistillDemo", "--classification", "Mini"], hc_home=hc_home)
    assert rc == 0

    rc, t1 = _run_cli(["backlog", "create", "--project-dir", str(proj), "--title", "Fix SQLite lock contention"], hc_home=hc_home)
    assert rc == 0
    tid = t1["data"]["task_id"]
    rc, _ = _run_cli(["backlog", "close", "--project-dir", str(proj), "--task-id", tid, "--note", "Always enable WAL mode and busy_timeout=5000"], hc_home=hc_home)
    assert rc == 0

    rc, dst = _run_cli(["distill", "--project-dir", str(proj)], hc_home=hc_home)
    assert rc == 0 and dst["data"]["promoted_lessons_count"] == 1 and dst["data"]["compaction"]["compacted_this_run"] == 1

    rc, rec = _run_cli(["recall", "--project-dir", str(proj)], hc_home=hc_home)
    assert rc == 0 and any("WAL mode" in f["note"] for f in rec["data"]["facts"])

    return {"promoted": dst["data"]["promoted_lessons_count"], "compacted": dst["data"]["compaction"]["compacted_this_run"]}


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="hc_m13_") as td:
        tmp = Path(td)
        tests = [
            ("M13-ROUTER-PROBES-01", lambda: test_m13_router_01()),
            ("M13-HIVE-LIFECYCLE-01", lambda: test_m13_hive_lifecycle_01(tmp)),
            ("M13-DISTILL-01", lambda: test_m13_distill_01(tmp)),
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
        print(json.dumps({"suite": "M13", "total": len(tests), "passed": len(tests) - failed, "failed": failed, "results": results}, indent=2))
        return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
