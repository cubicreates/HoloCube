"""Internal M1 SIRRP v1.1 operation-journal helper, Class S1 dirty-worktree stash, and safe cleanup."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import uuid
from pathlib import Path
from typing import Any, Callable

from .errors import CeoBrief, EXIT_INTERNAL_IO_ERROR, HolocubeError
from .output import utc_now_iso
from .paths import revalidate_for_mutation, safe_write_bytes, validate_path
from .schema_validator import validate_against_schema
from .strict_json import load_file_strict, loads_strict


def repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def schemas_dir() -> Path:
    return repo_root() / "core" / "schemas"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def rmtree_readonly(target: Path) -> None:
    """Remove a directory tree, clearing read-only attributes on Windows/POSIX."""
    if not target.exists():
        return

    def _on_err(func: Callable[..., Any], p: str, _exc_info: Any) -> None:
        try:
            os.chmod(p, stat.S_IWRITE)
        except OSError:
            pass
        func(p)

    # Python 3.12+ prefers onexc, fallback to onerror for 3.11
    try:
        shutil.rmtree(target, onexc=lambda func, p, exc: _on_err(func, p, exc))
    except TypeError:
        shutil.rmtree(target, onerror=_on_err)


def set_readonly_tree(root: Path) -> None:
    """Apply OS read-only accidental-edit attributes recursively (not cryptographic immutability)."""
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        for fn in filenames:
            fp = Path(dirpath) / fn
            try:
                if os.name == "nt":
                    os.chmod(fp, stat.S_IREAD)
                else:
                    os.chmod(fp, 0o444)
            except OSError:
                pass
    if os.name != "nt":
        for dirpath, _dirnames, _filenames in os.walk(root, topdown=False):
            try:
                os.chmod(dirpath, 0o555)
            except OSError:
                pass


def clear_readonly_tree(root: Path) -> None:
    """Clear read-only attributes before authorized overwrite/removal."""
    if not root.exists():
        return
    if root.is_file():
        try:
            os.chmod(root, stat.S_IWRITE if os.name == "nt" else 0o644)
        except OSError:
            pass
        return
    if os.name != "nt":
        for dirpath, _dirnames, _filenames in os.walk(root):
            try:
                os.chmod(dirpath, 0o755)
            except OSError:
                pass
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            fp = Path(dirpath) / fn
            try:
                if os.name == "nt":
                    os.chmod(fp, stat.S_IWRITE)
                else:
                    os.chmod(fp, 0o644)
            except OSError:
                pass


def compute_workspace_tree_sha256(project_dir: Path) -> str:
    """Compute a deterministic SHA-256 over non-runtime workspace files."""
    entries: list[str] = []
    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    for dirpath, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        rel_dir = Path(dirpath).relative_to(project_dir)
        # Skip .holocube/runtime so journal writes don't invalidate workspace tree hash
        if rel_dir.parts[:2] == (".holocube", "runtime"):
            dirnames[:] = []
            continue
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            if os.path.islink(fp):
                continue
            rel = fp.relative_to(project_dir).as_posix()
            try:
                digest = sha256_file(fp)
            except OSError:
                digest = "UNREADABLE"
            entries.append(f"{rel}:{digest}")
    entries.sort()
    joined = "\n".join(entries).encode("utf-8")
    return sha256_bytes(joined)


def detect_git_head(project_dir: Path) -> str | None:
    if not (project_dir / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "-C", str(project_dir), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or None
    except Exception:
        pass
    return None


def stash_dirty_worktree(project_dir: Path, tx_id: str) -> dict[str, Any]:
    """Preserve pre-existing uncommitted/workspace files into Class S1 restricted stash."""
    stash_root = project_dir / ".holocube" / "runtime" / "stash" / tx_id
    files_dir = stash_root / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            os.chmod(stash_root, 0o700)
            os.chmod(files_dir, 0o700)
        except OSError:
            pass

    prep_path = stash_root / ".stash-prep-manifest.json"
    safe_write_bytes(
        prep_path,
        (json.dumps({"tx_id": tx_id, "started_utc": utc_now_iso(), "status": "PREPARING"}, indent=2) + "\n").encode("utf-8"),
        [stash_root],
    )

    skip_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__"}
    stashed_entries: list[dict[str, Any]] = []
    for dirpath, dirnames, filenames in os.walk(project_dir):
        dirnames[:] = sorted(d for d in dirnames if d not in skip_dirs)
        rel_dir = Path(dirpath).relative_to(project_dir)
        if rel_dir.parts[:1] == (".holocube",):
            # Preserve non-runtime .holocube docs only if needed; skip runtime/ to avoid recursion
            if len(rel_dir.parts) >= 2 and rel_dir.parts[1] == "runtime":
                dirnames[:] = []
                continue
        for fn in sorted(filenames):
            src = Path(dirpath) / fn
            if os.path.islink(src):
                continue
            rel = src.relative_to(project_dir).as_posix()
            dst = files_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            data = src.read_bytes()
            safe_write_bytes(dst, data, [stash_root])
            if os.name != "nt":
                try:
                    os.chmod(dst, 0o600)
                except OSError:
                    pass
            stashed_entries.append(
                {
                    "rel_path": rel,
                    "sha256": sha256_bytes(data),
                    "size_bytes": len(data),
                    "mode": os.stat(src).st_mode & 0o777,
                }
            )

    manifest_obj = {
        "tx_id": tx_id,
        "created_utc": utc_now_iso(),
        "classification": "S1_RESTRICTED_LOCAL_RECOVERY",
        "files": stashed_entries,
    }
    manifest_bytes = (json.dumps(manifest_obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    manifest_path = stash_root / "dirty-manifest.sha256.json"
    safe_write_bytes(manifest_path, manifest_bytes, [stash_root])
    prep_path.unlink(missing_ok=True)
    return {
        "has_uncommitted_work": len(stashed_entries) > 0,
        "stash_archive_path": str(stash_root),
        "dirty_manifest_sha256": sha256_bytes(manifest_bytes),
    }


def _append_jsonl_fsync(path: Path, line_obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(line_obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    fd = os.open(str(path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)


class M1OperationJournal:
    """SIRRP v1.1 schema-validated transaction journal for destructive M1 operations."""

    def __init__(
        self,
        *,
        project_dir: Path,
        project_id: str,
        version_id: str,
        operation_class: str,
        idempotency: str,
        what_was_attempted: str,
        external_backup_snapshot_id: str | None,
        step_ids: list[tuple[str, bool]],
        stash_dirty: bool = False,
    ) -> None:
        self.project_dir = project_dir
        self.journals_dir = project_dir / ".holocube" / "runtime" / "journals"
        self.completed_dir = self.journals_dir / "completed"
        self.journals_dir.mkdir(parents=True, exist_ok=True)
        self.completed_dir.mkdir(parents=True, exist_ok=True)

        self.tx_id = f"tx_m1_{uuid.uuid4().hex[:12]}"
        self.journal_path = self.journals_dir / f"{self.tx_id}.sirrp.json"
        self.schema = load_file_strict(schemas_dir() / "sirrp-journal.schema.json")

        dirty_state = (
            stash_dirty_worktree(project_dir, self.tx_id)
            if stash_dirty
            else {"has_uncommitted_work": False, "stash_archive_path": None, "dirty_manifest_sha256": None}
        )
        now = utc_now_iso()
        self.data: dict[str, Any] = {
            "sirrp_schema": "1.1",
            "tx_id": self.tx_id,
            "project_id": project_id,
            "version_id": version_id,
            "owning_department": "system",
            "operation_class": operation_class,
            "classification_source": "cli_detected",
            "idempotency": idempotency,
            "state": "CHECKPOINTED",
            "journal_durability": {
                "local_journal_fsynced": True,
                "parent_dir_fsynced": os.name != "nt",
                "filesystem_note": (
                    "Windows NTFS file fsync applied; parent directory entry fsync unavailable natively on NTFS."
                    if os.name == "nt"
                    else "POSIX file and parent directory fsync applied."
                ),
            },
            "safeguard_status": {
                "external_backup_snapshot_id": external_backup_snapshot_id,
                "external_backup_waived_by_ceo": False,
                "waiver_scope_note": "No waiver; Zone 4 backup/catalog protection active.",
            },
            "next_session_brief": {
                "what_was_attempted": what_was_attempted,
                "what_to_inspect_first": [str(self.journal_path)],
                "safe_actions": ["Inspect journal state and pre_op_baseline before retrying."],
                "prohibited_actions": ["Do not delete dirty stash or bypass verification."],
            },
            "pre_op_baseline": {
                "git_head": detect_git_head(project_dir),
                "clean_tracked_tree_sha256": compute_workspace_tree_sha256(project_dir),
                "pre_existing_dirty_state": dirty_state,
            },
            "steps": [
                {
                    "idx": idx + 1,
                    "id": sid,
                    "idempotent": is_idem,
                    "phase": "INTENT_RECORDED",
                    "intent_utc": now,
                    "started_utc": None,
                    "completed_utc": None,
                    "verified_utc": None,
                }
                for idx, (sid, is_idem) in enumerate(step_ids)
            ],
            "verification_evidence": None,
        }
        self._flush()

    def _flush(self) -> None:
        errs = validate_against_schema(self.data, self.schema)
        if errs:
            raise HolocubeError(
                error_code="INTERNAL_IO_ERROR",
                message=f"SIRRP journal schema violation: {errs}",
                exit_code=EXIT_INTERNAL_IO_ERROR,
                ceo_brief=CeoBrief(
                    what_happened="Internal recovery journal failed schema validation.",
                    why_holocube_stopped="Failing closed prevents unrecoverable transaction states.",
                    risk_if_ignored="Crash recovery could fail.",
                    action_required="Report this internal journal validation error.",
                ),
            )
        raw = (json.dumps(self.data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        safe_write_bytes(self.journal_path, raw, [self.journals_dir])

    def set_state(self, state: str) -> None:
        self.data["state"] = state
        self._flush()

    def start_step(self, step_id: str) -> None:
        for st in self.data["steps"]:
            if st["id"] == step_id:
                st["phase"] = "EXECUTION_CONFIRMED_STARTED"
                st["started_utc"] = utc_now_iso()
                break
        self.data["state"] = "IN_FLIGHT"
        self._flush()

    def complete_step(self, step_id: str) -> None:
        for st in self.data["steps"]:
            if st["id"] == step_id:
                st["phase"] = "COMPLETION_VERIFIED"
                now = utc_now_iso()
                if st["started_utc"] is None:
                    st["started_utc"] = now
                st["completed_utc"] = now
                st["verified_utc"] = now
                break
        self._flush()

    def complete_verified(self, checks: list[dict[str, Any]]) -> Path:
        self.data["verification_evidence"] = {
            "verified_utc": utc_now_iso(),
            "workspace_tree_sha256": compute_workspace_tree_sha256(self.project_dir),
            "checks_executed": checks,
        }
        self.data["state"] = "COMPLETED_VERIFIED"
        self._flush()
        archived = self.completed_dir / self.journal_path.name
        vp = validate_path(archived, [self.completed_dir])
        revalidate_for_mutation(vp)
        os.replace(self.journal_path, archived)
        _append_jsonl_fsync(
            self.journals_dir / "journal-history.jsonl",
            {
                "tx_id": self.tx_id,
                "project_id": self.data["project_id"],
                "version_id": self.data["version_id"],
                "operation_class": self.data["operation_class"],
                "terminal_state": "COMPLETED_VERIFIED",
                "archived_path": str(archived),
                "completed_utc": utc_now_iso(),
            },
        )
        return archived

    def quarantine_failed(self, state: str = "ROLLBACK_FAILED_QUARANTINED") -> None:
        self.data["state"] = state
        self._flush()


def find_referenced_snapshot_ids(journals_dirs: list[Path]) -> set[str]:
    """Return snapshot IDs referenced by any active or quarantined SIRRP journal."""
    refs: set[str] = set()
    active_states = {
        "PREPARING",
        "CHECKPOINTED",
        "IN_FLIGHT",
        "VERIFYING_COMPLETION",
        "SAFE_STOPPING",
        "PAUSED_AT_SAFE_BOUNDARY",
        "INTERRUPTED_NEEDS_RECONCILIATION",
        "ROLLING_BACK",
        "VERIFYING_ROLLBACK",
        "RECOVERING_FORWARD",
        "VERIFYING_RECOVERY",
        "ROLLBACK_FAILED_QUARANTINED",
        "RECOVERY_FAILED_QUARANTINED",
    }
    for jdir in journals_dirs:
        if not jdir.is_dir():
            continue
        for search_dir in (jdir, jdir / "quarantined"):
            if not search_dir.is_dir():
                continue
            for fp in search_dir.glob("*.json"):
                try:
                    obj = loads_strict(fp.read_text(encoding="utf-8"))
                except Exception:
                    continue
                if not isinstance(obj, dict):
                    continue
                if obj.get("state") in active_states:
                    snap = obj.get("safeguard_status", {}).get("external_backup_snapshot_id")
                    if isinstance(snap, str) and snap:
                        refs.add(snap)
    return refs
