"""Cryptographic & Interactive CEO Authorization Boundary (M6-SEC-01).

Enforces genuine CEO authorization for irreversible/high-impact operations
(such as `uninstall --purge-all` and production deployment approvals):
- CLI flags (`--ceo-authorized`, `--confirm-purge-data`) are NEVER accepted as
  standalone proof of CEO identity.
- Unattended execution requires a cryptographically signed, single-use,
  time-limited HMAC-SHA256 token bound to the exact operation and canonical target,
  verified against an out-of-band CEO key file (never embedded in the CLI,
  source repository, or project workspace).
- Interactive execution without a token requires a live TTY (`sys.stdin.isatty()`)
  with a fresh random challenge phrase typed by the user.
- Non-interactive invocations without a valid signed token ALWAYS fail closed.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .op_journal import _append_jsonl_fsync, repo_root, schemas_dir
from .output import utc_now_iso
from .schema_validator import validate_against_schema
from .strict_json import load_file_strict, loads_strict

MAX_TOKEN_LIFETIME_SECONDS = 3600


def _parse_utc(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def canonical_token_payload(token: dict[str, Any]) -> bytes:
    """Canonical signing payload excluding the signature field itself."""
    body = {
        "schema_version": token["schema_version"],
        "nonce": token["nonce"],
        "operation": token["operation"],
        "target": token["target"],
        "issued_utc": token["issued_utc"],
        "expires_utc": token["expires_utc"],
    }
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sign_ceo_token_bytes(key_bytes: bytes, token_fields: dict[str, Any]) -> str:
    """Helper to compute HMAC-SHA256 hex digest for a CEO token payload."""
    return hmac.new(key_bytes, canonical_token_payload(token_fields), hashlib.sha256).hexdigest()


def _verify_ed25519_ssh_signature(pubkey_bytes: bytes, payload_bytes: bytes, signature_ssh: str) -> bool:
    """Verify an asymmetric OpenSSH Ed25519 signature using native ssh-keygen -Y verify.

    Holocube ONLY needs the CEO's public key; the private signing key never touches Holocube.
    """
    ssh_keygen = shutil.which("ssh-keygen")
    if not ssh_keygen:
        raise HolocubeError(
            error_code="CEO_AUTH_ED25519_TOOL_MISSING",
            message="ssh-keygen is not available on this host to verify Ed25519 SSH signatures.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted Ed25519 CEO token verification without ssh-keygen installed.",
                why_holocube_stopped="Failing closed prevents unverified signature acceptance.",
                risk_if_ignored="Bypassed cryptographic check.",
                action_required="Install OpenSSH (ssh-keygen) or use interactive TTY confirmation.",
            ),
        )
    pub_line = pubkey_bytes.decode("utf-8", errors="strict").strip()
    if not pub_line.startswith("ssh-ed25519 "):
        return False
    tmp_dir = Path(tempfile.mkdtemp(prefix="hc_ed25519_"))
    try:
        allowed_signers = tmp_dir / "allowed_signers"
        sig_file = tmp_dir / "token.sig"
        allowed_signers.write_text(f"ceo@holocube {pub_line}\n", encoding="utf-8")
        sig_file.write_text(signature_ssh.strip() + "\n", encoding="utf-8")
        proc = subprocess.run(
            [
                ssh_keygen,
                "-Y",
                "verify",
                "-f",
                str(allowed_signers),
                "-I",
                "ceo@holocube",
                "-n",
                "holocube-ceo-auth",
                "-s",
                str(sig_file),
            ],
            input=payload_bytes,
            capture_output=True,
            check=False,
        )
        return proc.returncode == 0
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def _load_ceo_key(key_file: str | Path | None, *, forbidden_roots: list[Path]) -> bytes:
    raw_path = str(key_file) if key_file else os.environ.get("HOLOCUBE_CEO_KEY_FILE", "").strip()
    if not raw_path:
        raise HolocubeError(
            error_code="CEO_AUTH_KEY_MISSING",
            message="No out-of-band CEO verification key file provided (--ceo-key-file or HOLOCUBE_CEO_KEY_FILE).",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="Attempted token-based CEO authorization without a configured CEO verification key.",
                why_holocube_stopped="Holocube never embeds signing keys in the CLI, repository, or agent workspace.",
                risk_if_ignored="Unauthenticated agents could forge approval tokens.",
                action_required="Provide an out-of-band CEO key file via `--ceo-key-file` or `HOLOCUBE_CEO_KEY_FILE`.",
            ),
        )
    kp = Path(raw_path).resolve()
    if not kp.is_file():
        raise HolocubeError(
            error_code="CEO_AUTH_KEY_MISSING",
            message=f"CEO verification key file not found at '{kp}'.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"CEO verification key file '{kp}' does not exist.",
                why_holocube_stopped="Cannot cryptographically verify CEO approval without the key.",
                risk_if_ignored="Unauthorized destructive operation.",
                action_required="Verify the key file path and retry.",
            ),
        )
    # Key must NEVER reside inside Holocube's source repo or an active project workspace
    all_forbidden = [repo_root().resolve(), *[r.resolve() for r in forbidden_roots]]
    for root in all_forbidden:
        if kp == root or root in kp.parents:
            raise HolocubeError(
                error_code="CEO_AUTH_KEY_UNSAFE_LOCATION",
                message=f"CEO key file '{kp}' resides inside an agent-accessible root ('{root}').",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="CEO signing/verification key was placed inside the repository or project directory.",
                    why_holocube_stopped="Agent-accessible keys defeat the authorization boundary.",
                    risk_if_ignored="An agent could read the key and mint its own approval tokens.",
                    action_required="Store the CEO key strictly outside the repository and project workspaces.",
                ),
            )
    key_bytes = kp.read_bytes().strip()
    if len(key_bytes) < 16:
        raise HolocubeError(
            error_code="CEO_AUTH_KEY_WEAK",
            message="CEO verification key must be at least 16 bytes.",
            exit_code=EXIT_VALIDATION_FAILED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="CEO verification key is too short (<16 bytes).",
                why_holocube_stopped="Weak keys cannot protect destructive operations.",
                risk_if_ignored="Brute-forceable authorization tokens.",
                action_required="Use a cryptographically random key of at least 32 bytes.",
            ),
        )
    # Key revocation check (M7 carry-forward: key rotation & revocation by SHA-256 fingerprint)
    key_fp = hashlib.sha256(key_bytes).hexdigest()
    revoked_path_raw = os.environ.get("HOLOCUBE_CEO_REVOKED_KEYS_FILE", "").strip()
    if revoked_path_raw:
        rev_p = Path(revoked_path_raw).resolve()
        if rev_p.is_file():
            revoked_fps = {ln.strip().lower() for ln in rev_p.read_text(encoding="utf-8").splitlines() if ln.strip()}
            if key_fp.lower() in revoked_fps:
                raise HolocubeError(
                    error_code="CEO_AUTH_KEY_REVOKED",
                    message=f"CEO verification key fingerprint {key_fp[:12]}... has been revoked.",
                    exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                    execution_outcome="BLOCKED",
                    ceo_brief=CeoBrief(
                        what_happened="Attempted authorization with a revoked CEO key.",
                        why_holocube_stopped="Revoked keys are rejected immediately after rotation.",
                        risk_if_ignored="Compromised old key could still authorize destructive actions.",
                        action_required="Sign a new token with the rotated active CEO key.",
                    ),
                )
    return key_bytes


def _load_used_nonces(replay_log: Path) -> set[str]:
    used: set[str] = set()
    if not replay_log.is_file():
        return used
    for line in replay_log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = loads_strict(line)
            if isinstance(obj.get("nonce"), str):
                used.add(obj["nonce"])
        except Exception:
            continue
    return used


def verify_ceo_authorization(
    *,
    operation: str,
    target: str,
    replay_log: Path,
    token_path_or_json: str | None = None,
    key_file: str | Path | None = None,
    forbidden_key_roots: list[Path] | None = None,
) -> dict[str, Any]:
    """Verify genuine CEO authorization via signed single-use token OR live interactive TTY challenge.

    Never accepts bare CLI flags as proof of CEO identity.
    """
    forbidden = list(forbidden_key_roots or [])

    if token_path_or_json:
        tp = Path(token_path_or_json)
        try:
            token = load_file_strict(tp) if tp.is_file() else loads_strict(token_path_or_json)
        except Exception as exc:
            raise HolocubeError(
                error_code="CEO_AUTH_TOKEN_INVALID",
                message=f"Could not strictly parse CEO auth token: {exc}",
                exit_code=EXIT_VALIDATION_FAILED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="The supplied CEO authorization token is malformed.",
                    why_holocube_stopped="Malformed tokens are rejected immediately.",
                    risk_if_ignored="Unauthorized destructive operation.",
                    action_required="Provide a valid signed CEO authorization token JSON file.",
                ),
            ) from exc

        schema = load_file_strict(schemas_dir() / "ceo-auth-token.schema.json")
        errs = validate_against_schema(token, schema)
        if errs:
            raise HolocubeError(
                error_code="CEO_AUTH_TOKEN_INVALID",
                message=f"CEO auth token failed schema validation: {errs}",
                exit_code=EXIT_VALIDATION_FAILED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="CEO authorization token does not conform to ceo-auth-token.schema.json.",
                    why_holocube_stopped="Only schema-valid bound tokens are accepted.",
                    risk_if_ignored="Bypass of authorization fields.",
                    action_required="Mint a valid v1.0 CEO authorization token.",
                ),
            )

        # Verify key & cryptographic signature BEFORE trusting any claim (Ed25519 asymmetric OR HMAC-SHA256)
        key_bytes = _load_ceo_key(key_file, forbidden_roots=forbidden)
        algo = token.get("signature_algorithm") or ("ed25519_ssh" if "signature_ssh" in token else "hmac_sha256")
        if algo == "ed25519_ssh":
            sig_ssh = token.get("signature_ssh", "")
            sig_ok = bool(sig_ssh) and _verify_ed25519_ssh_signature(key_bytes, canonical_token_payload(token), sig_ssh)
        else:
            sig_hmac = token.get("signature_hmac_sha256", "")
            expected_sig = sign_ceo_token_bytes(key_bytes, token)
            sig_ok = bool(sig_hmac) and hmac.compare_digest(expected_sig, sig_hmac)
        if not sig_ok:
            raise HolocubeError(
                error_code="CEO_AUTH_SIGNATURE_INVALID",
                message=f"CEO authorization token ({algo}) cryptographic signature verification failed.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="The supplied CEO authorization token has an invalid cryptographic signature.",
                    why_holocube_stopped="Forged or tampered tokens are always rejected.",
                    risk_if_ignored="Unauthorized destructive or production action.",
                    action_required="Sign the token with the authentic out-of-band CEO private key.",
                ),
            )

        # Operation binding check
        if token["operation"] != operation:
            raise HolocubeError(
                error_code="CEO_AUTH_OPERATION_MISMATCH",
                message=f"Token bound to operation '{token['operation']}', not '{operation}'.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Token was issued for '{token['operation']}', not '{operation}'.",
                    why_holocube_stopped="Authorization tokens are strictly bound to a single operation.",
                    risk_if_ignored="Cross-operation privilege misuse.",
                    action_required=f"Issue a new token specifically bound to '{operation}'.",
                ),
            )

        # Target binding check
        if token["target"] != target:
            raise HolocubeError(
                error_code="CEO_AUTH_TARGET_MISMATCH",
                message=f"Token bound to target '{token['target']}', not '{target}'.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened=f"Token was issued for target '{token['target']}', not '{target}'.",
                    why_holocube_stopped="Authorization tokens cannot be reused against a different target.",
                    risk_if_ignored="Accidental or malicious deletion of the wrong directory/project.",
                    action_required=f"Issue a new token bound specifically to '{target}'.",
                ),
            )

        # Expiration & lifetime check
        now_dt = datetime.now(timezone.utc)
        issued_dt = _parse_utc(token["issued_utc"])
        expires_dt = _parse_utc(token["expires_utc"])
        if expires_dt <= now_dt:
            raise HolocubeError(
                error_code="CEO_AUTH_TOKEN_EXPIRED",
                message=f"CEO authorization token expired at {token['expires_utc']}.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="The supplied CEO authorization token has expired.",
                    why_holocube_stopped="Expired tokens are never accepted.",
                    risk_if_ignored="Stale authorization replay.",
                    action_required="Issue a fresh short-lived CEO token.",
                ),
            )
        if (expires_dt - issued_dt).total_seconds() > MAX_TOKEN_LIFETIME_SECONDS or expires_dt <= issued_dt:
            raise HolocubeError(
                error_code="CEO_AUTH_TOKEN_LIFETIME_INVALID",
                message=f"Token lifetime must be between 1s and {MAX_TOKEN_LIFETIME_SECONDS}s.",
                exit_code=EXIT_VALIDATION_FAILED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="CEO token lifetime exceeds maximum allowed duration (1 hour).",
                    why_holocube_stopped="Long-lived standing tokens undermine single-use CEO approval.",
                    risk_if_ignored="Persistent unauthorized access.",
                    action_required="Issue a short-lived token (<= 3600s).",
                ),
            )

        # Replay check & durable single-use consumption
        replay_log.parent.mkdir(parents=True, exist_ok=True)
        used = _load_used_nonces(replay_log)
        if token["nonce"] in used:
            raise HolocubeError(
                error_code="CEO_AUTH_TOKEN_REPLAYED",
                message=f"CEO authorization token nonce '{token['nonce']}' has already been consumed.",
                exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
                execution_outcome="BLOCKED",
                ceo_brief=CeoBrief(
                    what_happened="This single-use CEO authorization token was already used.",
                    why_holocube_stopped="Replay protection prevents reusing an earlier CEO approval.",
                    risk_if_ignored="Unauthorized repeated destructive actions.",
                    action_required="Mint a new single-use token with a fresh nonce.",
                ),
            )
        _append_jsonl_fsync(
            replay_log,
            {
                "nonce": token["nonce"],
                "operation": operation,
                "target": target,
                "consumed_utc": utc_now_iso(),
            },
        )
        return {
            "auth_method": "ed25519_asymmetric_token" if algo == "ed25519_ssh" else "signed_single_use_token",
            "algorithm": algo,
            "nonce": token["nonce"],
            "operation": operation,
            "target": target,
            "verified_utc": utc_now_iso(),
        }

    # Interactive TTY challenge fallback (fail closed if non-interactive!)
    if not sys.stdin.isatty():
        raise HolocubeError(
            error_code="CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED",
            message=(
                f"Operation '{operation}' on '{target}' rejected in non-interactive session: "
                "CLI flags alone do not prove CEO identity. Supply a signed single-use --ceo-auth-token "
                "verified via out-of-band --ceo-key-file, or run interactively in a live TTY."
            ),
            exit_code=EXIT_PRECONDITION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened=f"A non-interactive process attempted CEO-gated operation '{operation}' without a signed token.",
                why_holocube_stopped="Self-asserted CLI flags (--ceo-authorized / --confirm-purge-data) do not authenticate the CEO.",
                risk_if_ignored="An unattended agent could wipe data or authorize production releases.",
                action_required="Run interactively on a live terminal or supply a signed single-use `--ceo-auth-token` + `--ceo-key-file`.",
            ),
        )

    challenge = secrets.token_hex(4).upper()
    sys.stderr.write(
        f"\n[HOLOCUBE CEO AUTHORIZATION CHALLENGE]\n"
        f"Operation : {operation}\n"
        f"Target    : {target}\n"
        f"Type exact confirmation code '{challenge}' to proceed: "
    )
    sys.stderr.flush()
    typed = sys.stdin.readline().strip()
    if not hmac.compare_digest(typed, challenge):
        raise HolocubeError(
            error_code="CEO_AUTH_CHALLENGE_FAILED",
            message="Interactive CEO confirmation challenge did not match.",
            exit_code=EXIT_SANDBOX_OR_PERMISSION_BLOCKED,
            execution_outcome="BLOCKED",
            ceo_brief=CeoBrief(
                what_happened="The interactive CEO confirmation code did not match.",
                why_holocube_stopped="Failing closed prevents accidental destructive action.",
                risk_if_ignored="None.",
                action_required="Re-run and enter the exact challenge code.",
            ),
        )
    return {
        "auth_method": "interactive_tty_challenge",
        "operation": operation,
        "target": target,
        "verified_utc": utc_now_iso(),
    }
