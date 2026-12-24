"""Black-box M0 conformance harness generating 11-field schema-validated evidence."""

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

from holocube_cli.paths import validate_path, revalidate_for_mutation, safe_write_bytes  # noqa: E402
from holocube_cli.schema_validator import validate_against_schema  # noqa: E402
from holocube_cli.strict_json import load_file_strict  # noqa: E402


def _run_py_cli(args: list[str], stdin_text: str | None = None) -> tuple[int, str, str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(TOOLS_DIR)
    proc = subprocess.run(
        [sys.executable, "-m", "holocube_cli", *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=15,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _run_node_cli(args: list[str], stdin_text: str | None = None) -> tuple[int, str, str]:
    node_exe = shutil.which("node")
    if not node_exe:
        raise RuntimeError("node not found on PATH")
    proc = subprocess.run(
        [node_exe, str(TOOLS_DIR / "fallback_node" / "cli.mjs"), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=15,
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
        default=str(REPO_ROOT / "tests" / "evidence" / "m0-conformance-evidence.json"),
        help="Path to write 11-field evidence bundle JSON",
    )
    args = parser.parse_args()

    surface_label = f"Windows {sys.getwindowsversion().major}.{sys.getwindowsversion().minor} / Python {sys.version.split()[0]} / Node"
    records: list[dict[str, Any]] = []
    cli_output_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-output.schema.json")

    # 1. M0-REPO-01: Sentinel & version check
    sentinel = load_file_strict(REPO_ROOT / ".holocube-engine-repo")
    ok_sentinel = sentinel.get("is_holocube_engine_source") is True and sentinel.get("repository_identity") == "holocube"
    records.append(
        _record(
            test_id="M0-REPO-01",
            component="repository-foundation 0.1.0-m0",
            surface=surface_label,
            preconditions=".holocube-engine-repo exists at repository root",
            procedure="Parse .holocube-engine-repo strictly and verify identity/guard flags",
            expected="repository_identity == 'holocube' and is_holocube_engine_source == True",
            actual=f"identity={sentinel.get('repository_identity')}, guard={sentinel.get('is_holocube_engine_source')}",
            log_ref=".holocube-engine-repo",
            outcome="PASS" if ok_sentinel else "FAIL",
        )
    )

    # 2. M0-RT-01: Runtime detection & non-destructive write probe
    with tempfile.TemporaryDirectory(prefix="hc_m0_probe_") as td:
        rc, out, err = _run_py_cli(["--json", "env", "--probe-dir", td])
        parsed = json.loads(out)
        schema_errs = validate_against_schema(parsed, cli_output_schema)
        probe_ok = rc == 0 and not schema_errs and parsed["data"]["write_probe"]["writable"] is True
        leftover = list(Path(td).iterdir())
        records.append(
            _record(
                test_id="M0-RT-01",
                component="runtime-detect 0.1.0-m0",
                surface=surface_label,
                preconditions="runtime-compatibility.json present; isolated temp directory",
                procedure="Run `holocube --json env --probe-dir <tmp>` and verify schema + cleanup",
                expected="exit 0, valid cli-output schema, writable=true, 0 leftover probe files",
                actual=f"exit={rc}, schema_errs={len(schema_errs)}, leftover={len(leftover)}",
                log_ref="cli:env --probe-dir",
                outcome="PASS" if (probe_ok and len(leftover) == 0) else "FAIL",
            )
        )

    # 3. M0-JSON-01..13: Python & Node parity on shared vectors
    json_vectors = load_file_strict(REPO_ROOT / "tests" / "fixtures" / "strict_json_vectors.json")["vectors"]
    for vec in json_vectors:
        py_rc, py_out, _ = _run_py_cli(["--json", "parse-strict-json", "-"], stdin_text=vec["raw"])
        nd_rc, nd_out, _ = _run_node_cli(["--json", "parse-strict-json", "-"], stdin_text=vec["raw"])
        py_obj = json.loads(py_out)
        nd_obj = json.loads(nd_out)
        py_schema_errs = validate_against_schema(py_obj, cli_output_schema)
        nd_schema_errs = validate_against_schema(nd_obj, cli_output_schema)

        if vec["expect_ok"]:
            passed = (
                py_rc == 0
                and nd_rc == 0
                and not py_schema_errs
                and not nd_schema_errs
                and py_obj["data"]["value"] == nd_obj["data"]["value"]
            )
        else:
            passed = (
                py_rc == 10
                and nd_rc == 10
                and not py_schema_errs
                and not nd_schema_errs
                and py_obj["error"]["error_code"] == vec["expect_error_code"]
                and nd_obj["error"]["error_code"] == vec["expect_error_code"]
            )
        records.append(
            _record(
                test_id=vec["id"],
                component="strict_json (python + node) 0.1.0-m0",
                surface=surface_label,
                preconditions="Both Python 3.13.5 and Node v22.18.0 available",
                procedure=f"Run parse-strict-json on both runtimes: {vec['description']}",
                expected=f"expect_ok={vec['expect_ok']}, error={vec['expect_error_code']}, parity=true",
                actual=f"py_rc={py_rc}, nd_rc={nd_rc}, py_err={py_obj['error']['error_code'] if py_obj['error'] else None}, nd_err={nd_obj['error']['error_code'] if nd_obj['error'] else None}",
                log_ref=f"tests/fixtures/strict_json_vectors.json#{vec['id']}",
                outcome="PASS" if passed else "FAIL",
            )
        )

    # 4. M0-SCHEMA-01..12: Schema validation vectors + manifest self-validation
    schema_vectors = load_file_strict(REPO_ROOT / "tests" / "fixtures" / "schema_vectors.json")["vectors"]
    with tempfile.TemporaryDirectory(prefix="hc_m0_schema_") as td:
        for idx, vec in enumerate(schema_vectors):
            fpath = Path(td) / f"vec_{idx}.json"
            fpath.write_text(json.dumps(vec["payload"]), encoding="utf-8")
            rc, out, _ = _run_py_cli(["--json", "validate-schema", "--schema", vec["schema"], "--input", str(fpath)])
            obj = json.loads(out)
            expect_rc = 0 if vec["expect_valid"] else 10
            passed = rc == expect_rc and len(validate_against_schema(obj, cli_output_schema)) == 0
            records.append(
                _record(
                    test_id=vec["id"],
                    component="schema_validator 0.1.0-m0",
                    surface=surface_label,
                    preconditions=f"Schema {vec['schema']}.schema.json loaded",
                    procedure=f"Run `validate-schema --schema {vec['schema']}`",
                    expected=f"exit={expect_rc}",
                    actual=f"exit={rc}, error_code={obj['error']['error_code'] if obj['error'] else None}",
                    log_ref=f"tests/fixtures/schema_vectors.json#{vec['id']}",
                    outcome="PASS" if passed else "FAIL",
                )
            )

    # Validate runtime-compatibility.json and cli-contract.json against their own schemas
    for name in ("runtime-compatibility", "cli-contract"):
        rc, out, _ = _run_py_cli(
            ["--json", "validate-schema", "--schema", name, "--input", str(REPO_ROOT / "core" / "schemas" / f"{name}.json")]
        )
        records.append(
            _record(
                test_id=f"M0-MANIFEST-{name.upper()}",
                component=f"{name}.json 1.0",
                surface=surface_label,
                preconditions=f"{name}.schema.json and {name}.json exist",
                procedure=f"Validate {name}.json against {name}.schema.json",
                expected="exit=0",
                actual=f"exit={rc}",
                log_ref=f"core/schemas/{name}.json",
                outcome="PASS" if rc == 0 else "FAIL",
            )
        )

    # 5. M0-PATH-01..10: Path safety & TOCTOU suite
    with tempfile.TemporaryDirectory(prefix="hc_m0_path_") as td:
        root = Path(td) / "workspace with spaces" / "Проект_ホロキューブ_α"
        root.mkdir(parents=True)
        outside = Path(td) / "outside_secret_dir"
        outside.mkdir()

        # M0-PATH-01: Spaces + Unicode valid write
        try:
            vp = safe_write_bytes(root / "sub dir" / "notes.txt", b"ok", [root])
            p1 = vp.canonical_target.read_bytes() == b"ok"
        except Exception:
            p1 = False
        records.append(
            _record(
                test_id="M0-PATH-01",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Authorized root contains spaces and Cyrillic/Japanese/Greek Unicode",
                procedure="safe_write_bytes inside spaced/Unicode authorized root",
                expected="Write succeeds and verifies bytes",
                actual=f"ok={p1}",
                log_ref="paths.safe_write_bytes",
                outcome="PASS" if p1 else "FAIL",
            )
        )

        # M0-PATH-02: Traversal escape
        rc, out, _ = _run_py_cli(
            ["--json", "validate-path", "--target", str(root / ".." / ".." / "outside_secret_dir" / "x.txt"), "--root", str(root)]
        )
        p2 = rc == 40 and json.loads(out)["error"]["error_code"] == "PATH_OUTSIDE_AUTHORIZED_ROOT"
        records.append(
            _record(
                test_id="M0-PATH-02",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Target uses '..' traversal outside root",
                procedure="validate-path with '..' traversal",
                expected="exit 40 PATH_OUTSIDE_AUTHORIZED_ROOT",
                actual=f"exit={rc}",
                log_ref="cli:validate-path traversal",
                outcome="PASS" if p2 else "FAIL",
            )
        )

        # M0-PATH-03: UNC & reserved device blocks
        rc_unc, out_unc, _ = _run_py_cli(["--json", "validate-path", "--target", r"\\fileserver\share\a.txt", "--root", str(root)])
        rc_nul, out_nul, _ = _run_py_cli(["--json", "validate-path", "--target", str(root / "NUL.txt"), "--root", str(root)])
        p3 = rc_unc == 40 and rc_nul == 10
        records.append(
            _record(
                test_id="M0-PATH-03",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Default allow_unc=False",
                procedure="Validate UNC path and Windows reserved NUL.txt path",
                expected="UNC exit=40, NUL exit=10",
                actual=f"unc_rc={rc_unc}, nul_rc={rc_nul}",
                log_ref="cli:validate-path unc+reserved",
                outcome="PASS" if p3 else "FAIL",
            )
        )

        # M0-PATH-04: Case collision & Hardlink st_nlink > 1
        f_orig = root / "Config.json"
        f_orig.write_text("{}", encoding="utf-8")
        rc_case, out_case, _ = _run_py_cli(["--json", "validate-path", "--target", str(root / "config.json"), "--root", str(root)])
        ext_target = outside / "external.txt"
        ext_target.write_text("secret", encoding="utf-8")
        hl_in_root = root / "hardlink_alias.txt"
        os.link(ext_target, hl_in_root)
        hl_blocked = False
        try:
            vp_hl = validate_path(hl_in_root, [root])
            revalidate_for_mutation(vp_hl)
        except Exception as exc:
            hl_blocked = getattr(exc, "error_code", "") == "HARDLINK_TARGET_BLOCKED"
        records.append(
            _record(
                test_id="M0-PATH-04",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Config.json exists; hardlink_alias.txt linked to external file",
                procedure="Check case-collision on config.json and revalidate_for_mutation on st_nlink > 1",
                expected="Case collision exit=20; hardlink mutation blocked with HARDLINK_TARGET_BLOCKED",
                actual=f"case_rc={rc_case}, hl_blocked={hl_blocked}",
                log_ref="paths.revalidate_for_mutation",
                outcome="PASS" if (rc_case == 20 and hl_blocked) else "FAIL",
            )
        )

        # M0-PATH-05: Engine repo guard
        rc_eng, out_eng, _ = _run_py_cli(
            ["--json", "validate-path", "--target", str(REPO_ROOT / "README.md"), "--root", str(REPO_ROOT), "--forbid-engine-repo"]
        )
        p5 = rc_eng == 30 and json.loads(out_eng)["error"]["error_code"] == "ENGINE_REPO_GUARD_TRIGGERED"
        records.append(
            _record(
                test_id="M0-PATH-05",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions=".holocube-engine-repo exists in workspace",
                procedure="Run validate-path with --forbid-engine-repo inside holocube source repo",
                expected="exit 30 ENGINE_REPO_GUARD_TRIGGERED",
                actual=f"exit={rc_eng}",
                log_ref="cli:validate-path --forbid-engine-repo",
                outcome="PASS" if p5 else "FAIL",
            )
        )

        # M0-PATH-06: Existing Windows OS symlink detection
        os_sym = Path(r"C:\Users\All Users")
        if os.path.lexists(os_sym) and os.path.islink(os_sym):
            rc_sym, out_sym, _ = _run_py_cli(["--json", "validate-path", "--target", str(os_sym / "test.txt"), "--root", r"C:\Users"])
            p6 = rc_sym == 40 and json.loads(out_sym)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            records.append(
                _record(
                    test_id="M0-PATH-06",
                    component="paths.py 0.1.0-m0",
                    surface=surface_label,
                    preconditions=r"Windows OS symlink C:\Users\All Users -> C:\ProgramData exists",
                    procedure=r"Run validate-path targeting C:\Users\All Users\test.txt under C:\Users",
                    expected="exit 40 REPARSE_POINT_DETECTED",
                    actual=f"exit={rc_sym}",
                    log_ref="cli:validate-path os-symlink",
                    outcome="PASS" if p6 else "FAIL",
                )
            )

        # M0-PATH-07: Live NTFS junction escape + TOCTOU swap test
        junc_path = root / "junc_escape"
        mk_junc = subprocess.run(["cmd", "/c", "mklink", "/J", str(junc_path), str(outside)], capture_output=True, text=True)
        junc_blocked = False
        toctou_blocked = False
        if mk_junc.returncode == 0:
            try:
                rc_j, out_j, _ = _run_py_cli(["--json", "validate-path", "--target", str(junc_path / "pwn.txt"), "--root", str(root)])
                junc_blocked = rc_j == 40 and json.loads(out_j)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            finally:
                os.rmdir(junc_path)

            # TOCTOU swap: validate normal dir -> swap dir for NTFS junction -> revalidate_for_mutation
            swap_dir = root / "swap_target"
            swap_dir.mkdir()
            vp_swap = validate_path(swap_dir / "payload.txt", [root])
            swap_dir.rmdir()
            mk_swap = subprocess.run(["cmd", "/c", "mklink", "/J", str(swap_dir), str(outside)], capture_output=True, text=True)
            if mk_swap.returncode == 0:
                try:
                    revalidate_for_mutation(vp_swap)
                except Exception as exc:
                    toctou_blocked = getattr(exc, "error_code", "") == "REPARSE_POINT_DETECTED"
                finally:
                    os.rmdir(swap_dir)
        records.append(
            _record(
                test_id="M0-PATH-07",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Unprivileged NTFS junction creation via cmd mklink /J",
                procedure="Detect direct NTFS junction escape and directory->junction TOCTOU swap",
                expected="Both blocked with REPARSE_POINT_DETECTED",
                actual=f"junc_blocked={junc_blocked}, toctou_blocked={toctou_blocked}",
                log_ref="paths.revalidate_for_mutation (NTFS junction)",
                outcome="PASS" if (junc_blocked and toctou_blocked) else "FAIL",
            )
        )

        # M0-PATH-08: Unprivileged os.symlink creation, escape blocking, and TOCTOU swap test
        sym_in_root = root / "sym_probe"
        sym_can_create = False
        sym_block_err = ""
        try:
            os.symlink(outside, sym_in_root, target_is_directory=True)
            sym_can_create = True
        except OSError as exc:
            sym_block_err = str(exc)

        if not sym_can_create:
            sym_outcome = "BLOCKED"
            sym_actual = f"Blocked by Windows host privilege policy: {sym_block_err}"
            sym_limitations = "Windows SeCreateSymbolicLinkPrivilege / Developer Mode disabled on this host; covered via M0-PATH-06 (existing OS symlink) and M0-PATH-07 (NTFS junction)."
        else:
            dir_sym_blocked = False
            file_sym_blocked = False
            toctou_dir_sym_blocked = False
            toctou_file_sym_blocked = False
            ext_sym_secret = outside / "sym_secret.txt"
            ext_sym_secret.write_text("secret", encoding="utf-8")

            # 1. Direct directory symlink escape via CLI
            try:
                rc_sd, out_sd, _ = _run_py_cli(
                    ["--json", "validate-path", "--target", str(sym_in_root / "leak.txt"), "--root", str(root)]
                )
                dir_sym_blocked = rc_sd == 40 and json.loads(out_sd)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            finally:
                if os.path.lexists(sym_in_root):
                    os.rmdir(sym_in_root)

            # 2. Direct file symlink escape via CLI
            sym_file = root / "sym_escape_file.txt"
            os.symlink(ext_sym_secret, sym_file)
            try:
                rc_sf, out_sf, _ = _run_py_cli(
                    ["--json", "validate-path", "--target", str(sym_file), "--root", str(root)]
                )
                file_sym_blocked = rc_sf == 40 and json.loads(out_sf)["error"]["error_code"] == "REPARSE_POINT_DETECTED"
            finally:
                if os.path.lexists(sym_file):
                    os.unlink(sym_file)

            # 3. TOCTOU directory -> symlink swap
            sym_swap_dir = root / "sym_swap_dir"
            sym_swap_dir.mkdir()
            vp_sym_dir = validate_path(sym_swap_dir / "payload.txt", [root])
            sym_swap_dir.rmdir()
            os.symlink(outside, sym_swap_dir, target_is_directory=True)
            try:
                try:
                    revalidate_for_mutation(vp_sym_dir)
                except Exception as exc:
                    toctou_dir_sym_blocked = getattr(exc, "error_code", "") == "REPARSE_POINT_DETECTED"
            finally:
                if os.path.lexists(sym_swap_dir):
                    os.rmdir(sym_swap_dir)

            # 4. TOCTOU file -> symlink swap
            sym_swap_file = root / "sym_swap_file.txt"
            vp_sym_file = validate_path(sym_swap_file, [root])
            os.symlink(ext_sym_secret, sym_swap_file)
            try:
                try:
                    revalidate_for_mutation(vp_sym_file)
                except Exception as exc:
                    toctou_file_sym_blocked = getattr(exc, "error_code", "") == "REPARSE_POINT_DETECTED"
            finally:
                if os.path.lexists(sym_swap_file):
                    os.unlink(sym_swap_file)

            all_sym_ok = dir_sym_blocked and file_sym_blocked and toctou_dir_sym_blocked and toctou_file_sym_blocked
            sym_outcome = "PASS" if all_sym_ok else "FAIL"
            sym_actual = (
                f"dir_sym_blocked={dir_sym_blocked}, file_sym_blocked={file_sym_blocked}, "
                f"toctou_dir_sym_blocked={toctou_dir_sym_blocked}, toctou_file_sym_blocked={toctou_file_sym_blocked}"
            )
            sym_limitations = (
                "Executed non-elevated under Windows Developer Mode (SYMBOLIC_LINK_FLAG_ALLOW_UNPRIVILEGED_CREATE); "
                "user-space revalidation narrows but cannot eliminate kernel-level concurrent filesystem races."
            )

        records.append(
            _record(
                test_id="M0-PATH-08",
                component="paths.py 0.1.0-m0",
                surface=surface_label,
                preconditions="Create in-workspace directory and file OS symlinks via os.symlink() without elevation",
                procedure="Verify CLI blocks directory/file symlink escapes and revalidate_for_mutation blocks dir/file TOCTOU symlink swaps",
                expected="All 4 symlink checks blocked with REPARSE_POINT_DETECTED (exit 40 on CLI)",
                actual=sym_actual,
                log_ref="paths.py + os.symlink live escape/TOCTOU checks",
                outcome=sym_outcome,
                limitations=sym_limitations,
            )
        )

    # 6. M0-CLI-01..04: CLI contract, M2+ unimplemented honesty, Node exit 78, and wrappers
    cli_contract = load_file_strict(REPO_ROOT / "core" / "schemas" / "cli-contract.json")
    unimpl_cmds = [k for k, v in cli_contract["commands"].items() if not v["currently_implemented"]]
    all_unimpl_ok = True
    last_rc, last_err = -1, None
    for ucmd in unimpl_cmds:
        rc_u, out_u, _ = _run_py_cli(["--json", ucmd, "status"])
        obj_u = json.loads(out_u)
        ok_u = (
            rc_u == 30
            and obj_u["error"]["error_code"] == "MILESTONE_NOT_YET_IMPLEMENTED"
            and obj_u["outcome"]["execution_outcome"] == "NOT_STARTED"
            and obj_u["outcome"]["verification_level"] == "NOT_TESTED"
        )
        if not ok_u:
            all_unimpl_ok = False
        last_rc = rc_u
        last_err = obj_u["error"]["error_code"] if obj_u.get("error") else None
    records.append(
        _record(
            test_id="M0-CLI-01",
            component="holocube_cli",
            surface=surface_label,
            preconditions=f"cli-contract.json marks {len(unimpl_cmds)} future commands currently_implemented=false",
            procedure="Invoke every unimplemented command in cli-contract.json (`<cmd> status`) including `sirrp status`",
            expected="All unimplemented commands exit 30 MILESTONE_NOT_YET_IMPLEMENTED (or 0 remaining once all milestones M0-M5 implemented)",
            actual=(
                f"checked={len(unimpl_cmds)}, all_ok={all_unimpl_ok}, last_exit={last_rc}, last_err={last_err}"
                if unimpl_cmds
                else "checked=0 (all cli-contract.json commands implemented through M5; no future stubs remain)"
            ),
            log_ref="cli:unimplemented-commands",
            outcome="PASS" if all_unimpl_ok else "FAIL",
        )
    )

    rc_nd78, out_nd78, _ = _run_node_cli(["--json", "validate-schema", "--schema", "cli-output", "--input", "x.json"])
    obj_nd78 = json.loads(out_nd78)
    p_nd78 = rc_nd78 == 78 and obj_nd78["error"]["error_code"] == "CAPABILITY_UNAVAILABLE_IN_FALLBACK"
    records.append(
        _record(
            test_id="M0-CLI-02",
            component="fallback_node 0.1.0-m0",
            surface=surface_label,
            preconditions="validate-schema has tier0_node_supported=false",
            procedure="Invoke validate-schema via Node Tier-0 fallback",
            expected="exit 78 CAPABILITY_UNAVAILABLE_IN_FALLBACK",
            actual=f"exit={rc_nd78}, err={obj_nd78['error']['error_code']}",
            log_ref="node:validate-schema",
            outcome="PASS" if p_nd78 else "FAIL",
        )
    )

    # Wrapper tests: holocube.cmd, holocube.ps1, and POSIX holocube (via Git Bash)
    cmd_proc = subprocess.run(["cmd", "/c", str(TOOLS_DIR / "wrappers" / "holocube.cmd"), "--json", "version"], capture_output=True, text=True, timeout=15)
    cmd_err_proc = subprocess.run(["cmd", "/c", str(TOOLS_DIR / "wrappers" / "holocube.cmd"), "--json", "sirrp", "status"], capture_output=True, text=True, timeout=15)
    ps_proc = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS_DIR / "wrappers" / "holocube.ps1"), "--json", "version"], capture_output=True, text=True, timeout=15)
    ps_err_proc = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(TOOLS_DIR / "wrappers" / "holocube.ps1"), "--json", "sirrp", "status"], capture_output=True, text=True, timeout=15)
    bash_exe = r"C:\Program Files\Git\bin\bash.exe"
    sh_rc = -1
    sh_err_rc = -1
    if os.path.exists(bash_exe):
        sh_proc = subprocess.run([bash_exe, str(TOOLS_DIR / "wrappers" / "holocube"), "--json", "version"], capture_output=True, text=True, timeout=15)
        sh_err_proc = subprocess.run([bash_exe, str(TOOLS_DIR / "wrappers" / "holocube"), "--json", "sirrp", "status"], capture_output=True, text=True, timeout=15)
        sh_rc = sh_proc.returncode
        sh_err_rc = sh_err_proc.returncode
    wrappers_ok = (
        cmd_proc.returncode == 0
        and cmd_err_proc.returncode == 30
        and ps_proc.returncode == 0
        and ps_err_proc.returncode == 30
        and (not os.path.exists(bash_exe) or (sh_rc == 0 and sh_err_rc == 30))
    )
    records.append(
        _record(
            test_id="M0-CLI-03",
            component="wrappers (cmd/ps1/sh)",
            surface=surface_label,
            preconditions="Wrappers exist under core/tools/wrappers/",
            procedure="Invoke holocube.cmd, holocube.ps1, and POSIX holocube for `--json version` (0) and `--json sirrp status` (30)",
            expected="All available wrappers exit 0 on version and propagate exit 30 on unimplemented sirrp status",
            actual=f"cmd={cmd_proc.returncode}/{cmd_err_proc.returncode}, ps1={ps_proc.returncode}/{ps_err_proc.returncode}, sh={sh_rc}/{sh_err_rc}",
            log_ref="core/tools/wrappers/*",
            outcome="PASS" if wrappers_ok else "FAIL",
        )
    )

    # Build bundle & self-validate against test-evidence-record.schema.json
    summary = {
        "total": len(records),
        "pass": sum(1 for r in records if r["outcome"] == "PASS"),
        "fail": sum(1 for r in records if r["outcome"] == "FAIL"),
        "blocked": sum(1 for r in records if r["outcome"] == "BLOCKED"),
        "not_tested": sum(1 for r in records if r["outcome"] == "NOT_TESTED"),
    }
    bundle = {
        "bundle_schema_version": "1.0",
        "milestone": "M0",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": summary,
        "records": records,
    }
    evidence_schema = load_file_strict(REPO_ROOT / "core" / "schemas" / "test-evidence-record.schema.json")
    bundle_errs = validate_against_schema(bundle, evidence_schema)
    if bundle_errs:
        raise RuntimeError(f"Generated evidence bundle failed schema validation: {bundle_errs}")

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    sys.stdout.write(json.dumps({"output": str(out_path), "summary": summary}, indent=2) + "\n")
    return 0 if summary["fail"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
