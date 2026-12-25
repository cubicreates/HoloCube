"""Holocube M1 primary CLI entrypoint."""

from __future__ import annotations

import argparse
import os
import sys
import uuid
from pathlib import Path
from typing import Any

from .backup import (
    create_backup,
    export_anchor,
    list_backups,
    prune_backups,
    restore_backup,
    test_restore_backup,
    verify_backup,
)
from .departments_engine import (
    dept_activate,
    dept_inspect,
    dept_list,
    dept_status,
    dept_submit_output,
)
from .deploy_ops import (
    deploy_env_register,
    deploy_execute,
    deploy_handover_maintenance,
    deploy_readiness,
)
from .errors import (
    CeoBrief,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .guard import (
    guard_approve,
    guard_check,
    guard_exec_checked,
    guard_set_mode,
    guard_snapshot_tree,
    guard_status,
    guard_verify_tree_unchanged,
)
from .handover import (
    handover_accept,
    handover_acknowledge,
    handover_create,
    handover_mega_prompt,
    handover_revise,
    handover_status,
    handover_validate,
)
from .ledger import (
    append_event,
    import_snapshot,
    inspect_ledger_lock,
    rebuild_views,
    recover_torn_tail,
    sync_snapshot,
    verify_ledger,
)
from .lifecycle import (
    holocube_diag,
    holocube_install,
    holocube_uninstall,
    holocube_update,
)
from .maintenance_ops import (
    maint_close,
    maint_handover_planning,
    maint_log,
    maint_open,
    maint_status,
)
from .orchestrator import (
    workflow_cancel,
    workflow_ceo_decision,
    workflow_create,
    workflow_escalate,
    workflow_interrupt,
    workflow_overview,
    workflow_pause,
    workflow_qa_result,
    workflow_recover,
    workflow_resume,
    workflow_route,
    workflow_submit_handover,
)
from .output import build_error_payload, build_success_payload, emit_human, emit_json
from .paths import validate_path
from .recovery import recover_forward, recover_inspect, recover_restore, recover_rollback
from .runtime_detect import detect_runtimes
from .schema_validator import validate_against_schema
from .secops_ops import secops_create, secops_status, secops_transition
from .sirrp import (
    sirrp_abort,
    sirrp_begin,
    sirrp_end,
    sirrp_monitor,
    sirrp_reconcile,
    sirrp_resume,
    sirrp_safe_stop,
    sirrp_status,
    sirrp_step,
)
from .skills_engine import (
    skill_deactivate,
    skill_discover,
    skill_load,
    skill_promote,
    skill_register,
    skill_update,
    skill_validate,
)
from .specialists import (
    specialist_check,
    specialist_list,
    task_create,
    task_handover,
    task_integrate,
    task_plan,
    task_start,
    task_status,
)
from .storage import (
    attach_project,
    create_new_version,
    get_project_status,
    init_project,
    load_project_identity,
    migrate_project,
    resolve_holocube_home,
    zone3_project_dir,
)
from .strict_json import load_file_strict, loads_strict
from .version_branch import (
    version_branch_compare,
    version_branch_create,
    version_branch_list,
    version_branch_security_maint,
    version_branch_set_status,
    version_branch_switch,
)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _schemas_dir() -> Path:
    return _repo_root() / "core" / "schemas"


def _run_probe_dir(probe_dir: Path) -> dict[str, Any]:
    token = uuid.uuid4().hex[:10]
    probe_file = probe_dir / f".holocube-probe-{token}.tmp"
    try:
        fd = os.open(str(probe_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            os.write(fd, b"holocube_probe")
        finally:
            os.close(fd)
        content = probe_file.read_bytes()
        probe_file.unlink()
        return {"probe_dir": str(probe_dir), "writable": content == b"holocube_probe", "cleaned_up": True}
    except OSError as exc:
        raise HolocubeError(
            error_code="PERMISSION_PROBE_FAILED",
            message=f"Non-destructive write probe failed in {probe_dir}: {exc}",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"Holocube could not write a temporary probe file in '{probe_dir}'.",
                why_holocube_stopped="Host OS or sandbox permissions blocked write access.",
                risk_if_ignored="Operations requiring this directory (such as backups or journals) would fail mid-flight.",
                action_required="Grant write permission to the target directory or choose a writable path.",
            ),
        ) from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="holocube", add_help=True)
    parser.add_argument("--json", action="store_true", help="Emit machine-readable cli-output v1.0 JSON")
    parser.add_argument("--holocube-home", default=None, help="Override <HOLOCUBE_HOME> storage root")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("version", help="Print Holocube version and identity")

    p_env = sub.add_parser("env", help="Detect host runtimes against compatibility manifest")
    p_env.add_argument("--probe-dir", default=None, help="Optional directory for non-destructive temp write probe")

    p_json = sub.add_parser("parse-strict-json", help="Strictly parse JSON rejecting duplicate keys")
    p_json.add_argument("input_path", help="Path to JSON file or '-' for stdin")

    p_schema = sub.add_parser("validate-schema", help="Validate JSON document against a Holocube schema")
    p_schema.add_argument("--schema", required=True, help="Schema name (e.g. handover-envelope) or path")
    p_schema.add_argument("--input", required=True, help="Path to JSON input file")

    p_path = sub.add_parser("validate-path", help="Validate path containment, reparse safety, and engine guard")
    p_path.add_argument("--target", required=True, help="Target path to validate")
    p_path.add_argument("--root", action="append", required=True, help="Authorized root directory (repeatable)")
    p_path.add_argument("--allow-unc", action="store_true")
    p_path.add_argument("--forbid-engine-repo", action="store_true")
    p_path.add_argument("--allow-case-collision", action="store_true")

    # M1: project
    p_proj = sub.add_parser("project", help="Manage .holocube project-local workspace and versions")
    proj_sub = p_proj.add_subparsers(dest="subcommand", required=True)

    p_pinit = proj_sub.add_parser("init", help="Initialize .holocube/ in project directory")
    p_pinit.add_argument("--project-dir", default=".")
    p_pinit.add_argument("--name", required=True)
    p_pinit.add_argument("--version-label", default="1.0")
    p_pinit.add_argument("--classification", default="TBD", choices=["TBD", "Mini", "Medium", "Mega"])

    p_pstat = proj_sub.add_parser("status", help="Inspect project identity, ledger, and backups")
    p_pstat.add_argument("--project-dir", default=".")

    p_patt = proj_sub.add_parser("attach", help="Attach moved workspace or stage snapshot read-only")
    p_patt.add_argument("--project-dir", default=".")

    p_pver = proj_sub.add_parser("new-version", help="Create an independent major version record")
    p_pver.add_argument("--project-dir", default=".")
    p_pver.add_argument("--version-label", required=True)
    p_pver.add_argument("--inherit-decision", action="append", default=[])

    p_pmig = proj_sub.add_parser("migrate", help="Explicit SIRRP-journaled project metadata migration")
    p_pmig.add_argument("--project-dir", default=".")

    # M1: ledger
    p_led = sub.add_parser("ledger", help="Zone 3 Umbrella Project Ledger operations")
    led_sub = p_led.add_subparsers(dest="subcommand", required=True)

    p_lapp = led_sub.add_parser("append", help="Append hash-chained event to Zone 3 ledger")
    p_lapp.add_argument("--project-dir", default=".")
    p_lapp.add_argument("--dept", required=True)
    p_lapp.add_argument("--event-type", required=True)
    p_lapp.add_argument("--summary", required=True)
    p_lapp.add_argument("--payload-json", default="{}")
    p_lapp.add_argument("--event-id", default=None)

    p_lver = led_sub.add_parser("verify", help="Verify Zone 3 ledger hash chain and schema")
    p_lver.add_argument("--project-dir", default=".")

    p_lsync = led_sub.add_parser("sync", help="Export read-only portable snapshot to .holocube/ledger-snapshot/")
    p_lsync.add_argument("--project-dir", default=".")
    p_lsync.add_argument("--quarantine-diverged", action="store_true")

    p_lreb = led_sub.add_parser("rebuild-views", help="Reconstruct derived Markdown/JSON views from events.jsonl")
    p_lreb.add_argument("--project-dir", default=".")

    p_llock = led_sub.add_parser("lock-inspect", help="Inspect Zone 3 ledger lock state")
    p_llock.add_argument("--project-dir", default=".")

    p_lrec = led_sub.add_parser("recover-tail", help="Quarantine torn trailing JSONL line")
    p_lrec.add_argument("--project-dir", default=".")

    p_limp = led_sub.add_parser("import-snapshot", help="Stage or reconcile portable snapshot into Zone 3")
    p_limp.add_argument("--project-dir", default=".")
    p_limp.add_argument("--reconcile-accept", action="store_true")

    # M1: backup
    p_bak = sub.add_parser("backup", help="Zone 4 sanitized backups, verification, restore, and prune")
    bak_sub = p_bak.add_subparsers(dest="subcommand", required=True)

    p_bcr = bak_sub.add_parser("create", help="Create a 5-layer sanitized Zone 4 backup")
    p_bcr.add_argument("--project-dir", default=".")
    p_bcr.add_argument("--trigger", default="routine_pre_op")
    p_bcr.add_argument("--pin", action="store_true")
    p_bcr.add_argument("--scope", default="full", choices=["full", "docs-only"])
    p_bcr.add_argument("--idempotency-key", default=None)
    p_bcr.add_argument("--no-git-bundle", action="store_true")

    p_bver = bak_sub.add_parser("verify", help="Verify Zone 4 backups and optional external anchor")
    p_bver.add_argument("--project-dir", default=".")
    p_bver.add_argument("--snapshot-id", default=None)
    p_bver.add_argument("--anchor-file", default=None)

    p_blist = bak_sub.add_parser("list", help="List cataloged backups and any unsealed .staging leftovers")
    p_blist.add_argument("--project-dir", default=".")

    p_banc = bak_sub.add_parser("anchor", help="Export standalone external tamper-evidence anchor")
    p_banc.add_argument("--project-dir", default=".")
    p_banc.add_argument("--export", required=True)

    p_btr = bak_sub.add_parser("test-restore", help="Run isolated Level 3 restoration verification")
    p_btr.add_argument("--project-dir", default=".")
    p_btr.add_argument("--snapshot-id", required=True)
    p_btr.add_argument("--verify-cmd", required=True)

    p_bres = bak_sub.add_parser("restore", help="SIRRP-journaled restore preserving dirty worktree files")
    p_bres.add_argument("--project-dir", default=".")
    p_bres.add_argument("--snapshot-id", required=True)

    p_bpr = bak_sub.add_parser("prune", help="Prune excess unpinned routine backups safely")
    p_bpr.add_argument("--project-dir", default=".")
    p_bpr.add_argument("--keep-routine", type=int, default=10)
    p_bpr.add_argument("--confirm", action="store_true")

    # M2: sirrp
    p_sirrp = sub.add_parser("sirrp", help="SIRRP safe interruption, checkpoints, and reconciliation")
    sirrp_sub = p_sirrp.add_subparsers(dest="subcommand", required=True)

    p_sbeg = sirrp_sub.add_parser("begin", help="Begin a SIRRP-protected transaction")
    p_sbeg.add_argument("--project-dir", default=".")
    p_sbeg.add_argument("--dept", default="development")
    p_sbeg.add_argument("--op-class", required=True)
    p_sbeg.add_argument("--summary", required=True)
    p_sbeg.add_argument("--step", action="append", required=True)
    p_sbeg.add_argument("--idempotency", default="retry_with_key")
    p_sbeg.add_argument("--tx-id", default=None)
    p_sbeg.add_argument("--snapshot-id", default=None)
    p_sbeg.add_argument("--waive-external-backup", action="store_true")
    p_sbeg.add_argument("--waiver-reason", default=None)

    p_sstep = sirrp_sub.add_parser("step", help="Advance a SIRRP step phase")
    p_sstep.add_argument("--project-dir", default=".")
    p_sstep.add_argument("--tx-id", required=True)
    p_sstep.add_argument("--step-id", required=True)
    p_sstep.add_argument("--phase", required=True)
    p_sstep.add_argument("--irreversible-effect", action="append", default=[])

    p_smon = sirrp_sub.add_parser("monitor", help="Monitor runtime budget, drift, and orphaned temps")
    p_smon.add_argument("--project-dir", default=".")
    p_smon.add_argument("--used-tokens", type=int, default=None)
    p_smon.add_argument("--max-tokens", type=int, default=None)
    p_smon.add_argument("--elapsed-sec", type=float, default=None)
    p_smon.add_argument("--max-sec", type=float, default=None)

    p_sstop = sirrp_sub.add_parser("safe-stop", help="Stop safely at a step boundary or flag interruption")
    p_sstop.add_argument("--project-dir", default=".")
    p_sstop.add_argument("--tx-id", required=True)
    p_sstop.add_argument("--reason", required=True)

    p_sres = sirrp_sub.add_parser("resume", help="Resume a PAUSED_AT_SAFE_BOUNDARY transaction")
    p_sres.add_argument("--project-dir", default=".")
    p_sres.add_argument("--tx-id", required=True)

    p_sab = sirrp_sub.add_parser("abort", help="Abort a pre-execution transaction cleanly")
    p_sab.add_argument("--project-dir", default=".")
    p_sab.add_argument("--tx-id", required=True)

    p_send = sirrp_sub.add_parser("end", help="Verify completion and archive terminal journal")
    p_send.add_argument("--project-dir", default=".")
    p_send.add_argument("--tx-id", required=True)
    p_send.add_argument("--verify-cmd", default=None)

    p_srec = sirrp_sub.add_parser("reconcile", help="Reconcile orphaned temps, partial stashes, and interrupted journals")
    p_srec.add_argument("--project-dir", default=".")

    p_sstat = sirrp_sub.add_parser("status", help="Inspect SIRRP journals and live workspace hash")
    p_sstat.add_argument("--project-dir", default=".")

    # M2: recover
    p_rec = sub.add_parser("recover", help="Recovery engine inspection, rollback, forward recovery, and restore")
    rec_sub = p_rec.add_subparsers(dest="subcommand", required=True)

    p_rinsp = rec_sub.add_parser("inspect", help="Three-way reality inspection of journals, workspace, and checkpoints")
    p_rinsp.add_argument("--project-dir", default=".")
    p_rinsp.add_argument("--tx-id", default=None)
    p_rinsp.add_argument("--db-sqlite", default=None)
    p_rinsp.add_argument("--deployment-state", default=None)

    p_rrb = rec_sub.add_parser("rollback", help="Evidence-preserving verified rollback")
    p_rrb.add_argument("--project-dir", default=".")
    p_rrb.add_argument("--tx-id", required=True)
    p_rrb.add_argument("--verify-cmd", default=None)
    p_rrb.add_argument("--db-sqlite", default=None)
    p_rrb.add_argument("--deployment-state", default=None)
    p_rrb.add_argument("--confirm-uncertain", action="store_true")
    p_rrb.add_argument("--simulate-fail", action="store_true")

    p_rfwd = rec_sub.add_parser("forward", help="Evidence-preserving verified forward recovery")
    p_rfwd.add_argument("--project-dir", default=".")
    p_rfwd.add_argument("--tx-id", required=True)
    p_rfwd.add_argument("--verify-cmd", required=True)
    p_rfwd.add_argument("--confirm-uncertain", action="store_true")
    p_rfwd.add_argument("--simulate-fail", action="store_true")

    p_rres = rec_sub.add_parser("restore", help="Restore workspace from verified Zone 4 checkpoint")
    p_rres.add_argument("--project-dir", default=".")
    p_rres.add_argument("--snapshot-id", default=None)
    p_rres.add_argument("--verify-cmd", default=None)
    p_rres.add_argument("--clear-quarantine", action="store_true")

    # M3: handover
    p_ho = sub.add_parser("handover", help="Departmental handover envelopes, validation, history, and Mega Prompts")
    ho_sub = p_ho.add_subparsers(dest="subcommand", required=True)

    p_hcr = ho_sub.add_parser("create", help="Create structured handover record from JSON")
    p_hcr.add_argument("--project-dir", default=".")
    p_hcr.add_argument("--input", required=True)

    p_hval = ho_sub.add_parser("validate", help="Strictly validate handover record or JSON file")
    p_hval.add_argument("--project-dir", default=".")
    p_hval.add_argument("--handover-id", default=None)
    p_hval.add_argument("--input", default=None)

    p_hrev = ho_sub.add_parser("revise", help="Create new handover revision preserving prior revisions")
    p_hrev.add_argument("--project-dir", default=".")
    p_hrev.add_argument("--handover-id", required=True)
    p_hrev.add_argument("--input", required=True)

    p_hacc = ho_sub.add_parser("accept", help="Accept a validated handover")
    p_hacc.add_argument("--project-dir", default=".")
    p_hacc.add_argument("--handover-id", required=True)

    p_hack = ho_sub.add_parser("acknowledge", help="Acknowledge an accepted handover")
    p_hack.add_argument("--project-dir", default=".")
    p_hack.add_argument("--handover-id", required=True)
    p_hack.add_argument("--note", required=True)

    p_hmp = ho_sub.add_parser("mega-prompt", help="Generate self-contained external AI Mega Prompt")
    p_hmp.add_argument("--project-dir", default=".")
    p_hmp.add_argument("--handover-id", required=True)
    p_hmp.add_argument("--handover-type", default="hq_to_planning")
    p_hmp.add_argument("--assumption", action="append", default=[])
    p_hmp.add_argument("--recommendation", action="append", default=[])

    p_hst = ho_sub.add_parser("status", help="Inspect handover records and revision history")
    p_hst.add_argument("--project-dir", default=".")

    # M3: guard
    p_gd = sub.add_parser("guard", help="Operational guard: permissions, scope, approval modes, and tree integrity")
    gd_sub = p_gd.add_subparsers(dest="subcommand", required=True)

    p_gchk = gd_sub.add_parser("check", help="Check and audit department permission/scope request")
    p_gchk.add_argument("--project-dir", default=".")
    p_gchk.add_argument("--dept", required=True)
    p_gchk.add_argument("--action", required=True)
    p_gchk.add_argument("--target", required=True)
    p_gchk.add_argument("--permission", required=True)
    p_gchk.add_argument("--scope", default="PROJECT")
    p_gchk.add_argument("--target-project-id", default=None)

    p_gmode = gd_sub.add_parser("set-mode", help="Set project approval mode (Standard|MegaApproval|AutonomousHandoff)")
    p_gmode.add_argument("--project-dir", default=".")
    p_gmode.add_argument("--mode", required=True)
    p_gmode.add_argument("--reason", required=True)
    p_gmode.add_argument("--ceo-authorized", action="store_true")

    p_gapp = gd_sub.add_parser("approve", help="Record explicit CEO approval for gated actions")
    p_gapp.add_argument("--project-dir", default=".")
    p_gapp.add_argument("--scope", default="PROJECT")
    p_gapp.add_argument("--action", required=True)
    p_gapp.add_argument("--reason", required=True)
    p_gapp.add_argument("--ceo-authorized", action="store_true")
    p_gapp.add_argument("--ceo-auth-token", default=None)
    p_gapp.add_argument("--ceo-key-file", default=None)

    p_gsnap = gd_sub.add_parser("snapshot-tree", help="Snapshot protected workspace SHA-256 baseline")
    p_gsnap.add_argument("--project-dir", default=".")

    p_gver = gd_sub.add_parser("verify-tree-unchanged", help="Verify protected workspace files unchanged")
    p_gver.add_argument("--project-dir", default=".")

    p_gst = gd_sub.add_parser("status", help="Inspect guard approval state and audit log")
    p_gst.add_argument("--project-dir", default=".")

    p_gexec = gd_sub.add_parser("exec-checked", help="Application-level guard wrapper before running a command")
    p_gexec.add_argument("--project-dir", default=".")
    p_gexec.add_argument("--dept", required=True)
    p_gexec.add_argument("--action", required=True)
    p_gexec.add_argument("--target", required=True)
    p_gexec.add_argument("--permission", required=True)
    p_gexec.add_argument("--scope", default="PROJECT")
    p_gexec.add_argument("cmd_argv", nargs=argparse.REMAINDER)

    # M4: version-branch
    p_vb = sub.add_parser("version-branch", help="Major version branching, safe switching, archival, and security maintenance")
    vb_sub = p_vb.add_subparsers(dest="subcommand", required=True)

    p_vbcr = vb_sub.add_parser("create", help="Create an independent major version record and optional Git branch")
    p_vbcr.add_argument("--project-dir", default=".")
    p_vbcr.add_argument("--version-label", required=True)
    p_vbcr.add_argument("--parent-version-id", default=None)
    p_vbcr.add_argument("--branch-name", default=None)
    p_vbcr.add_argument("--inherit-decision", action="append", default=[])
    p_vbcr.add_argument("--no-git-branch", action="store_true")
    p_vbcr.add_argument("--checkout", action="store_true")
    p_vbcr.add_argument("--worktree-path", default=None)

    p_vbls = vb_sub.add_parser("list", help="List registered versions and lifecycle states")
    p_vbls.add_argument("--project-dir", default=".")

    p_vbsw = vb_sub.add_parser("switch", help="Safely switch active version and Git branch")
    p_vbsw.add_argument("--project-dir", default=".")
    p_vbsw.add_argument("--version-id", required=True)

    p_vbst = vb_sub.add_parser("set-status", help="Transition version lifecycle status")
    p_vbst.add_argument("--project-dir", default=".")
    p_vbst.add_argument("--version-id", required=True)
    p_vbst.add_argument("--status", required=True)
    p_vbst.add_argument("--reason", required=True)

    p_vbcp = vb_sub.add_parser("compare", help="Compare two versions and branch diff stats")
    p_vbcp.add_argument("--project-dir", default=".")
    p_vbcp.add_argument("--from-version", required=True)
    p_vbcp.add_argument("--to-version", required=True)

    p_vbsm = vb_sub.add_parser("security-maint", help="Record security maintenance on an older version")
    p_vbsm.add_argument("--project-dir", default=".")
    p_vbsm.add_argument("--version-id", required=True)
    p_vbsm.add_argument("--summary", required=True)
    p_vbsm.add_argument("--severity", required=True)
    p_vbsm.add_argument("--backport-of", default=None)

    # M4: specialist
    p_sp = sub.add_parser("specialist", help="Canonical Development specialist divisions and permission checks")
    sp_sub = p_sp.add_subparsers(dest="subcommand", required=True)

    sp_sub.add_parser("list", help="List all 6 canonical specialist divisions under Development")

    p_spck = sp_sub.add_parser("check", help="Check specialist permission ceiling and task file ownership")
    p_spck.add_argument("--project-dir", default=".")
    p_spck.add_argument("--specialist", required=True)
    p_spck.add_argument("--action", required=True)
    p_spck.add_argument("--target", required=True)
    p_spck.add_argument("--permission", required=True)
    p_spck.add_argument("--task-id", default=None)

    # M4: task
    p_tk = sub.add_parser("task", help="Ownership-aware specialist task coordination and integration")
    tk_sub = p_tk.add_subparsers(dest="subcommand", required=True)

    p_tkcr = tk_sub.add_parser("create", help="Create a specialist task with file-ownership conflict check")
    p_tkcr.add_argument("--project-dir", default=".")
    p_tkcr.add_argument("--title", required=True)
    p_tkcr.add_argument("--description", required=True)
    p_tkcr.add_argument("--specialist", required=True)
    p_tkcr.add_argument("--owned-file", action="append", required=True)
    p_tkcr.add_argument("--depends-on", action="append", default=[])
    p_tkcr.add_argument("--execution-mode", default="parallel")
    p_tkcr.add_argument("--assigned-by", default="Development-Head")

    p_tkpl = tk_sub.add_parser("plan", help="Compute parallel-safe task execution batches")
    p_tkpl.add_argument("--project-dir", default=".")

    p_tkst = tk_sub.add_parser("start", help="Start a task after dependencies are integrated")
    p_tkst.add_argument("--project-dir", default=".")
    p_tkst.add_argument("--task-id", required=True)

    p_tkho = tk_sub.add_parser("handover", help="Submit structured specialist task handover")
    p_tkho.add_argument("--project-dir", default=".")
    p_tkho.add_argument("--task-id", required=True)
    p_tkho.add_argument("--changes-summary", required=True)
    p_tkho.add_argument("--file-modified", action="append", required=True)
    p_tkho.add_argument("--test-results", required=True)
    p_tkho.add_argument("--handover-id", default=None)
    p_tkho.add_argument("--unresolved-issue", action="append", default=[])

    p_tkin = tk_sub.add_parser("integrate", help="Development-Head verified task integration")
    p_tkin.add_argument("--project-dir", default=".")
    p_tkin.add_argument("--task-id", required=True)
    p_tkin.add_argument("--actor", required=True)
    p_tkin.add_argument("--verify-cmd", required=True)

    p_tkl = tk_sub.add_parser("status", help="Inspect specialist tasks and integration history")
    p_tkl.add_argument("--project-dir", default=".")

    # M5: install, update, uninstall, diag
    p_inst = sub.add_parser("install", help="Staged transactional installation of Holocube core and Four-Zone Storage")
    p_inst.add_argument("--source-dir", default=None)
    p_inst.add_argument("--simulate-fail", action="store_true")

    p_upd = sub.add_parser("update", help="Staged transactional update with customization quarantine and rollback")
    p_upd.add_argument("--source-dir", default=None)
    p_upd.add_argument("--preserve-quarantine", action="store_true")
    p_upd.add_argument("--acknowledge-breaking", action="store_true")
    p_upd.add_argument("--simulate-fail", action="store_true")

    p_uninst = sub.add_parser("uninstall", help="Ownership-aware uninstall preserving company, projects, and backups")
    p_uninst.add_argument("--plan", action="store_true")
    p_uninst.add_argument("--cancel", action="store_true")
    p_uninst.add_argument("--quarantine-modified", action="store_true")
    p_uninst.add_argument("--purge-all", action="store_true")
    p_uninst.add_argument("--ceo-authorized", action="store_true")
    p_uninst.add_argument("--confirm-purge-data", action="store_true")
    p_uninst.add_argument("--ceo-auth-token", default=None)
    p_uninst.add_argument("--ceo-key-file", default=None)

    p_diag = sub.add_parser("diag", help="Strictly read-only diagnostics verifying hashes, schemas, runtimes, and adapters")
    p_diag.add_argument("--project-dir", default=None)

    # M7: dept
    p_dept = sub.add_parser("dept", help="Operationalize all 11 canonical departments under 15-point contracts")
    dept_sub = p_dept.add_subparsers(dest="subcommand", required=True)

    dept_sub.add_parser("list", help="List all 11 canonical departments")

    p_dinsp = dept_sub.add_parser("inspect", help="Inspect full 15-point operating contract for a department")
    p_dinsp.add_argument("--dept", required=True)

    p_dact = dept_sub.add_parser("activate", help="Activate a department after enforcing preconditions and activation gates")
    p_dact.add_argument("--project-dir", default=".")
    p_dact.add_argument("--dept", required=True)
    p_dact.add_argument("--task-id", required=True)
    p_dact.add_argument("--input-ref", action="append", default=[])
    p_dact.add_argument("--trigger-reason", default="authorized_work")
    p_dact.add_argument("--ceo-reopen-maintenance", action="store_true")
    p_dact.add_argument("--ceo-explicit-invoke", action="store_true")
    p_dact.add_argument("--defcon-level", default=None)
    p_dact.add_argument("--committee-member", action="append", default=[])
    p_dact.add_argument("--claim-24-7-monitoring", action="store_true")
    p_dact.add_argument("--telemetry-deployed", action="store_true")

    p_dsub = dept_sub.add_parser("submit-output", help="Validate and record structured departmental outputs")
    p_dsub.add_argument("--project-dir", default=".")
    p_dsub.add_argument("--activity-id", required=True)
    p_dsub.add_argument("--deliverables-json", required=True)
    p_dsub.add_argument("--output-ref", action="append", default=[])
    p_dsub.add_argument("--decision", action="append", default=[])
    p_dsub.add_argument("--unresolved-question", action="append", default=[])
    p_dsub.add_argument("--next-dept", default=None)

    p_dst = dept_sub.add_parser("status", help="Inspect departmental activity records for a project")
    p_dst.add_argument("--project-dir", default=".")

    # M8: workflow
    p_wf = sub.add_parser("workflow", help="End-to-end SDLC orchestration state machine")
    wf_sub = p_wf.add_subparsers(dest="subcommand", required=True)

    p_wcr = wf_sub.add_parser("create", help="Create a coordinated SDLC workflow from a CEO idea")
    p_wcr.add_argument("--project-dir", default=".")
    p_wcr.add_argument("--idea", required=True)
    p_wcr.add_argument("--methodology", default="Iterative")

    p_wrt = wf_sub.add_parser("route", help="Route workflow to a department")
    p_wrt.add_argument("--project-dir", default=".")
    p_wrt.add_argument("--workflow-id", required=True)
    p_wrt.add_argument("--dept", required=True)
    p_wrt.add_argument("--trigger-reason", default="sdlc_routing")
    p_wrt.add_argument("--ceo-reopen-maintenance", action="store_true")
    p_wrt.add_argument("--ceo-explicit-invoke", action="store_true")
    p_wrt.add_argument("--defcon-level", default=None)
    p_wrt.add_argument("--committee-member", action="append", default=[])
    p_wrt.add_argument("--claim-24-7-monitoring", action="store_true")
    p_wrt.add_argument("--telemetry-deployed", action="store_true")

    p_wsh = wf_sub.add_parser("submit-handover", help="Submit and validate departmental handover in workflow")
    p_wsh.add_argument("--project-dir", default=".")
    p_wsh.add_argument("--workflow-id", required=True)
    p_wsh.add_argument("--activity-id", required=True)
    p_wsh.add_argument("--handover-id", required=True)
    p_wsh.add_argument("--deliverables-json", required=True)
    p_wsh.add_argument("--next-dept", default=None)

    p_wqa = wf_sub.add_parser("qa-result", help="Record independent QA verdict")
    p_wqa.add_argument("--project-dir", default=".")
    p_wqa.add_argument("--workflow-id", required=True)
    p_wqa.add_argument("--verdict", required=True)
    p_wqa.add_argument("--summary", required=True)
    p_wqa.add_argument("--defect-title", default=None)

    p_wceo = wf_sub.add_parser("ceo-decision", help="Record explicit CEO decision")
    p_wceo.add_argument("--project-dir", default=".")
    p_wceo.add_argument("--workflow-id", required=True)
    p_wceo.add_argument("--decision", required=True)
    p_wceo.add_argument("--reason", required=True)
    p_wceo.add_argument("--privileged-auth", action="store_true")
    p_wceo.add_argument("--ceo-auth-token", default=None)
    p_wceo.add_argument("--ceo-key-file", default=None)
    p_wceo.add_argument("--fixture-simulated", action="store_true")

    p_wesc = wf_sub.add_parser("escalate", help="Escalate dispute or blocker")
    p_wesc.add_argument("--project-dir", default=".")
    p_wesc.add_argument("--workflow-id", required=True)
    p_wesc.add_argument("--target", required=True)
    p_wesc.add_argument("--reason", required=True)

    p_wpa = wf_sub.add_parser("pause", help="Pause workflow")
    p_wpa.add_argument("--project-dir", default=".")
    p_wpa.add_argument("--workflow-id", required=True)
    p_wpa.add_argument("--reason", required=True)

    p_wre = wf_sub.add_parser("resume", help="Resume paused workflow")
    p_wre.add_argument("--project-dir", default=".")
    p_wre.add_argument("--workflow-id", required=True)
    p_wre.add_argument("--reason", required=True)

    p_win = wf_sub.add_parser("interrupt", help="Mark workflow RECOVERY_REQUIRED after interruption")
    p_win.add_argument("--project-dir", default=".")
    p_win.add_argument("--workflow-id", required=True)
    p_win.add_argument("--reason", required=True)

    p_wrc = wf_sub.add_parser("recover", help="Reconcile and recover interrupted workflow")
    p_wrc.add_argument("--project-dir", default=".")
    p_wrc.add_argument("--workflow-id", required=True)
    p_wrc.add_argument("--reason", required=True)

    p_wca = wf_sub.add_parser("cancel", help="Cancel workflow preserving history")
    p_wca.add_argument("--project-dir", default=".")
    p_wca.add_argument("--workflow-id", required=True)
    p_wca.add_argument("--reason", required=True)

    p_wov = wf_sub.add_parser("overview", help="Plain-English CEO workflow overview")
    p_wov.add_argument("--project-dir", default=".")
    p_wov.add_argument("--workflow-id", required=True)

    # M9: deploy
    p_dep = sub.add_parser("deploy", help="Deployment readiness, non-prod execution, rollback, and Maintenance handover")
    dep_sub = p_dep.add_subparsers(dest="subcommand", required=True)

    p_denv = dep_sub.add_parser("env-register", help="Register environment inventory and secret references")
    p_denv.add_argument("--project-dir", default=".")
    p_denv.add_argument("--env", required=True)
    p_denv.add_argument("--target", required=True)
    p_denv.add_argument("--secret-ref", action="append", default=[])
    p_denv.add_argument("--monitoring-mode", default="manual_checks_only")

    p_drdy = dep_sub.add_parser("readiness", help="Assess deployment readiness, migrations, and backup checkpoint")
    p_drdy.add_argument("--project-dir", default=".")
    p_drdy.add_argument("--env", required=True)
    p_drdy.add_argument("--build-verified", action="store_true")
    p_drdy.add_argument("--secret-ref", action="append", default=[])
    p_drdy.add_argument("--has-migration", action="store_true")
    p_drdy.add_argument("--migration-reversible", action="store_true")
    p_drdy.add_argument("--backup-snapshot-id", default=None)
    p_drdy.add_argument("--rollback-plan", default="")

    p_dexe = dep_sub.add_parser("execute", help="Execute SIRRP-protected non-prod deployment (production strictly CEO-gated)")
    p_dexe.add_argument("--project-dir", default=".")
    p_dexe.add_argument("--release-id", required=True)
    p_dexe.add_argument("--simulate-fail", action="store_true")
    p_dexe.add_argument("--fixture-simulated-approval", action="store_true")
    p_dexe.add_argument("--ceo-auth-token", default=None)
    p_dexe.add_argument("--ceo-key-file", default=None)

    p_dho = dep_sub.add_parser("handover-maintenance", help="Hand over release to Maintenance (keeping Maintenance DORMANT)")
    p_dho.add_argument("--project-dir", default=".")
    p_dho.add_argument("--release-id", required=True)

    # M9: maint
    p_mnt = sub.add_parser("maint", help="Dormant-by-default Maintenance logbook and Planning handover")
    mnt_sub = p_mnt.add_subparsers(dest="subcommand", required=True)

    p_mst = mnt_sub.add_parser("status", help="Read-only Maintenance status inspection")
    p_mst.add_argument("--project-dir", default=".")

    p_mop = mnt_sub.add_parser("open", help="Explicitly reopen Maintenance as CEO")
    p_mop.add_argument("--project-dir", default=".")
    p_mop.add_argument("--ceo-reopen-maintenance", action="store_true")
    p_mop.add_argument("--reason", required=True)

    p_mlg = mnt_sub.add_parser("log", help="Consolidate operational evidence into Maintenance Logbook")
    p_mlg.add_argument("--project-dir", default=".")
    p_mlg.add_argument("--event-id", required=True)
    p_mlg.add_argument("--source", required=True)
    p_mlg.add_argument("--summary", required=True)
    p_mlg.add_argument("--affected-version", action="append", default=[])
    p_mlg.add_argument("--security-ref", default=None)

    p_mho = mnt_sub.add_parser("handover-planning", help="Forward consolidated evidence to Planning")
    p_mho.add_argument("--project-dir", default=".")
    p_mho.add_argument("--summary", required=True)
    p_mho.add_argument("--authorizes-implementation", action="store_true")
    p_mho.add_argument("--prioritizes-features", action="store_true")

    p_mcl = mnt_sub.add_parser("close", help="Close Maintenance and return to DORMANT state")
    p_mcl.add_argument("--project-dir", default=".")
    p_mcl.add_argument("--reason", required=True)

    # M9: secops
    p_sec = sub.add_parser("secops", help="10-state SecOps incident lifecycle and DEFCON governance")
    sec_sub = p_sec.add_subparsers(dest="subcommand", required=True)

    p_scr = sec_sub.add_parser("create", help="Create a SecOps security incident")
    p_scr.add_argument("--project-dir", default=".")
    p_scr.add_argument("--severity", required=True)
    p_scr.add_argument("--summary", required=True)
    p_scr.add_argument("--evidence-ref", action="append", default=[])
    p_scr.add_argument("--committee-member", action="append", default=[])
    p_scr.add_argument("--monitoring-mode", default="manual_scheduled_check")
    p_scr.add_argument("--telemetry-deployed", action="store_true")
    p_scr.add_argument("--shared-dependency-expansion", action="store_true")

    p_str = sec_sub.add_parser("transition", help="Advance SecOps incident along the 10-state lifecycle")
    p_str.add_argument("--project-dir", default=".")
    p_str.add_argument("--incident-id", required=True)
    p_str.add_argument("--to-state", required=True)
    p_str.add_argument("--actor", required=True)
    p_str.add_argument("--reason", required=True)
    p_str.add_argument("--ceo-explicit-invoke-todd", action="store_true")
    p_str.add_argument("--verified-by-qa", action="store_true")
    p_str.add_argument("--verified-by-secops", action="store_true")
    p_str.add_argument("--implementer-dept", default=None)

    p_sst = sec_sub.add_parser("status", help="Inspect SecOps incidents and DEFCON posture")
    p_sst.add_argument("--project-dir", default=".")

    # M3: skill
    p_sk = sub.add_parser("skill", help="Reusable skills discovery, validation, loading, update, and promotion")
    sk_sub = p_sk.add_subparsers(dest="subcommand", required=True)

    p_sdis = sk_sub.add_parser("discover", help="Discover skills across GLOBAL, PROJECT, and PLATFORM scopes")
    p_sdis.add_argument("--project-dir", default=None)

    p_sval = sk_sub.add_parser("validate", help="Validate skill manifest schema, injection safety, and deps")
    p_sval.add_argument("--skill-file", required=True)
    p_sval.add_argument("--project-dir", default=None)

    p_sld = sk_sub.add_parser("load", help="Load and check skill eligibility for department")
    p_sld.add_argument("--project-dir", default=".")
    p_sld.add_argument("--skill-id", required=True)
    p_sld.add_argument("--dept", required=True)

    p_sreg = sk_sub.add_parser("register", help="Register a PROJECT skill manifest")
    p_sreg.add_argument("--project-dir", default=".")
    p_sreg.add_argument("--skill-file", required=True)

    p_sdea = sk_sub.add_parser("deactivate", help="Deactivate a project skill")
    p_sdea.add_argument("--project-dir", default=".")
    p_sdea.add_argument("--skill-id", required=True)

    p_supd = sk_sub.add_parser("update", help="Update a project skill under SIRRP checkpoint")
    p_supd.add_argument("--project-dir", default=".")
    p_supd.add_argument("--skill-id", required=True)
    p_supd.add_argument("--skill-file", required=True)

    p_spro = sk_sub.add_parser("promote", help="Promote a PROJECT skill to GLOBAL scope (requires CEO auth)")
    p_spro.add_argument("--project-dir", default=".")
    p_spro.add_argument("--skill-id", required=True)
    p_spro.add_argument("--ceo-authorized", action="store_true")

    # Declare future M2-M5 commands so they fail honestly with exit 30
    cli_contract = load_file_strict(_schemas_dir() / "cli-contract.json")
    for cmd_name, cmd_meta in cli_contract["commands"].items():
        if not cmd_meta["currently_implemented"]:
            p_future = sub.add_parser(cmd_name, help=f"[{cmd_meta['implemented_in_milestone']}] {cmd_meta['description']}")
            p_future.add_argument("rest", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    cmd = args.command
    as_json = bool(args.json)
    full_cmd = f"{cmd} {args.subcommand}" if hasattr(args, "subcommand") else cmd

    try:
        cmd_spec = cli_contract["commands"].get(cmd)
        if cmd_spec and not cmd_spec["currently_implemented"]:
            milestone = cmd_spec["implemented_in_milestone"]
            cur_ms = load_file_strict(_repo_root() / "core" / "version.json")["current_milestone"]
            raise HolocubeError(
                error_code="MILESTONE_NOT_YET_IMPLEMENTED",
                message=f"Command '{cmd}' is scheduled for Milestone {milestone} and is not implemented in {cur_ms}.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="NOT_STARTED",
                verification_level="NOT_TESTED",
                ceo_brief=CeoBrief(
                    what_happened=f"The '{cmd}' command was invoked during Milestone {cur_ms}.",
                    why_holocube_stopped=f"'{cmd}' belongs to Milestone {milestone} and has not been built yet.",
                    risk_if_ignored="Pretending an unbuilt command succeeded would violate Holocube truthfulness.",
                    action_required=f"Wait until Milestone {milestone} is authorized and implemented.",
                ),
            )

        if cmd == "version":
            v_data = load_file_strict(_repo_root() / "core" / "version.json")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=v_data,
            )
        elif cmd == "env":
            env_data = detect_runtimes(_schemas_dir() / "runtime-compatibility.json")
            if args.probe_dir:
                env_data["write_probe"] = _run_probe_dir(Path(args.probe_dir))
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=env_data,
            )
        elif cmd == "parse-strict-json":
            if args.input_path == "-":
                parsed = loads_strict(sys.stdin.read())
                source_label = "<stdin>"
            else:
                p = Path(args.input_path)
                parsed = load_file_strict(p)
                source_label = str(p)
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data={"source": source_label, "parsed_type": type(parsed).__name__, "value": parsed},
            )
        elif cmd == "validate-schema":
            schema_arg = args.schema
            candidate = Path(schema_arg)
            if not candidate.exists():
                candidate = _schemas_dir() / (schema_arg if schema_arg.endswith(".schema.json") else f"{schema_arg}.schema.json")
            if not candidate.exists():
                raise HolocubeError(
                    error_code="SCHEMA_NOT_FOUND",
                    message=f"Schema {schema_arg!r} not found.",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened=f"Could not locate schema '{schema_arg}'.",
                        why_holocube_stopped="Validation cannot run without the target schema.",
                        risk_if_ignored="Invalid documents could go unchecked.",
                        action_required="Pass a valid schema name from core/schemas/ or an explicit schema file path.",
                    ),
                )
            schema_obj = load_file_strict(candidate)
            doc_obj = load_file_strict(Path(args.input))
            schema_name = candidate.name.removesuffix(".schema.json")
            errs = validate_against_schema(doc_obj, schema_obj, schema_name=schema_name)
            if errs:
                raise HolocubeError(
                    error_code="SCHEMA_VALIDATION_FAILED",
                    message="; ".join(errs),
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened=f"Document '{Path(args.input).name}' failed '{schema_name}' schema validation.",
                        why_holocube_stopped="Required fields, types, or conditional rules were violated.",
                        risk_if_ignored="Malformed data could break downstream engineering workflows.",
                        action_required="Fix the reported schema violations and re-run validation.",
                    ),
                )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data={"schema": candidate.name, "input": args.input, "valid": True},
            )
        elif cmd == "validate-path":
            vp = validate_path(
                args.target,
                args.root,
                allow_unc=bool(args.allow_unc),
                forbid_engine_repo=bool(args.forbid_engine_repo),
                allow_case_collision=bool(args.allow_case_collision),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="STRUCTURALLY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=vp.to_dict(),
            )
        elif cmd == "project":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "init":
                res = init_project(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    project_name=args.name,
                    version_label=args.version_label,
                    classification=args.classification,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "status":
                res = get_project_status(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "attach":
                res = attach_project(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "new-version":
                res = create_new_version(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_label=args.version_label,
                    inherit_decisions=args.inherit_decision,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
            elif sc == "migrate":
                res = migrate_project(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "INTEGRITY_VERIFIED"
            else:
                raise ValueError(f"Unhandled project subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level=ver_lvl,
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "ledger":
            hc_home = resolve_holocube_home(args.holocube_home)
            pdir, meta = load_project_identity(args.project_dir)
            z3 = zone3_project_dir(hc_home, meta["project_slug"], meta["project_id"])
            sc = args.subcommand
            if sc == "append":
                ev_payload = loads_strict(args.payload_json)
                if not isinstance(ev_payload, dict):
                    raise HolocubeError(
                        error_code="INVALID_PAYLOAD_TYPE",
                        message="--payload-json must be a JSON object.",
                        exit_code=EXIT_VALIDATION_FAILED,
                        ceo_brief=CeoBrief(
                            what_happened="Ledger event payload was not a JSON object.",
                            why_holocube_stopped="Event payloads must be key-value JSON objects.",
                            risk_if_ignored="Malformed event data.",
                            action_required="Pass a JSON object such as '{}'.",
                        ),
                    )
                res = append_event(
                    z3,
                    worktree=str(pdir),
                    version_id=meta["version_id"],
                    actor_department=args.dept,
                    event_type=args.event_type,
                    summary=args.summary,
                    payload=ev_payload,
                    event_id=args.event_id,
                    project_dir=pdir,
                )
            elif sc == "verify":
                v = verify_ledger(z3 / "ledger")
                res = {k: v[k] for k in ("event_count", "last_seq", "last_entry_sha256", "imported_snapshot_state")}
            elif sc == "sync":
                res = sync_snapshot(z3, pdir, quarantine_diverged=bool(args.quarantine_diverged))
            elif sc == "rebuild-views":
                res = rebuild_views(z3, worktree=str(pdir))
            elif sc == "lock-inspect":
                res = inspect_ledger_lock(z3 / "ledger")
            elif sc == "recover-tail":
                res = recover_torn_tail(z3, worktree=str(pdir))
            elif sc == "import-snapshot":
                res = import_snapshot(z3, pdir, reconcile_accept=bool(args.reconcile_accept))
            else:
                raise ValueError(f"Unhandled ledger subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "handover":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = handover_create(project_dir=args.project_dir, holocube_home=hc_home, input_json_path=args.input)
            elif sc == "validate":
                res = handover_validate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    input_path=args.input,
                )
            elif sc == "revise":
                res = handover_revise(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    input_json_path=args.input,
                )
            elif sc == "accept":
                res = handover_accept(project_dir=args.project_dir, holocube_home=hc_home, handover_id=args.handover_id)
            elif sc == "acknowledge":
                res = handover_acknowledge(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    note=args.note,
                )
            elif sc == "mega-prompt":
                res = handover_mega_prompt(
                    project_dir=args.project_dir,
                    handover_id=args.handover_id,
                    handover_type=args.handover_type,
                    assumptions=args.assumption,
                    recommendations=args.recommendation,
                )
            elif sc == "status":
                res = handover_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled handover subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "guard":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "check":
                res = guard_check(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    scope=args.scope,
                    target_project_id=args.target_project_id,
                )
            elif sc == "set-mode":
                res = guard_set_mode(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    mode=args.mode,
                    ceo_authorized=bool(args.ceo_authorized),
                    reason=args.reason,
                )
            elif sc == "approve":
                res = guard_approve(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    scope=args.scope,
                    action=args.action,
                    reason=args.reason,
                    ceo_authorized=bool(args.ceo_authorized),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                )
            elif sc == "snapshot-tree":
                res = guard_snapshot_tree(project_dir=args.project_dir)
            elif sc == "verify-tree-unchanged":
                res = guard_verify_tree_unchanged(project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "status":
                res = guard_status(project_dir=args.project_dir)
            elif sc == "exec-checked":
                argv_raw = list(args.cmd_argv)
                if argv_raw and argv_raw[0] == "--":
                    argv_raw = argv_raw[1:]
                res = guard_exec_checked(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    command_argv=argv_raw,
                    scope=args.scope,
                )
            else:
                raise ValueError(f"Unhandled guard subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "version-branch":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = version_branch_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_label=args.version_label,
                    parent_version_id=args.parent_version_id,
                    branch_name=args.branch_name,
                    inherit_decisions=args.inherit_decision,
                    create_git_branch=not bool(args.no_git_branch),
                    checkout_branch=bool(args.checkout),
                    worktree_path=args.worktree_path,
                )
            elif sc == "list":
                res = version_branch_list(project_dir=args.project_dir)
            elif sc == "switch":
                res = version_branch_switch(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                )
            elif sc == "set-status":
                res = version_branch_set_status(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                    status=args.status,
                    reason=args.reason,
                )
            elif sc == "compare":
                res = version_branch_compare(
                    project_dir=args.project_dir,
                    from_version_id=args.from_version,
                    to_version_id=args.to_version,
                )
            elif sc == "security-maint":
                res = version_branch_security_maint(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                    summary=args.summary,
                    severity=args.severity,
                    backport_of_version_id=args.backport_of,
                )
            else:
                raise ValueError(f"Unhandled version-branch subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "specialist":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "list":
                res = specialist_list()
            elif sc == "check":
                res = specialist_check(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    specialist=args.specialist,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    task_id=args.task_id,
                )
            else:
                raise ValueError(f"Unhandled specialist subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "task":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = task_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    title=args.title,
                    description=args.description,
                    specialist=args.specialist,
                    owned_files=args.owned_file,
                    depends_on=args.depends_on,
                    execution_mode=args.execution_mode,
                    assigned_by=args.assigned_by,
                )
            elif sc == "plan":
                res = task_plan(project_dir=args.project_dir)
            elif sc == "start":
                res = task_start(project_dir=args.project_dir, holocube_home=hc_home, task_id=args.task_id)
            elif sc == "handover":
                res = task_handover(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    task_id=args.task_id,
                    changes_summary=args.changes_summary,
                    files_modified=args.file_modified,
                    test_results=args.test_results,
                    handover_id=args.handover_id,
                    unresolved_issues=args.unresolved_issue,
                )
            elif sc == "integrate":
                res = task_integrate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    task_id=args.task_id,
                    actor=args.actor,
                    verify_cmd=args.verify_cmd,
                )
            elif sc == "status":
                res = task_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled task subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "install":
            res = holocube_install(
                holocube_home=args.holocube_home,
                source_dir=args.source_dir,
                simulate_fail=bool(args.simulate_fail),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "update":
            res = holocube_update(
                holocube_home=args.holocube_home,
                source_dir=args.source_dir,
                preserve_quarantine=bool(args.preserve_quarantine),
                acknowledge_breaking=bool(args.acknowledge_breaking),
                simulate_fail=bool(args.simulate_fail),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "uninstall":
            res = holocube_uninstall(
                holocube_home=args.holocube_home,
                plan_only=bool(args.plan),
                cancel=bool(args.cancel),
                quarantine_modified=bool(args.quarantine_modified),
                purge_all=bool(args.purge_all),
                ceo_authorized=bool(args.ceo_authorized),
                confirm_purge_data=bool(args.confirm_purge_data),
                ceo_auth_token=args.ceo_auth_token,
                ceo_key_file=args.ceo_key_file,
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "diag":
            res = holocube_diag(
                holocube_home=args.holocube_home,
                project_dir=args.project_dir,
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "dept":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "list":
                res = dept_list()
            elif sc == "inspect":
                res = dept_inspect(dept=args.dept)
            elif sc == "activate":
                res = dept_activate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    task_id=args.task_id,
                    input_refs=args.input_ref,
                    trigger_reason=args.trigger_reason,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    ceo_explicit_invoke=bool(args.ceo_explicit_invoke),
                    defcon_level=args.defcon_level,
                    committee_members=args.committee_member,
                    claim_24_7_monitoring=bool(args.claim_24_7_monitoring),
                    telemetry_deployed=bool(args.telemetry_deployed),
                )
            elif sc == "submit-output":
                res = dept_submit_output(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    activity_id=args.activity_id,
                    deliverables_json=args.deliverables_json,
                    output_refs=args.output_ref,
                    decisions=args.decision,
                    unresolved_questions=args.unresolved_question,
                    next_dept=args.next_dept,
                )
            elif sc == "status":
                res = dept_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled dept subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "workflow":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = workflow_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    idea_summary=args.idea,
                    methodology=args.methodology,
                )
            elif sc == "route":
                res = workflow_route(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    dept=args.dept,
                    trigger_reason=args.trigger_reason,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    ceo_explicit_invoke=bool(args.ceo_explicit_invoke),
                    defcon_level=args.defcon_level,
                    committee_members=args.committee_member,
                    claim_24_7_monitoring=bool(args.claim_24_7_monitoring),
                    telemetry_deployed=bool(args.telemetry_deployed),
                )
            elif sc == "submit-handover":
                res = workflow_submit_handover(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    activity_id=args.activity_id,
                    handover_id=args.handover_id,
                    deliverables_json=args.deliverables_json,
                    next_dept=args.next_dept,
                )
            elif sc == "qa-result":
                res = workflow_qa_result(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    verdict=args.verdict,
                    summary=args.summary,
                    defect_title=args.defect_title,
                )
            elif sc == "ceo-decision":
                res = workflow_ceo_decision(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    decision=args.decision,
                    reason=args.reason,
                    privileged_auth=bool(args.privileged_auth),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                    fixture_simulated=bool(args.fixture_simulated),
                )
            elif sc == "escalate":
                res = workflow_escalate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    target=args.target,
                    reason=args.reason,
                )
            elif sc == "pause":
                res = workflow_pause(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "resume":
                res = workflow_resume(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "interrupt":
                res = workflow_interrupt(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "recover":
                res = workflow_recover(project_dir=args.project_dir, holocube_home=hc_home, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "cancel":
                res = workflow_cancel(project_dir=args.project_dir, holocube_home=hc_home, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "overview":
                res = workflow_overview(project_dir=args.project_dir, workflow_id=args.workflow_id)
            else:
                raise ValueError(f"Unhandled workflow subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "deploy":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "env-register":
                res = deploy_env_register(
                    project_dir=args.project_dir,
                    environment=args.env,
                    target_descriptor=args.target,
                    required_secret_refs=args.secret_ref,
                    monitoring_mode=args.monitoring_mode,
                )
            elif sc == "readiness":
                res = deploy_readiness(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    environment=args.env,
                    build_verified=bool(args.build_verified),
                    provided_secret_refs=args.secret_ref,
                    has_migration=bool(args.has_migration),
                    migration_reversible=bool(args.migration_reversible),
                    backup_snapshot_id=args.backup_snapshot_id,
                    rollback_plan=args.rollback_plan,
                )
            elif sc == "execute":
                res = deploy_execute(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    release_id=args.release_id,
                    simulate_fail=bool(args.simulate_fail),
                    fixture_simulated_approval=bool(args.fixture_simulated_approval),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                )
            elif sc == "handover-maintenance":
                res = deploy_handover_maintenance(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    release_id=args.release_id,
                )
            else:
                raise ValueError(f"Unhandled deploy subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "maint":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "status":
                res = maint_status(project_dir=args.project_dir)
            elif sc == "open":
                res = maint_open(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    reason=args.reason,
                )
            elif sc == "log":
                res = maint_log(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    event_id=args.event_id,
                    source=args.source,
                    summary=args.summary,
                    affected_versions=args.affected_version,
                    security_ref=args.security_ref,
                )
            elif sc == "handover-planning":
                res = maint_handover_planning(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    summary=args.summary,
                    authorizes_implementation=bool(args.authorizes_implementation),
                    prioritizes_features=bool(args.prioritizes_features),
                )
            elif sc == "close":
                res = maint_close(project_dir=args.project_dir, holocube_home=hc_home, reason=args.reason)
            else:
                raise ValueError(f"Unhandled maint subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "secops":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = secops_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    severity=args.severity,
                    summary=args.summary,
                    evidence_refs=args.evidence_ref,
                    committee_members=args.committee_member,
                    monitoring_mode=args.monitoring_mode,
                    telemetry_deployed=bool(args.telemetry_deployed),
                    shared_dependency_expansion=bool(args.shared_dependency_expansion),
                )
            elif sc == "transition":
                res = secops_transition(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    incident_id=args.incident_id,
                    to_state=args.to_state,
                    actor=args.actor,
                    reason=args.reason,
                    ceo_explicit_invoke_todd=bool(args.ceo_explicit_invoke_todd),
                    verified_by_qa=bool(args.verified_by_qa),
                    verified_by_secops=bool(args.verified_by_secops),
                    implementer_dept=args.implementer_dept,
                )
            elif sc == "status":
                res = secops_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled secops subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "skill":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "discover":
                res = skill_discover(project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "validate":
                res = skill_validate(skill_path=args.skill_file, project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "load":
                res = skill_load(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    requesting_dept=args.dept,
                )
            elif sc == "register":
                res = skill_register(project_dir=args.project_dir, holocube_home=hc_home, skill_json_path=args.skill_file)
            elif sc == "deactivate":
                res = skill_deactivate(project_dir=args.project_dir, holocube_home=hc_home, skill_id=args.skill_id)
            elif sc == "update":
                res = skill_update(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    skill_json_path=args.skill_file,
                )
            elif sc == "promote":
                res = skill_promote(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    ceo_authorized=bool(args.ceo_authorized),
                )
            else:
                raise ValueError(f"Unhandled skill subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "backup":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = create_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    trigger=args.trigger,
                    pin=True if args.pin else None,
                    scope=args.scope,
                    idempotency_key=args.idempotency_key,
                    include_git_bundle=not bool(args.no_git_bundle),
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "verify":
                res = verify_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                    anchor_file=args.anchor_file,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "list":
                res = list_backups(project_dir=args.project_dir, holocube_home=hc_home)
                ver_lvl = "STRUCTURALLY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "anchor":
                res = export_anchor(project_dir=args.project_dir, holocube_home=hc_home, export_path=args.export)
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "test-restore":
                res = test_restore_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                    verify_cmd=args.verify_cmd,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "restore":
                res = restore_backup(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            elif sc == "prune":
                res = prune_backups(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    keep_routine=args.keep_routine,
                    confirm=bool(args.confirm),
                )
                ver_lvl = "INTEGRITY_VERIFIED"
                cert = "NOT_APPLICABLE"
            else:
                raise ValueError(f"Unhandled backup subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level=ver_lvl,
                certification_status=cert,
                data=res,
            )
        elif cmd == "sirrp":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            cert = "NOT_APPLICABLE"
            if sc == "begin":
                res, cert = sirrp_begin(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    op_class=args.op_class,
                    summary=args.summary,
                    steps=args.step,
                    idempotency=args.idempotency,
                    tx_id=args.tx_id,
                    snapshot_id=args.snapshot_id,
                    waive_external_backup=bool(args.waive_external_backup),
                    waiver_reason=args.waiver_reason,
                )
            elif sc == "step":
                res = sirrp_step(
                    project_dir=args.project_dir,
                    tx_id=args.tx_id,
                    step_id=args.step_id,
                    phase=args.phase,
                    irreversible_effects=args.irreversible_effect,
                )
            elif sc == "monitor":
                res = sirrp_monitor(
                    project_dir=args.project_dir,
                    used_tokens=args.used_tokens,
                    max_tokens=args.max_tokens,
                    elapsed_sec=args.elapsed_sec,
                    max_sec=args.max_sec,
                )
            elif sc == "safe-stop":
                res = sirrp_safe_stop(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    tx_id=args.tx_id,
                    reason=args.reason,
                )
            elif sc == "resume":
                res = sirrp_resume(project_dir=args.project_dir, tx_id=args.tx_id)
            elif sc == "abort":
                res = sirrp_abort(project_dir=args.project_dir, holocube_home=hc_home, tx_id=args.tx_id)
            elif sc == "end":
                res = sirrp_end(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    tx_id=args.tx_id,
                    verify_cmd=args.verify_cmd,
                )
            elif sc == "reconcile":
                res = sirrp_reconcile(project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "status":
                res = sirrp_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled sirrp subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status=cert,
                data=res,
            )
        elif cmd == "recover":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "inspect":
                res = recover_inspect(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    tx_id=args.tx_id,
                    db_sqlite=args.db_sqlite,
                    deployment_state=args.deployment_state,
                )
            elif sc == "rollback":
                res = recover_rollback(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    tx_id=args.tx_id,
                    verify_cmd=args.verify_cmd,
                    db_sqlite=args.db_sqlite,
                    deployment_state=args.deployment_state,
                    confirm_uncertain=bool(args.confirm_uncertain),
                    simulate_fail=bool(args.simulate_fail),
                )
            elif sc == "forward":
                res = recover_forward(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    tx_id=args.tx_id,
                    verify_cmd=args.verify_cmd,
                    confirm_uncertain=bool(args.confirm_uncertain),
                    simulate_fail=bool(args.simulate_fail),
                )
            elif sc == "restore":
                res = recover_restore(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    snapshot_id=args.snapshot_id,
                    verify_cmd=args.verify_cmd,
                    clear_quarantine=bool(args.clear_quarantine),
                )
            else:
                raise ValueError(f"Unhandled recover subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "handover":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = handover_create(project_dir=args.project_dir, holocube_home=hc_home, input_json_path=args.input)
            elif sc == "validate":
                res = handover_validate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    input_path=args.input,
                )
            elif sc == "revise":
                res = handover_revise(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    input_json_path=args.input,
                )
            elif sc == "accept":
                res = handover_accept(project_dir=args.project_dir, holocube_home=hc_home, handover_id=args.handover_id)
            elif sc == "acknowledge":
                res = handover_acknowledge(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    handover_id=args.handover_id,
                    note=args.note,
                )
            elif sc == "mega-prompt":
                res = handover_mega_prompt(
                    project_dir=args.project_dir,
                    handover_id=args.handover_id,
                    handover_type=args.handover_type,
                    assumptions=args.assumption,
                    recommendations=args.recommendation,
                )
            elif sc == "status":
                res = handover_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled handover subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "guard":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "check":
                res = guard_check(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    scope=args.scope,
                    target_project_id=args.target_project_id,
                )
            elif sc == "set-mode":
                res = guard_set_mode(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    mode=args.mode,
                    ceo_authorized=bool(args.ceo_authorized),
                    reason=args.reason,
                )
            elif sc == "approve":
                res = guard_approve(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    scope=args.scope,
                    action=args.action,
                    reason=args.reason,
                    ceo_authorized=bool(args.ceo_authorized),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                )
            elif sc == "snapshot-tree":
                res = guard_snapshot_tree(project_dir=args.project_dir)
            elif sc == "verify-tree-unchanged":
                res = guard_verify_tree_unchanged(project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "status":
                res = guard_status(project_dir=args.project_dir)
            elif sc == "exec-checked":
                argv_raw = list(args.cmd_argv)
                if argv_raw and argv_raw[0] == "--":
                    argv_raw = argv_raw[1:]
                res = guard_exec_checked(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    command_argv=argv_raw,
                    scope=args.scope,
                )
            else:
                raise ValueError(f"Unhandled guard subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "version-branch":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = version_branch_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_label=args.version_label,
                    parent_version_id=args.parent_version_id,
                    branch_name=args.branch_name,
                    inherit_decisions=args.inherit_decision,
                    create_git_branch=not bool(args.no_git_branch),
                    checkout_branch=bool(args.checkout),
                    worktree_path=args.worktree_path,
                )
            elif sc == "list":
                res = version_branch_list(project_dir=args.project_dir)
            elif sc == "switch":
                res = version_branch_switch(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                )
            elif sc == "set-status":
                res = version_branch_set_status(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                    status=args.status,
                    reason=args.reason,
                )
            elif sc == "compare":
                res = version_branch_compare(
                    project_dir=args.project_dir,
                    from_version_id=args.from_version,
                    to_version_id=args.to_version,
                )
            elif sc == "security-maint":
                res = version_branch_security_maint(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    version_id=args.version_id,
                    summary=args.summary,
                    severity=args.severity,
                    backport_of_version_id=args.backport_of,
                )
            else:
                raise ValueError(f"Unhandled version-branch subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "specialist":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "list":
                res = specialist_list()
            elif sc == "check":
                res = specialist_check(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    specialist=args.specialist,
                    action=args.action,
                    target_resource=args.target,
                    permission=args.permission,
                    task_id=args.task_id,
                )
            else:
                raise ValueError(f"Unhandled specialist subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "task":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = task_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    title=args.title,
                    description=args.description,
                    specialist=args.specialist,
                    owned_files=args.owned_file,
                    depends_on=args.depends_on,
                    execution_mode=args.execution_mode,
                    assigned_by=args.assigned_by,
                )
            elif sc == "plan":
                res = task_plan(project_dir=args.project_dir)
            elif sc == "start":
                res = task_start(project_dir=args.project_dir, holocube_home=hc_home, task_id=args.task_id)
            elif sc == "handover":
                res = task_handover(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    task_id=args.task_id,
                    changes_summary=args.changes_summary,
                    files_modified=args.file_modified,
                    test_results=args.test_results,
                    handover_id=args.handover_id,
                    unresolved_issues=args.unresolved_issue,
                )
            elif sc == "integrate":
                res = task_integrate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    task_id=args.task_id,
                    actor=args.actor,
                    verify_cmd=args.verify_cmd,
                )
            elif sc == "status":
                res = task_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled task subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "install":
            res = holocube_install(
                holocube_home=args.holocube_home,
                source_dir=args.source_dir,
                simulate_fail=bool(args.simulate_fail),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "update":
            res = holocube_update(
                holocube_home=args.holocube_home,
                source_dir=args.source_dir,
                preserve_quarantine=bool(args.preserve_quarantine),
                acknowledge_breaking=bool(args.acknowledge_breaking),
                simulate_fail=bool(args.simulate_fail),
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "uninstall":
            res = holocube_uninstall(
                holocube_home=args.holocube_home,
                plan_only=bool(args.plan),
                cancel=bool(args.cancel),
                quarantine_modified=bool(args.quarantine_modified),
                purge_all=bool(args.purge_all),
                ceo_authorized=bool(args.ceo_authorized),
                confirm_purge_data=bool(args.confirm_purge_data),
                ceo_auth_token=args.ceo_auth_token,
                ceo_key_file=args.ceo_key_file,
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "diag":
            res = holocube_diag(
                holocube_home=args.holocube_home,
                project_dir=args.project_dir,
            )
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "dept":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "list":
                res = dept_list()
            elif sc == "inspect":
                res = dept_inspect(dept=args.dept)
            elif sc == "activate":
                res = dept_activate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    dept=args.dept,
                    task_id=args.task_id,
                    input_refs=args.input_ref,
                    trigger_reason=args.trigger_reason,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    ceo_explicit_invoke=bool(args.ceo_explicit_invoke),
                    defcon_level=args.defcon_level,
                    committee_members=args.committee_member,
                    claim_24_7_monitoring=bool(args.claim_24_7_monitoring),
                    telemetry_deployed=bool(args.telemetry_deployed),
                )
            elif sc == "submit-output":
                res = dept_submit_output(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    activity_id=args.activity_id,
                    deliverables_json=args.deliverables_json,
                    output_refs=args.output_ref,
                    decisions=args.decision,
                    unresolved_questions=args.unresolved_question,
                    next_dept=args.next_dept,
                )
            elif sc == "status":
                res = dept_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled dept subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "workflow":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = workflow_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    idea_summary=args.idea,
                    methodology=args.methodology,
                )
            elif sc == "route":
                res = workflow_route(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    dept=args.dept,
                    trigger_reason=args.trigger_reason,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    ceo_explicit_invoke=bool(args.ceo_explicit_invoke),
                    defcon_level=args.defcon_level,
                    committee_members=args.committee_member,
                    claim_24_7_monitoring=bool(args.claim_24_7_monitoring),
                    telemetry_deployed=bool(args.telemetry_deployed),
                )
            elif sc == "submit-handover":
                res = workflow_submit_handover(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    activity_id=args.activity_id,
                    handover_id=args.handover_id,
                    deliverables_json=args.deliverables_json,
                    next_dept=args.next_dept,
                )
            elif sc == "qa-result":
                res = workflow_qa_result(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    verdict=args.verdict,
                    summary=args.summary,
                    defect_title=args.defect_title,
                )
            elif sc == "ceo-decision":
                res = workflow_ceo_decision(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    decision=args.decision,
                    reason=args.reason,
                    privileged_auth=bool(args.privileged_auth),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                    fixture_simulated=bool(args.fixture_simulated),
                )
            elif sc == "escalate":
                res = workflow_escalate(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    workflow_id=args.workflow_id,
                    target=args.target,
                    reason=args.reason,
                )
            elif sc == "pause":
                res = workflow_pause(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "resume":
                res = workflow_resume(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "interrupt":
                res = workflow_interrupt(project_dir=args.project_dir, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "recover":
                res = workflow_recover(project_dir=args.project_dir, holocube_home=hc_home, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "cancel":
                res = workflow_cancel(project_dir=args.project_dir, holocube_home=hc_home, workflow_id=args.workflow_id, reason=args.reason)
            elif sc == "overview":
                res = workflow_overview(project_dir=args.project_dir, workflow_id=args.workflow_id)
            else:
                raise ValueError(f"Unhandled workflow subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "deploy":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "env-register":
                res = deploy_env_register(
                    project_dir=args.project_dir,
                    environment=args.env,
                    target_descriptor=args.target,
                    required_secret_refs=args.secret_ref,
                    monitoring_mode=args.monitoring_mode,
                )
            elif sc == "readiness":
                res = deploy_readiness(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    environment=args.env,
                    build_verified=bool(args.build_verified),
                    provided_secret_refs=args.secret_ref,
                    has_migration=bool(args.has_migration),
                    migration_reversible=bool(args.migration_reversible),
                    backup_snapshot_id=args.backup_snapshot_id,
                    rollback_plan=args.rollback_plan,
                )
            elif sc == "execute":
                res = deploy_execute(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    release_id=args.release_id,
                    simulate_fail=bool(args.simulate_fail),
                    fixture_simulated_approval=bool(args.fixture_simulated_approval),
                    ceo_auth_token=args.ceo_auth_token,
                    ceo_key_file=args.ceo_key_file,
                )
            elif sc == "handover-maintenance":
                res = deploy_handover_maintenance(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    release_id=args.release_id,
                )
            else:
                raise ValueError(f"Unhandled deploy subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "maint":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "status":
                res = maint_status(project_dir=args.project_dir)
            elif sc == "open":
                res = maint_open(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    ceo_reopen_maintenance=bool(args.ceo_reopen_maintenance),
                    reason=args.reason,
                )
            elif sc == "log":
                res = maint_log(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    event_id=args.event_id,
                    source=args.source,
                    summary=args.summary,
                    affected_versions=args.affected_version,
                    security_ref=args.security_ref,
                )
            elif sc == "handover-planning":
                res = maint_handover_planning(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    summary=args.summary,
                    authorizes_implementation=bool(args.authorizes_implementation),
                    prioritizes_features=bool(args.prioritizes_features),
                )
            elif sc == "close":
                res = maint_close(project_dir=args.project_dir, holocube_home=hc_home, reason=args.reason)
            else:
                raise ValueError(f"Unhandled maint subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "secops":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "create":
                res = secops_create(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    severity=args.severity,
                    summary=args.summary,
                    evidence_refs=args.evidence_ref,
                    committee_members=args.committee_member,
                    monitoring_mode=args.monitoring_mode,
                    telemetry_deployed=bool(args.telemetry_deployed),
                    shared_dependency_expansion=bool(args.shared_dependency_expansion),
                )
            elif sc == "transition":
                res = secops_transition(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    incident_id=args.incident_id,
                    to_state=args.to_state,
                    actor=args.actor,
                    reason=args.reason,
                    ceo_explicit_invoke_todd=bool(args.ceo_explicit_invoke_todd),
                    verified_by_qa=bool(args.verified_by_qa),
                    verified_by_secops=bool(args.verified_by_secops),
                    implementer_dept=args.implementer_dept,
                )
            elif sc == "status":
                res = secops_status(project_dir=args.project_dir)
            else:
                raise ValueError(f"Unhandled secops subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        elif cmd == "skill":
            hc_home = resolve_holocube_home(args.holocube_home)
            sc = args.subcommand
            if sc == "discover":
                res = skill_discover(project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "validate":
                res = skill_validate(skill_path=args.skill_file, project_dir=args.project_dir, holocube_home=hc_home)
            elif sc == "load":
                res = skill_load(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    requesting_dept=args.dept,
                )
            elif sc == "register":
                res = skill_register(project_dir=args.project_dir, holocube_home=hc_home, skill_json_path=args.skill_file)
            elif sc == "deactivate":
                res = skill_deactivate(project_dir=args.project_dir, holocube_home=hc_home, skill_id=args.skill_id)
            elif sc == "update":
                res = skill_update(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    skill_json_path=args.skill_file,
                )
            elif sc == "promote":
                res = skill_promote(
                    project_dir=args.project_dir,
                    holocube_home=hc_home,
                    skill_id=args.skill_id,
                    ceo_authorized=bool(args.ceo_authorized),
                )
            else:
                raise ValueError(f"Unhandled skill subcommand {sc}")
            payload = build_success_payload(
                command=full_cmd,
                execution_outcome="COMPLETED",
                verification_level="INTEGRITY_VERIFIED",
                certification_status="NOT_APPLICABLE",
                data=res,
            )
        else:
            raise HolocubeError(
                error_code="UNKNOWN_COMMAND",
                message=f"Unknown command {cmd!r}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Unknown command '{cmd}' was requested.",
                    why_holocube_stopped="Only commands defined in cli-contract.json are supported.",
                    risk_if_ignored="None.",
                    action_required="Run holocube --help to see supported commands.",
                ),
            )

        emit_json(payload) if as_json else emit_human(payload)
        return 0
    except HolocubeError as exc:
        err_payload = build_error_payload(command=full_cmd, err=exc)
        emit_json(err_payload) if as_json else emit_human(err_payload)
        return exc.exit_code
    except Exception as exc:
        internal = HolocubeError(
            error_code="INTERNAL_IO_ERROR",
            message=str(exc),
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened="An unexpected internal error occurred in Holocube CLI.",
                why_holocube_stopped="Failing closed prevents silent corruption.",
                risk_if_ignored="Partial execution could leave unclear state.",
                action_required="Inspect the error message and report it as a defect.",
            ),
        )
        err_payload = build_error_payload(command=full_cmd, err=internal)
        emit_json(err_payload) if as_json else emit_human(err_payload)
        return internal.exit_code
