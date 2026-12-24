# Holocube Hardened Backup & Recovery Architecture (`D-14`, `D-17`, `D-20`, `D-21`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.2.0-m1`)

---

## 1. Five-Layer Secret Defense (`secrets_guard.py`)
Live workspace files are never modified during backup creation. Copies entering Zone 4 pass through five sequential layers:
1. **Layer 1 — Path & Filename Denylist:** Excludes `.env`, `.env.*` (preserving `.env.example`, `.env.sample`, `.env.template`), `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*.kdbx`, `.npmrc`, `.pypirc`, `.netrc`, `id_rsa*`, `id_ed25519*`, `*secret*.local`, `credentials.json`, `client_secret*.json`, `*.sql.dump`.
2. **Layer 2 — Reproducible Cache & Runtime Exclusions:** Excludes `.git`, `node_modules`, `.venv`, `venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `dist`, `build`, `target`, `.next`, `coverage`, `.holocube/runtime/`, and symlinks.
3. **Layer 3 — Content Scanner:** Detects PEM private key blocks, AWS access keys, GitHub tokens, `sk-*` API keys, Slack tokens, Google API keys, JWTs, and URI credentials (`scheme://user:pass@host`).
4. **Layer 4 — Structured Redaction (Backup Copy Only):** Replaces sensitive JSON/config values and URI passwords with `[REDACTED_BY_HOLOCUBE:<RULE_ID>]` and validates JSON syntax post-redaction (`loads_strict`).
5. **Layer 5 — Fail-Closed Quarantine:** Any file with a PEM block, unstructured secret token, binary secret hit, residual post-redaction match, or broken post-redaction JSON syntax is **omitted** from the snapshot (`QUARANTINED_OMITTED`). `exclusions-and-redactions.json` records only relative paths and rule IDs—never raw secret values. Git bundle creation (`repo.bundle`) is similarly omitted fail-closed if `git ls-files` contains tracked secrets.

---

## 2. Atomic Staging, Accidental-Edit Protection & External Anchors
- Backups are staged inside `<Zone4>/.staging/<tmp>/`, verified by re-reading every staged file from disk for SHA-256 parity against `manifest.sha256.json`, atomically renamed to `snapshots/<snapshot_id>/`, and recorded in hash-chained `backup-catalog.json`.
- **Accidental-Modification Protection vs. Tamper Detection:** Sealed snapshots apply OS read-only attributes (`chmod 0444/0555` on POSIX; `stat.S_IREAD` on Windows). Holocube explicitly documents that OS read-only flags prevent accidental edits only—they are **not** cryptographic immutability against privileged users or attackers. Independent tamper detection is provided by `holocube backup anchor --export <file>` stored outside `<HOLOCUBE_HOME>` and verified via `backup verify --anchor-file <file>`.

---

## 3. Three Backup Assurance Levels
1. **`DOCUMENTATION_BACKUP`** — Docs-only scope (`--scope docs-only`), never eligible for full Level 3 promotion.
2. **`SOURCE_RECOVERY_SNAPSHOT`** — Full sanitized source + Zone 3 ledger + optional verified `repo.bundle`, hash-verified on disk.
3. **`TESTED_RESTORATION_POINT` (Level 3)** — Granted **only** by `holocube backup test-restore --snapshot-id <id> --verify-cmd "<cmd>"` after isolated extraction, SHA-256 verification, and `exit 0` execution of `--verify-cmd`. Evidence (`host_os`, `python_version`, `verify_cmd`, `verify_exit_code`, `untested_external_dependencies`) is persisted to `restoration-evidence/<snapshot_id>.json`. Failed or partial tests never receive Level 3.

---

## 4. SIRRP-Journaled Restore & Retention Pruning
- **`backup restore`:** Verifies target snapshot integrity first, stashes all pre-existing uncommitted/dirty worktree files into Class `S1` `.holocube/runtime/stash/<tx_id>/`, executes restoration under a schema-validated SIRRP v1.1 journal (`op_journal.py`), re-verifies every restored file's SHA-256 on disk before claiming success, and archives the completed journal to `journal-history.jsonl`.
- **`backup prune`:** Emits a dry-run deletion manifest when `--confirm` is omitted. With `--confirm`, opens a SIRRP v1.1 journal, stages deletions through `.trash/<tx_id>/`, logs to `prune_audit_log`, and enforces three non-negotiable protections:
  1. `pinned: true` snapshots (`initial`, `milestone`, `pre_release`, `pre_destructive`, `security_incident`, `final_release`, or `--pin`) are never pruned.
  2. Snapshots referenced by any active or quarantined SIRRP journal across bound worktrees (`ACTIVE_SIRRP_REFERENCE`) are never pruned.
  3. The last remaining integrity-verified snapshot (`LAST_KNOWN_GOOD_PROTECTED`) is **never** deleted—even when `--keep-routine 0` is requested.
