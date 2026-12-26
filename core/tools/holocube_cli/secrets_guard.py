"""Five-layer defense-in-depth backup secret guard (D-14, D-20)."""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .strict_json import loads_strict

EXCLUDED_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        "dist",
        "build",
        "target",
        ".next",
        "coverage",
    }
)

DENYLIST_ALLOW_EXCEPTIONS = frozenset({".env.example", ".env.sample", ".env.template"})

DENYLIST_PATTERNS = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.pfx",
    "*.p12",
    "*.kdbx",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "id_rsa*",
    "id_ed25519*",
    "*secret*.local",
    "credentials.json",
    "client_secret*.json",
    "*.sql.dump",
)

PEM_BLOCK_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
AWS_KEY_RE = re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")
GH_TOKEN_RE = re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")
API_SK_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")
SLACK_TOKEN_RE = re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")
GOOGLE_API_RE = re.compile(r"\bAIza[0-9A-Za-z_-]{20,}\b")
JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")
URI_CREDS_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:\s/@\"']+:)([^@\s\"']+)(@[^\s\"']+)")

SENSITIVE_KEY_NAMES = (
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "access_token",
    "auth_token",
    "private_key",
    "client_secret",
    "connection_string",
    "db_url",
    "database_url",
)

JSON_KV_RE = re.compile(
    r'("(?:[^"]*(?:' + "|".join(SENSITIVE_KEY_NAMES) + r')[^"]*)"\s*:\s*")([^"]+)(")',
    re.IGNORECASE,
)
ASSIGN_KV_RE = re.compile(
    r"^([A-Za-z0-9_.-]*(?:" + "|".join(SENSITIVE_KEY_NAMES) + r")[A-Za-z0-9_.-]*\s*[:=]\s*)(.+)$",
    re.IGNORECASE | re.MULTILINE,
)

STRUCTURED_TEXT_EXTS = frozenset({".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties"})


@dataclass
class SanitizationResult:
    copied_files: list[tuple[str, bytes]]
    exclusions_and_redactions: list[dict[str, Any]]
    excluded_count: int
    redacted_count: int
    quarantined_count: int


def _is_denylisted_name(rel_posix: str, name: str) -> str | None:
    low = name.lower()
    if low in DENYLIST_ALLOW_EXCEPTIONS:
        return None
    for pat in DENYLIST_PATTERNS:
        if fnmatch.fnmatch(low, pat):
            return f"DENYLIST:{pat}"
    if rel_posix.endswith(".secret.local"):
        return "DENYLIST:*.secret.local"
    return None


def _detect_inline_tokens(text: str) -> list[str]:
    hits: list[str] = []
    if PEM_BLOCK_RE.search(text):
        hits.append("PEM_PRIVATE_KEY")
    if AWS_KEY_RE.search(text):
        hits.append("AWS_ACCESS_KEY")
    if GH_TOKEN_RE.search(text):
        hits.append("GITHUB_TOKEN")
    if API_SK_RE.search(text):
        hits.append("API_SK_TOKEN")
    if SLACK_TOKEN_RE.search(text):
        hits.append("SLACK_TOKEN")
    if GOOGLE_API_RE.search(text):
        hits.append("GOOGLE_API_KEY")
    if JWT_RE.search(text):
        hits.append("JWT_TOKEN")
    if URI_CREDS_RE.search(text):
        hits.append("URI_PASSWORD")
    return hits


def _redact_structured_text(text: str, ext: str) -> tuple[str, list[str]]:
    rules_applied: list[str] = []
    out = text

    if ext == ".json":
        def _repl_json(m: re.Match[str]) -> str:
            val = m.group(2)
            if val.startswith("[REDACTED_BY_HOLOCUBE:"):
                return m.group(0)
            rules_applied.append("REDACT_JSON_SECRET_KEY")
            return f"{m.group(1)}[REDACTED_BY_HOLOCUBE:REDACT_JSON_SECRET_KEY]{m.group(3)}"

        out = JSON_KV_RE.sub(_repl_json, out)
    else:
        def _repl_assign(m: re.Match[str]) -> str:
            val = m.group(2).strip()
            if val.startswith("[REDACTED_BY_HOLOCUBE:"):
                return m.group(0)
            rules_applied.append("REDACT_CONFIG_KV")
            return f"{m.group(1)}[REDACTED_BY_HOLOCUBE:REDACT_CONFIG_KV]"

        out = ASSIGN_KV_RE.sub(_repl_assign, out)

    def _repl_uri(m: re.Match[str]) -> str:
        rules_applied.append("REDACT_URI_PASSWORD")
        return f"{m.group(1)}[REDACTED_BY_HOLOCUBE:REDACT_URI_PASSWORD]{m.group(3)}"

    out = URI_CREDS_RE.sub(_repl_uri, out)

    for rx, rid in (
        (AWS_KEY_RE, "REDACT_AWS_KEY"),
        (GH_TOKEN_RE, "REDACT_GH_TOKEN"),
        (API_SK_RE, "REDACT_API_SK"),
        (SLACK_TOKEN_RE, "REDACT_SLACK_TOKEN"),
        (GOOGLE_API_RE, "REDACT_GOOGLE_KEY"),
        (JWT_RE, "REDACT_JWT"),
    ):
        if rx.search(out):
            rules_applied.append(rid)
            out = rx.sub(f"[REDACTED_BY_HOLOCUBE:{rid}]", out)

    return out, sorted(set(rules_applied))


def scrub_outbound_text(text: str) -> tuple[str, list[str]]:
    """Deterministic DLP firewall for outbound Mega Prompts and Markdown handovers.

    Redacts PEM private key blocks, cloud/API/VCS tokens, JWTs, URI credentials,
    and sensitive key=value / JSON secret pairs before text leaves the machine.
    """
    rules: list[str] = []
    out = text

    if PEM_BLOCK_RE.search(out):
        pem_full_re = re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
        )
        if pem_full_re.search(out):
            out = pem_full_re.sub("[REDACTED_BY_HOLOCUBE:REDACT_PEM_PRIVATE_KEY]", out)
        else:
            out = PEM_BLOCK_RE.sub("[REDACTED_BY_HOLOCUBE:REDACT_PEM_PRIVATE_KEY]", out)
        rules.append("REDACT_PEM_PRIVATE_KEY")

    out, json_rules = _redact_structured_text(out, ".json")
    rules.extend(json_rules)
    out, kv_rules = _redact_structured_text(out, ".env")
    rules.extend(kv_rules)

    return out, sorted(set(rules))


def sanitize_project_tree(project_dir: Path, *, docs_only: bool = False) -> SanitizationResult:
    """Apply 5-layer secret defense over project_dir without mutating the live workspace."""
    copied_files: list[tuple[str, bytes]] = []
    audit: list[dict[str, Any]] = []
    excluded_count = 0
    redacted_count = 0
    quarantined_count = 0

    for dirpath, dirnames, filenames in os.walk(project_dir):
        rel_dir = Path(dirpath).relative_to(project_dir)

        # Layer 2: exclude reproducible dependency/build caches and .holocube/runtime/
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            rel_sub = (rel_dir / d).as_posix() if rel_dir.parts else d
            if d in EXCLUDED_DIRS or rel_sub == ".holocube/runtime":
                excluded_count += 1
                audit.append({"rel_path": rel_sub + "/", "layer": 2, "action": "EXCLUDED_DIR", "rule_id": f"CACHE_OR_RUNTIME:{d}"})
                continue
            if docs_only and rel_dir.parts == () and d not in {".holocube", "docs"}:
                excluded_count += 1
                audit.append({"rel_path": rel_sub + "/", "layer": 2, "action": "EXCLUDED_DOCS_ONLY_SCOPE", "rule_id": "DOCS_ONLY_SCOPE"})
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fn in sorted(filenames):
            src = Path(dirpath) / fn
            rel_posix = src.relative_to(project_dir).as_posix()
            if docs_only and not (
                rel_posix.startswith(".holocube/")
                or rel_posix.startswith("docs/")
                or rel_posix in {"README.md", "CONTRIBUTING.md"}
            ):
                excluded_count += 1
                audit.append({"rel_path": rel_posix, "layer": 2, "action": "EXCLUDED_DOCS_ONLY_SCOPE", "rule_id": "DOCS_ONLY_SCOPE"})
                continue

            if os.path.islink(src):
                excluded_count += 1
                audit.append({"rel_path": rel_posix, "layer": 2, "action": "EXCLUDED_SYMLINK", "rule_id": "SYMLINK_EXCLUDED"})
                continue

            # Layer 1: Denylist
            deny_rule = _is_denylisted_name(rel_posix, fn)
            if deny_rule is not None:
                excluded_count += 1
                audit.append({"rel_path": rel_posix, "layer": 1, "action": "EXCLUDED_SECRET_DENYLIST", "rule_id": deny_rule})
                continue

            raw_bytes = src.read_bytes()
            is_binary = b"\x00" in raw_bytes
            if is_binary:
                # Layer 3/5 scan printable ASCII runs inside binary for secret markers
                ascii_probe = raw_bytes.decode("latin-1", errors="ignore")
                bin_hits = _detect_inline_tokens(ascii_probe)
                if bin_hits:
                    quarantined_count += 1
                    audit.append(
                        {
                            "rel_path": rel_posix,
                            "layer": 5,
                            "action": "QUARANTINED_OMITTED",
                            "rule_id": f"BINARY_SECRET:{bin_hits[0]}",
                        }
                    )
                    continue
                copied_files.append((rel_posix, raw_bytes))
                continue

            try:
                text = raw_bytes.decode("utf-8")
            except UnicodeDecodeError:
                ascii_probe = raw_bytes.decode("latin-1", errors="ignore")
                if _detect_inline_tokens(ascii_probe):
                    quarantined_count += 1
                    audit.append(
                        {
                            "rel_path": rel_posix,
                            "layer": 5,
                            "action": "QUARANTINED_OMITTED",
                            "rule_id": "NON_UTF8_SECRET_QUARANTINE",
                        }
                    )
                    continue
                copied_files.append((rel_posix, raw_bytes))
                continue

            # Layer 3/5: PEM private key always quarantined (fail-closed)
            if PEM_BLOCK_RE.search(text):
                quarantined_count += 1
                audit.append(
                    {
                        "rel_path": rel_posix,
                        "layer": 5,
                        "action": "QUARANTINED_OMITTED",
                        "rule_id": "PEM_PRIVATE_KEY_FAIL_CLOSED",
                    }
                )
                continue

            ext = src.suffix.lower()
            hits = _detect_inline_tokens(text)
            if ext in STRUCTURED_TEXT_EXTS:
                redacted_text, rules = _redact_structured_text(text, ext)
                if rules:
                    # Verify syntax validity if JSON
                    if ext == ".json":
                        try:
                            loads_strict(redacted_text)
                        except Exception:
                            quarantined_count += 1
                            audit.append(
                                {
                                    "rel_path": rel_posix,
                                    "layer": 5,
                                    "action": "QUARANTINED_OMITTED",
                                    "rule_id": "POST_REDACTION_JSON_SYNTAX_FAIL_CLOSED",
                                }
                            )
                            continue
                    # Re-scan after redaction: fail closed if any token survived
                    if _detect_inline_tokens(redacted_text):
                        quarantined_count += 1
                        audit.append(
                            {
                                "rel_path": rel_posix,
                                "layer": 5,
                                "action": "QUARANTINED_OMITTED",
                                "rule_id": "RESIDUAL_SECRET_FAIL_CLOSED",
                            }
                        )
                        continue
                    redacted_count += 1
                    audit.append(
                        {
                            "rel_path": rel_posix,
                            "layer": 4,
                            "action": "REDACTED_IN_BACKUP_ONLY",
                            "rule_id": ",".join(rules),
                        }
                    )
                    copied_files.append((rel_posix, redacted_text.encode("utf-8")))
                    continue
            elif hits:
                # Unstructured text containing secret tokens -> Layer 5 fail-closed quarantine
                quarantined_count += 1
                audit.append(
                    {
                        "rel_path": rel_posix,
                        "layer": 5,
                        "action": "QUARANTINED_OMITTED",
                        "rule_id": f"UNSTRUCTURED_SECRET:{hits[0]}",
                    }
                )
                continue

            copied_files.append((rel_posix, raw_bytes))

    return SanitizationResult(
        copied_files=copied_files,
        exclusions_and_redactions=audit,
        excluded_count=excluded_count,
        redacted_count=redacted_count,
        quarantined_count=quarantined_count,
    )


def scan_git_tracked_for_secrets(project_dir: Path) -> list[str]:
    """Check if Git index/HEAD contains denylisted filenames or raw secret tokens."""
    reasons: list[str] = []
    proc = subprocess.run(
        ["git", "-C", str(project_dir), "ls-files"],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode != 0:
        return ["GIT_LS_FILES_FAILED"]
    for rel in [line.strip() for line in proc.stdout.splitlines() if line.strip()]:
        p = project_dir / rel
        if _is_denylisted_name(rel, p.name) is not None:
            reasons.append(f"TRACKED_DENYLIST:{rel}")
            continue
        if p.is_file():
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
                hits = _detect_inline_tokens(txt)
                if hits:
                    reasons.append(f"TRACKED_SECRET:{rel}:{hits[0]}")
            except OSError:
                pass
    return reasons
