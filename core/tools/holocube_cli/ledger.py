"""Canonical Zone 3 Umbrella Project Ledger, cross-host locking, torn-tail recovery, views, and snapshots."""

from __future__ import annotations

import ctypes
import getpass
import hashlib
import json
import os
import platform
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .errors import (
    CeoBrief,
    EXIT_CONFLICT_OR_DIVERGENCE,
    EXIT_INTERNAL_IO_ERROR,
    EXIT_LOCK_CONTENTION_OR_UNCERTAIN,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .op_journal import (
    clear_readonly_tree,
    repo_root,
    rmtree_readonly,
    schemas_dir,
    set_readonly_tree,
    sha256_bytes,
    sha256_file,
)
from .output import utc_now_iso
from .paths import revalidate_for_mutation, safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .strict_json import load_file_strict, loads_strict

DEFAULT_LOCK_TTL_SEC = 120


def canonical_json_bytes(obj: dict[str, Any]) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def compute_event_sha256(entry_without_hash: dict[str, Any]) -> str:
    body = {k: v for k, v in entry_without_hash.items() if k != "entry_sha256"}
    return hashlib.sha256(canonical_json_bytes(body)).hexdigest()


def get_local_machine_id() -> str:
    override = os.environ.get("HOLOCUBE_TEST_MACHINE_ID")
    if override:
        return override
    if os.name == "nt":
        try:
            import winreg  # type: ignore

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                val, _ = winreg.QueryValueEx(key, "MachineGuid")
                if isinstance(val, str) and val.strip():
                    return hashlib.sha256(val.strip().encode("utf-8")).hexdigest()[:24]
        except Exception:
            pass
    else:
        for p in (Path("/etc/machine-id"), Path("/var/lib/dbus/machine-id")):
            if p.is_file():
                txt = p.read_text(encoding="utf-8", errors="ignore").strip()
                if txt:
                    return hashlib.sha256(txt.encode("utf-8")).hexdigest()[:24]
    raw = f"{platform.node()}:{getpass.getuser()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _is_local_pid_alive(pid: int) -> bool | None:
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            try:
                exit_code = ctypes.c_ulong()
                if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                    return exit_code.value == STILL_ACTIVE
                return None
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return None
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return None


def _upcast_event_read_only(ev: dict[str, Any]) -> dict[str, Any]:
    """Additive read-time schema upcaster (never mutates historical disk lines)."""
    ver = ev.get("event_schema_ver", "1.0")
    if ver == "1.0":
        return ev
    return ev


@contextmanager
def acquire_ledger_lock(
    ledger_dir: Path,
    *,
    worktree: str,
    ttl_sec: int = DEFAULT_LOCK_TTL_SEC,
) -> Iterator[dict[str, Any]]:
    """Host-scoped atomic lock with safe local stale recovery and remote-host hard block."""
    ledger_dir.mkdir(parents=True, exist_ok=True)
    lock_path = ledger_dir / ".lock.json"
    local_machine = get_local_machine_id()
    lock_doc = {
        "lock_id": uuid.uuid4().hex[:12],
        "machine_id": local_machine,
        "hostname": platform.node(),
        "pid": os.getpid(),
        "worktree": worktree,
        "acquired_utc": utc_now_iso(),
        "acquired_epoch": time.time(),
        "ttl_sec": ttl_sec,
    }
    lock_bytes = (json.dumps(lock_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")

    for attempt in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                os.write(fd, lock_bytes)
                os.fsync(fd)
            finally:
                os.close(fd)
            break
        except FileExistsError:
            try:
                existing = load_file_strict(lock_path)
            except Exception as exc:
                raise HolocubeError(
                    error_code="LOCK_CONTENTION_UNREADABLE",
                    message=f"Existing ledger lock {lock_path} could not be parsed: {exc}",
                    exit_code=EXIT_LOCK_CONTENTION_OR_UNCERTAIN,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened="The project's Umbrella Ledger lock file is unreadable or corrupted.",
                        why_holocube_stopped="Breaking an unreadable lock could collide with another active session.",
                        risk_if_ignored="Concurrent ledger writes could corrupt project history.",
                        action_required="Inspect the lock file via `holocube ledger lock-inspect` before clearing it manually.",
                    ),
                ) from exc

            holder_machine = existing.get("machine_id")
            if holder_machine != local_machine:
                raise HolocubeError(
                    error_code="LOCK_UNCERTAIN_REMOTE_HOST",
                    message=(
                        f"Ledger lock is held by another host/machine ({existing.get('hostname')} / {holder_machine}). "
                        "Remote locks are never auto-broken even if TTL expired."
                    ),
                    exit_code=EXIT_LOCK_CONTENTION_OR_UNCERTAIN,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened=f"Another computer or environment ('{existing.get('hostname')}') holds the ledger lock.",
                        why_holocube_stopped="Holocube cannot safely verify whether a process on another machine is still running.",
                        risk_if_ignored="Force-breaking a remote lock can fork or corrupt the Umbrella Project Ledger.",
                        action_required="Close the other session or inspect and manually clear the lock once confirmed idle.",
                    ),
                )

            age = time.time() - float(existing.get("acquired_epoch", 0))
            ttl = float(existing.get("ttl_sec", DEFAULT_LOCK_TTL_SEC))
            pid_alive = _is_local_pid_alive(int(existing.get("pid", -1)))
            if attempt == 0 and age > ttl and pid_alive is False:
                corrupt_dir = ledger_dir / "corrupt-tails"
                corrupt_dir.mkdir(parents=True, exist_ok=True)
                stale_archive = corrupt_dir / f"stale-lock-{uuid.uuid4().hex[:8]}.json"
                safe_write_bytes(
                    stale_archive,
                    (json.dumps(existing, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
                    [corrupt_dir],
                )
                lock_path.unlink(missing_ok=True)
                continue

            raise HolocubeError(
                error_code="LOCK_CONTENTION_ACTIVE",
                message=f"Ledger lock is currently held locally by PID {existing.get('pid')} (alive={pid_alive}, age={age:.1f}s).",
                exit_code=EXIT_LOCK_CONTENTION_OR_UNCERTAIN,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="Another Holocube operation on this machine holds the ledger lock.",
                    why_holocube_stopped="Concurrent writes to the canonical Umbrella Ledger must be serialized.",
                    risk_if_ignored="Interleaved writes could break the ledger hash chain.",
                    action_required="Wait for the other operation to finish or run `holocube ledger lock-inspect`.",
                ),
            )

    try:
        yield lock_doc
    finally:
        try:
            current = load_file_strict(lock_path)
            if current.get("lock_id") == lock_doc["lock_id"]:
                lock_path.unlink(missing_ok=True)
        except Exception:
            pass


def inspect_ledger_lock(ledger_dir: Path) -> dict[str, Any]:
    lock_path = ledger_dir / ".lock.json"
    if not lock_path.exists():
        return {"locked": False, "lock_path": str(lock_path), "local_machine_id": get_local_machine_id()}
    existing = load_file_strict(lock_path)
    local_machine = get_local_machine_id()
    same_host = existing.get("machine_id") == local_machine
    age = time.time() - float(existing.get("acquired_epoch", 0))
    ttl = float(existing.get("ttl_sec", DEFAULT_LOCK_TTL_SEC))
    pid_alive = _is_local_pid_alive(int(existing.get("pid", -1))) if same_host else None
    return {
        "locked": True,
        "lock_path": str(lock_path),
        "same_local_host": same_host,
        "local_machine_id": local_machine,
        "lock": existing,
        "age_sec": round(age, 2),
        "ttl_expired": age > ttl,
        "local_pid_alive": pid_alive,
        "safe_auto_recoverable": bool(same_host and age > ttl and pid_alive is False),
    }


def verify_ledger(ledger_dir: Path) -> dict[str, Any]:
    """Read-only verification of events.jsonl hash chain, schema, torn tails, and snapshot lock."""
    events_path = ledger_dir / "events.jsonl"
    state_path = ledger_dir / "ledger-state.json"
    schema = load_file_strict(schemas_dir() / "ledger-event.schema.json")

    if not events_path.exists():
        raise HolocubeError(
            error_code="LEDGER_NOT_FOUND",
            message=f"Canonical ledger file not found at {events_path}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="The project's canonical Umbrella Ledger does not exist yet.",
                why_holocube_stopped="Cannot verify or append to an uninitialized ledger.",
                risk_if_ignored="Project history would be missing.",
                action_required="Initialize or attach the project first.",
            ),
        )

    raw_bytes = events_path.read_bytes()
    lines_with_end = raw_bytes.splitlines(keepends=True)
    events: list[dict[str, Any]] = []
    prev_hash = "GENESIS"

    for idx, raw_line in enumerate(lines_with_end):
        is_last = idx == len(lines_with_end) - 1
        if not raw_line.endswith(b"\n"):
            if is_last:
                raise HolocubeError(
                    error_code="LEDGER_TORN_TAIL_DETECTED",
                    message=f"Torn trailing line (missing newline) at line {idx + 1} of {events_path}.",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened="The final line of the Umbrella Ledger was interrupted mid-write.",
                        why_holocube_stopped="Holocube refuses to silently discard or parse an incomplete trailing record.",
                        risk_if_ignored="Further appends could corrupt the hash chain.",
                        action_required="Run `holocube ledger recover-tail` to quarantine the torn line safely.",
                    ),
                )
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Unexpected missing newline at interior line {idx + 1}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"An interior line ({idx + 1}) in the Umbrella Ledger is malformed.",
                    why_holocube_stopped="Ledger history integrity failed verification.",
                    risk_if_ignored="Historical audit trail cannot be trusted.",
                    action_required="Restore the ledger from a verified Zone 4 backup.",
                ),
            )

        try:
            text_line = raw_line.decode("utf-8").rstrip("\r\n")
            ev = loads_strict(text_line)
        except Exception as exc:
            if is_last:
                raise HolocubeError(
                    error_code="LEDGER_TORN_TAIL_DETECTED",
                    message=f"Torn/malformed trailing JSON at line {idx + 1}: {exc}",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened="The last line of the Umbrella Ledger contains incomplete or invalid JSON.",
                        why_holocube_stopped="A crash or interrupted write likely left a partial trailing record.",
                        risk_if_ignored="Appending new events could break chain continuity.",
                        action_required="Run `holocube ledger recover-tail` to quarantine the torn tail without losing prior events.",
                    ),
                ) from exc
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Malformed JSON at interior line {idx + 1}: {exc}",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Interior ledger line {idx + 1} is corrupted.",
                    why_holocube_stopped="Ledger integrity check failed.",
                    risk_if_ignored="Historical records are compromised.",
                    action_required="Restore from a verified Zone 4 backup.",
                ),
            ) from exc

        errs = validate_against_schema(ev, schema)
        if errs or not isinstance(ev, dict) or "seq" not in ev:
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Ledger line {idx + 1} failed schema validation: {errs}",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Ledger line {idx + 1} violated the canonical event schema.",
                    why_holocube_stopped="Schema violations indicate tampering or corruption.",
                    risk_if_ignored="Downstream views and audits would become unreliable.",
                    action_required="Inspect or restore the ledger from a verified backup.",
                ),
            )

        if ev["seq"] != idx + 1 or ev["prev_entry_sha256"] != prev_hash:
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Hash chain / sequence mismatch at line {idx + 1} (seq={ev['seq']}, expected={idx + 1}).",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Event #{idx + 1} in the Umbrella Ledger failed cryptographic chain verification.",
                    why_holocube_stopped="An event was altered, reordered, or deleted.",
                    risk_if_ignored="Tampered history would go undetected.",
                    action_required="Restore from a verified Zone 4 backup or external anchor.",
                ),
            )
        expected_hash = compute_event_sha256(ev)
        if ev["entry_sha256"] != expected_hash:
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Entry SHA-256 mismatch at seq {ev['seq']}: expected {expected_hash}, got {ev['entry_sha256']}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Event #{ev['seq']} content does not match its recorded SHA-256 digest.",
                    why_holocube_stopped="Direct file tampering or disk bit-rot was detected.",
                    risk_if_ignored="Silent data corruption in project history.",
                    action_required="Restore from a verified Zone 4 backup.",
                ),
            )
        prev_hash = ev["entry_sha256"]
        events.append(_upcast_event_read_only(ev))

    state_obj = load_file_strict(state_path) if state_path.exists() else {}
    return {
        "event_count": len(events),
        "last_seq": events[-1]["seq"] if events else 0,
        "last_entry_sha256": prev_hash,
        "imported_snapshot_state": state_obj.get("imported_snapshot_state", "NONE"),
        "events": events,
    }


def _render_views(ledger_dir: Path, project_meta: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, str]:
    views_dir = ledger_dir / "views"
    views_dir.mkdir(parents=True, exist_ok=True)

    # 1. UMBRELLA-HISTORY.md
    uh_lines = [
        f"# Umbrella Project History — {project_meta.get('project_name', project_meta['project_slug'])}",
        "",
        f"- **Project ID:** `{project_meta['project_id']}`",
        f"- **Project Slug:** `{project_meta['project_slug']}`",
        f"- **Total Verified Events:** `{len(events)}`",
        "",
        "| Seq | Timestamp (UTC) | Version | Department | Event Type | Summary | Entry SHA-256 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for ev in events:
        uh_lines.append(
            f"| {ev['seq']} | {ev['timestamp_utc']} | {ev.get('version_id') or '-'} | "
            f"{ev['actor_department']} | `{ev['event_type']}` | {ev['summary']} | `{ev['entry_sha256'][:12]}...` |"
        )
    uh_text = "\n".join(uh_lines) + "\n"

    # 2. VERSION-REGISTRY.json & .md
    versions: dict[str, dict[str, Any]] = {}
    for ev in events:
        if ev["event_type"] == "VERSION_REGISTERED":
            p = ev["payload"]
            vid = p.get("version_id") or ev.get("version_id")
            if vid:
                versions[vid] = {
                    "version_id": vid,
                    "version_label": p.get("version_label", "unknown"),
                    "parent_version_id": p.get("parent_version_id"),
                    "status": p.get("version_status", "active"),
                    "inherited_decision_ids": p.get("inherited_decision_ids", []),
                    "registered_utc": ev["timestamp_utc"],
                }
        elif ev["event_type"] == "VERSION_STATUS_CHANGED":
            vid = ev["payload"].get("version_id") or ev.get("version_id")
            if vid and vid in versions:
                versions[vid]["status"] = ev["payload"].get("new_status", versions[vid]["status"])

    vr_json_obj = {
        "project_id": project_meta["project_id"],
        "project_slug": project_meta["project_slug"],
        "versions": list(versions.values()),
    }
    vr_md_lines = [
        f"# Version Registry — {project_meta['project_id']}",
        "",
        "| Version ID | Label | Parent Version | Status | Inherited Decisions | Registered (UTC) |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for v in versions.values():
        inherited = ", ".join(v["inherited_decision_ids"]) if v["inherited_decision_ids"] else "None (independent)"
        vr_md_lines.append(
            f"| `{v['version_id']}` | `{v['version_label']}` | `{v['parent_version_id'] or '-'}` | "
            f"`{v['status']}` | {inherited} | {v['registered_utc']} |"
        )
    vr_md_text = "\n".join(vr_md_lines) + "\n"

    # 3. DECISION-REGISTER.md, SECURITY-LOGBOOK.md, MAINTENANCE-LOGBOOK.md, ARBITRATION-REGISTER.md
    def _filtered_md(title: str, event_types: set[str]) -> str:
        lines = [f"# {title} — {project_meta['project_id']}", "", "| Seq | Timestamp (UTC) | Version | Dept | Summary |", "| :--- | :--- | :--- | :--- | :--- |"]
        matched = [e for e in events if e["event_type"] in event_types]
        if not matched:
            lines.append("| - | - | - | - | _No entries recorded yet._ |")
        else:
            for e in matched:
                lines.append(f"| {e['seq']} | {e['timestamp_utc']} | {e.get('version_id') or '-'} | {e['actor_department']} | {e['summary']} |")
        return "\n".join(lines) + "\n"

    outputs = {
        "UMBRELLA-HISTORY.md": uh_text,
        "VERSION-REGISTRY.md": vr_md_text,
        "VERSION-REGISTRY.json": json.dumps(vr_json_obj, indent=2, ensure_ascii=False) + "\n",
        "DECISION-REGISTER.md": _filtered_md("Decision Register", {"DECISION_RECORDED", "SRS_AMENDMENT_RECORDED"}),
        "SECURITY-LOGBOOK.md": _filtered_md("Security Logbook", {"SECURITY_EVENT_RECORDED"}),
        "MAINTENANCE-LOGBOOK.md": _filtered_md("Maintenance Logbook", {"MAINTENANCE_EVENT_RECORDED"}),
        "ARBITRATION-REGISTER.md": _filtered_md("Arbitration Register", {"ARBITRATION_RECORDED"}),
    }

    hashes: dict[str, str] = {}
    for fname, content in outputs.items():
        raw = content.encode("utf-8")
        safe_write_bytes(views_dir / fname, raw, [views_dir])
        hashes[fname] = sha256_bytes(raw)
    return hashes


def _write_ledger_state(
    ledger_dir: Path,
    project_id: str,
    rev: int,
    events: list[dict[str, Any]],
    imported_snapshot_state: str,
) -> dict[str, Any]:
    state = {
        "schema_version": "1.0",
        "project_id": project_id,
        "rev": rev,
        "last_seq": events[-1]["seq"] if events else 0,
        "last_event_id": events[-1]["event_id"] if events else None,
        "last_entry_sha256": events[-1]["entry_sha256"] if events else "GENESIS",
        "imported_snapshot_state": imported_snapshot_state,
        "updated_utc": utc_now_iso(),
    }
    schema = load_file_strict(schemas_dir() / "ledger-event.schema.json")
    errs = validate_against_schema(state, schema)
    if errs:
        raise HolocubeError(
            error_code="INTERNAL_IO_ERROR",
            message=f"ledger-state.json failed schema validation: {errs}",
            exit_code=EXIT_INTERNAL_IO_ERROR,
            ceo_brief=CeoBrief(
                what_happened="Internal ledger state failed validation.",
                why_holocube_stopped="Failing closed protects ledger consistency.",
                risk_if_ignored="State tracking could drift.",
                action_required="Report this internal error.",
            ),
        )
    raw = (json.dumps(state, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    safe_write_bytes(ledger_dir / "ledger-state.json", raw, [ledger_dir])
    return state


def rebuild_views(zone3_dir: Path, *, worktree: str) -> dict[str, Any]:
    ledger_dir = zone3_dir / "ledger"
    binding = load_file_strict(zone3_dir / "project-binding.json")
    with acquire_ledger_lock(ledger_dir, worktree=worktree):
        verified = verify_ledger(ledger_dir)
        hashes = _render_views(ledger_dir, binding, verified["events"])
    return {"rebuilt_files": sorted(hashes.keys()), "hashes": hashes, "event_count": verified["event_count"]}


def recover_torn_tail(zone3_dir: Path, *, worktree: str) -> dict[str, Any]:
    ledger_dir = zone3_dir / "ledger"
    events_path = ledger_dir / "events.jsonl"
    state_path = ledger_dir / "ledger-state.json"
    binding = load_file_strict(zone3_dir / "project-binding.json")

    with acquire_ledger_lock(ledger_dir, worktree=worktree):
        raw = events_path.read_bytes()
        lines = raw.splitlines(keepends=True)
        if not lines:
            return {"recovered": False, "reason": "Ledger is empty."}

        last = lines[-1]
        torn = False
        if not last.endswith(b"\n"):
            torn = True
        else:
            try:
                loads_strict(last.decode("utf-8").rstrip("\r\n"))
            except Exception:
                torn = True

        if not torn:
            return {"recovered": False, "reason": "No torn trailing line detected."}

        corrupt_dir = ledger_dir / "corrupt-tails"
        corrupt_dir.mkdir(parents=True, exist_ok=True)
        quarantine_id = uuid.uuid4().hex[:10]
        torn_bin = corrupt_dir / f"torn-tail-{quarantine_id}.bin"
        torn_meta = corrupt_dir / f"torn-tail-{quarantine_id}.meta.json"
        safe_write_bytes(torn_bin, last, [corrupt_dir])
        safe_write_bytes(
            torn_meta,
            (
                json.dumps(
                    {
                        "quarantine_id": quarantine_id,
                        "detected_utc": utc_now_iso(),
                        "bytes_quarantined": len(last),
                        "sha256": sha256_bytes(last),
                    },
                    indent=2,
                )
                + "\n"
            ).encode("utf-8"),
            [corrupt_dir],
        )

        clean_bytes = b"".join(lines[:-1])
        safe_write_bytes(events_path, clean_bytes, [ledger_dir])

        verified = verify_ledger(ledger_dir)
        state_obj = load_file_strict(state_path) if state_path.exists() else {}
        rev = int(state_obj.get("rev", 0)) + 1
        _write_ledger_state(
            ledger_dir,
            binding["project_id"],
            rev,
            verified["events"],
            state_obj.get("imported_snapshot_state", "NONE"),
        )
        _render_views(ledger_dir, binding, verified["events"])
        return {
            "recovered": True,
            "quarantined_file": str(torn_bin),
            "bytes_quarantined": len(last),
            "preserved_event_count": verified["event_count"],
        }


def append_event(
    zone3_dir: Path,
    *,
    worktree: str,
    version_id: str | None,
    actor_department: str,
    event_type: str,
    summary: str,
    payload: dict[str, Any] | None = None,
    event_id: str | None = None,
    project_dir: Path | None = None,
) -> dict[str, Any]:
    """Append a hash-chained event to Zone 3 events.jsonl under host-scoped lock."""
    ledger_dir = zone3_dir / "ledger"
    events_path = ledger_dir / "events.jsonl"
    state_path = ledger_dir / "ledger-state.json"
    binding = load_file_strict(zone3_dir / "project-binding.json")
    schema = load_file_strict(schemas_dir() / "ledger-event.schema.json")
    ev_payload = payload if payload is not None else {}
    ev_id = event_id or f"ev_{uuid.uuid4().hex[:12]}"

    with acquire_ledger_lock(ledger_dir, worktree=worktree):
        verified = verify_ledger(ledger_dir)
        events = verified["events"]
        state_obj = load_file_strict(state_path) if state_path.exists() else {}
        snap_state = state_obj.get("imported_snapshot_state", "NONE")
        if snap_state == "READ_ONLY_PENDING_RECONCILIATION" and event_type != "SNAPSHOT_RECONCILED":
            raise HolocubeError(
                error_code="IMPORTED_SNAPSHOT_READONLY_LOCKED",
                message="Imported ledger snapshot is read-only until explicitly reconciled.",
                exit_code=EXIT_PRECONDITION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="This project's ledger was hydrated from a portable snapshot and is currently read-only.",
                    why_holocube_stopped="Holocube refuses to append new history onto an unreconciled imported snapshot.",
                    risk_if_ignored="History could diverge across clones or versions.",
                    action_required="Run `holocube ledger import-snapshot --reconcile-accept` to reconcile and unlock writes.",
                ),
            )

        # Idempotent event_id deduplication
        for existing in events:
            if existing["event_id"] == ev_id:
                same = (
                    existing["event_type"] == event_type
                    and existing["summary"] == summary
                    and existing["payload"] == ev_payload
                    and existing.get("version_id") == version_id
                )
                if not same:
                    raise HolocubeError(
                        error_code="EVENT_ID_CONFLICT",
                        message=f"event_id {ev_id!r} already exists with different payload/summary.",
                        exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                        ceo_brief=CeoBrief(
                            what_happened=f"Event ID '{ev_id}' was reused with different data.",
                            why_holocube_stopped="Idempotency keys cannot silently overwrite historical events.",
                            risk_if_ignored="Audit history could become inconsistent.",
                            action_required="Use a new unique event_id or retry with identical payload.",
                        ),
                    )
                return {"deduplicated": True, "event": existing}

        seq = verified["last_seq"] + 1
        prev_hash = verified["last_entry_sha256"]
        new_ev: dict[str, Any] = {
            "event_schema_ver": "1.0",
            "seq": seq,
            "event_id": ev_id,
            "timestamp_utc": utc_now_iso(),
            "project_id": binding["project_id"],
            "version_id": version_id,
            "actor_department": actor_department,
            "event_type": event_type,
            "summary": summary,
            "payload": ev_payload,
            "prev_entry_sha256": prev_hash,
        }
        new_ev["entry_sha256"] = compute_event_sha256(new_ev)
        errs = validate_against_schema(new_ev, schema)
        if errs:
            raise HolocubeError(
                error_code="LEDGER_EVENT_VALIDATION_FAILED",
                message="; ".join(errs),
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="The ledger event payload failed schema validation.",
                    why_holocube_stopped="Only valid canonical events may enter the Umbrella Ledger.",
                    risk_if_ignored="Invalid records would break view generation.",
                    action_required="Fix the event_type, actor_department, or payload fields.",
                ),
            )

        line_bytes = (json.dumps(new_ev, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        fd = os.open(str(events_path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        try:
            os.write(fd, line_bytes)
            os.fsync(fd)
        finally:
            os.close(fd)
        if os.name != "nt" and hasattr(os, "O_DIRECTORY"):
            dfd = os.open(str(ledger_dir), os.O_RDONLY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)

        # Read-back verification
        post_verified = verify_ledger(ledger_dir)
        rev = int(state_obj.get("rev", 0)) + 1
        next_snap_state = "RECONCILED" if event_type == "SNAPSHOT_RECONCILED" else snap_state
        _write_ledger_state(ledger_dir, binding["project_id"], rev, post_verified["events"], next_snap_state)
        _render_views(ledger_dir, binding, post_verified["events"])

    # Update local version-specific VERSION-HISTORY.md if matching version_id (defer while QA read-only audit window is active — M6-INT-01)
    if project_dir is not None and version_id is not None:
        audit_win = project_dir / ".holocube" / "guard" / "qa-audit-active.json"
        if audit_win.is_file():
            try:
                win_obj = load_file_strict(audit_win)
                win_obj["deferred_sync_pending"] = True
                safe_write_bytes(audit_win, (json.dumps(win_obj, indent=2) + "\n").encode("utf-8"), [audit_win.parent])
            except Exception:
                pass
        else:
            proj_json = project_dir / ".holocube" / "project.json"
            vh_path = project_dir / ".holocube" / "VERSION-HISTORY.md"
            if proj_json.exists() and vh_path.exists():
                try:
                    pmeta = load_file_strict(proj_json)
                    if pmeta.get("version_id") == version_id:
                        existing_vh = vh_path.read_text(encoding="utf-8")
                        addition = (
                            f"- `{new_ev['timestamp_utc']}` | seq `{seq}` | `{actor_department}` | "
                            f"`{event_type}`: {summary}\n"
                        )
                        safe_write_bytes(vh_path, (existing_vh + addition).encode("utf-8"), [project_dir / ".holocube"])
                except Exception:
                    pass

    return {"deduplicated": False, "event": new_ev}


def check_snapshot_divergence(snapshot_dir: Path) -> tuple[bool, list[str]]:
    """Return (diverged, list_of_diverged_items) comparing .holocube/ledger-snapshot/ to .snapshot-meta.json."""
    meta_path = snapshot_dir / ".snapshot-meta.json"
    if not snapshot_dir.exists() or not any(snapshot_dir.iterdir()):
        return False, []
    if not meta_path.exists():
        return True, ["MISSING:.snapshot-meta.json"]
    try:
        meta = load_file_strict(meta_path)
    except Exception:
        return True, ["CORRUPT:.snapshot-meta.json"]

    expected_files: dict[str, str] = meta.get("file_hashes", {})
    diverged: list[str] = []
    for rel, exp_sha in expected_files.items():
        fp = snapshot_dir / rel
        if not fp.is_file():
            diverged.append(f"MISSING:{rel}")
        elif sha256_file(fp) != exp_sha:
            diverged.append(f"MODIFIED:{rel}")

    for child in snapshot_dir.iterdir():
        if child.name == ".snapshot-meta.json":
            continue
        if child.name not in expected_files:
            diverged.append(f"UNEXPECTED:{child.name}")
    return len(diverged) > 0, diverged


def sync_snapshot(zone3_dir: Path, project_dir: Path, *, quarantine_diverged: bool = False) -> dict[str, Any]:
    """Export read-only portable snapshot from Zone 3 to <project>/.holocube/ledger-snapshot/."""
    snapshot_dir = project_dir / ".holocube" / "ledger-snapshot"
    vp = validate_path(snapshot_dir, [project_dir], forbid_engine_repo=True)
    revalidate_for_mutation(vp)

    diverged, diff_items = check_snapshot_divergence(snapshot_dir)
    if diverged and not quarantine_diverged:
        raise HolocubeError(
            error_code="SNAPSHOT_DIVERGENCE_DETECTED",
            message=f"Portable ledger snapshot in {snapshot_dir} was modified manually: {diff_items}",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Files inside '.holocube/ledger-snapshot/' were edited outside Holocube's ledger.",
                why_holocube_stopped="Overwriting a diverged snapshot silently could destroy local notes or hide tampering.",
                risk_if_ignored="Silent loss of manual edits or undetected snapshot drift.",
                action_required="Re-run with `--quarantine-diverged` to archive the edited files safely and refresh.",
            ),
        )

    quarantined_to: str | None = None
    if diverged and quarantine_diverged:
        qdir = project_dir / ".holocube" / "runtime" / "quarantined-snapshots" / f"snap_{uuid.uuid4().hex[:8]}"
        qdir.mkdir(parents=True, exist_ok=True)
        clear_readonly_tree(snapshot_dir)
        for item in snapshot_dir.iterdir():
            dst = qdir / item.name
            if item.is_file():
                safe_write_bytes(dst, item.read_bytes(), [qdir])
        quarantined_to = str(qdir)

    ledger_dir = zone3_dir / "ledger"
    binding = load_file_strict(zone3_dir / "project-binding.json")
    with acquire_ledger_lock(ledger_dir, worktree=str(project_dir)):
        verified = verify_ledger(ledger_dir)
        state_obj = load_file_strict(ledger_dir / "ledger-state.json")
        _render_views(ledger_dir, binding, verified["events"])

        clear_readonly_tree(snapshot_dir)
        rmtree_readonly(snapshot_dir)
        snapshot_dir.mkdir(parents=True, exist_ok=True)

        file_hashes: dict[str, str] = {}
        views_dir = ledger_dir / "views"
        for vf in sorted(views_dir.iterdir()):
            if vf.is_file():
                data = vf.read_bytes()
                safe_write_bytes(snapshot_dir / vf.name, data, [snapshot_dir])
                file_hashes[vf.name] = sha256_bytes(data)

        events_bytes = (ledger_dir / "events.jsonl").read_bytes()
        safe_write_bytes(snapshot_dir / "events.snapshot.jsonl", events_bytes, [snapshot_dir])
        file_hashes["events.snapshot.jsonl"] = sha256_bytes(events_bytes)

        meta = {
            "snapshot_schema_version": "1.0",
            "project_id": binding["project_id"],
            "source_rev": state_obj.get("rev", 0),
            "last_seq": verified["last_seq"],
            "last_entry_sha256": verified["last_entry_sha256"],
            "read_only": True,
            "synced_utc": utc_now_iso(),
            "file_hashes": file_hashes,
        }
        safe_write_bytes(
            snapshot_dir / ".snapshot-meta.json",
            (json.dumps(meta, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
            [snapshot_dir],
        )
        set_readonly_tree(snapshot_dir)

    return {
        "snapshot_dir": str(snapshot_dir),
        "source_rev": meta["source_rev"],
        "last_seq": meta["last_seq"],
        "quarantined_diverged_to": quarantined_to,
        "read_only": True,
    }


def import_snapshot(
    zone3_dir: Path,
    project_dir: Path,
    *,
    reconcile_accept: bool = False,
) -> dict[str, Any]:
    """Import a portable .holocube/ledger-snapshot/ as READ-ONLY until explicitly reconciled."""
    snapshot_dir = project_dir / ".holocube" / "ledger-snapshot"
    if not snapshot_dir.is_dir():
        raise HolocubeError(
            error_code="SNAPSHOT_NOT_FOUND",
            message=f"No portable ledger snapshot found at {snapshot_dir}.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened="Could not find '.holocube/ledger-snapshot/' in this workspace.",
                why_holocube_stopped="Cannot import a missing portable ledger snapshot.",
                risk_if_ignored="Project history would remain empty.",
                action_required="Restore from a Zone 4 backup or copy a valid ledger snapshot.",
            ),
        )

    diverged, diff_items = check_snapshot_divergence(snapshot_dir)
    if diverged:
        raise HolocubeError(
            error_code="SNAPSHOT_DIVERGENCE_DETECTED",
            message=f"Snapshot integrity check failed before import: {diff_items}",
            exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
            ceo_brief=CeoBrief(
                what_happened="The portable ledger snapshot files do not match '.snapshot-meta.json'.",
                why_holocube_stopped="Importing a tampered or incomplete snapshot could corrupt history.",
                risk_if_ignored="Invalid events could enter the Umbrella Ledger.",
                action_required="Verify the source snapshot or restore from backup.",
            ),
        )

    ledger_dir = zone3_dir / "ledger"
    binding = load_file_strict(zone3_dir / "project-binding.json")
    snap_events_path = snapshot_dir / "events.snapshot.jsonl"
    snap_bytes = snap_events_path.read_bytes() if snap_events_path.exists() else b""
    schema = load_file_strict(schemas_dir() / "ledger-event.schema.json")

    # Validate snapshot hash chain independently
    snap_events: list[dict[str, Any]] = []
    prev_h = "GENESIS"
    for idx, line in enumerate(snap_bytes.splitlines()):
        ev = loads_strict(line.decode("utf-8"))
        if validate_against_schema(ev, schema) or ev["seq"] != idx + 1 or ev["prev_entry_sha256"] != prev_h or ev["entry_sha256"] != compute_event_sha256(ev):
            raise HolocubeError(
                error_code="LEDGER_HASH_CHAIN_CORRUPT",
                message=f"Imported snapshot event chain invalid at line {idx + 1}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened="The portable snapshot event chain failed cryptographic verification.",
                    why_holocube_stopped="Corrupted snapshot history cannot be imported.",
                    risk_if_ignored="Broken history would propagate into Zone 3.",
                    action_required="Obtain an uncorrupted snapshot or restore from backup.",
                ),
            )
        prev_h = ev["entry_sha256"]
        snap_events.append(ev)

    with acquire_ledger_lock(ledger_dir, worktree=str(project_dir)):
        imported_dir = ledger_dir / "imported-snapshots" / f"imp_{uuid.uuid4().hex[:8]}"
        imported_dir.mkdir(parents=True, exist_ok=True)
        for item in snapshot_dir.iterdir():
            if item.is_file():
                safe_write_bytes(imported_dir / item.name, item.read_bytes(), [imported_dir])
        set_readonly_tree(imported_dir)

        events_path = ledger_dir / "events.jsonl"
        current_verified = verify_ledger(ledger_dir) if events_path.exists() else {"events": [], "last_seq": 0, "last_entry_sha256": "GENESIS"}
        cur_events = current_verified["events"]
        state_path = ledger_dir / "ledger-state.json"
        state_obj = load_file_strict(state_path) if state_path.exists() else {}
        rev = int(state_obj.get("rev", 0)) + 1

        if not reconcile_accept:
            # Stage read-only without mutating Zone 3 events
            _write_ledger_state(
                ledger_dir,
                binding["project_id"],
                rev,
                cur_events,
                "READ_ONLY_PENDING_RECONCILIATION",
            )
            return {
                "imported_dir": str(imported_dir),
                "imported_snapshot_state": "READ_ONLY_PENDING_RECONCILIATION",
                "snapshot_event_count": len(snap_events),
                "zone3_event_count": len(cur_events),
            }

        # Reconcile: only allowed if Zone 3 is empty OR shares exact prefix with snapshot (never overwrite!)
        if len(cur_events) > len(snap_events):
            raise HolocubeError(
                error_code="SNAPSHOT_RECONCILE_CONFLICT",
                message="Zone 3 ledger already has more events than imported snapshot; refusing overwrite.",
                exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                ceo_brief=CeoBrief(
                    what_happened="The live Zone 3 ledger has newer events than the imported snapshot.",
                    why_holocube_stopped="Holocube never overwrites existing historical events.",
                    risk_if_ignored="Recent project history would be lost.",
                    action_required="Keep the live Zone 3 ledger and sync a fresh snapshot from it.",
                ),
            )
        for idx, cur_ev in enumerate(cur_events):
            if cur_ev["entry_sha256"] != snap_events[idx]["entry_sha256"]:
                raise HolocubeError(
                    error_code="SNAPSHOT_RECONCILE_CONFLICT",
                    message=f"Snapshot diverges from Zone 3 ledger at seq {idx + 1}; refusing silent overwrite.",
                    exit_code=EXIT_CONFLICT_OR_DIVERGENCE,
                    ceo_brief=CeoBrief(
                        what_happened=f"Imported snapshot history differs from Zone 3 at event #{idx + 1}.",
                        why_holocube_stopped="Silent overwrite of divergent histories is forbidden.",
                        risk_if_ignored="Historical decisions would be lost.",
                        action_required="Inspect both histories manually before reconciling.",
                    ),
                )

        # Append only missing suffix events from snapshot
        suffix = snap_events[len(cur_events) :]
        if suffix:
            fd = os.open(str(events_path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            try:
                for ev in suffix:
                    os.write(fd, (json.dumps(ev, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
                os.fsync(fd)
            finally:
                os.close(fd)

        post = verify_ledger(ledger_dir)
        _write_ledger_state(ledger_dir, binding["project_id"], rev, post["events"], "RECONCILED")
        _render_views(ledger_dir, binding, post["events"])

    # Record explicit reconciliation event
    rec_res = append_event(
        zone3_dir,
        worktree=str(project_dir),
        version_id=None,
        actor_department="system",
        event_type="SNAPSHOT_RECONCILED",
        summary=f"Reconciled portable snapshot ({len(snap_events)} events) into Zone 3 ledger.",
        payload={"imported_dir": str(imported_dir), "appended_events": len(suffix)},
        project_dir=project_dir,
    )
    return {
        "imported_dir": str(imported_dir),
        "imported_snapshot_state": "RECONCILED",
        "appended_from_snapshot": len(suffix),
        "reconcile_event_seq": rec_res["event"]["seq"],
    }
