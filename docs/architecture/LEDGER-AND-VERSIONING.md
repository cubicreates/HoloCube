# Holocube Umbrella Project Ledger & Multiverse Versioning (`D-03`, `D-17`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.2.0-m1`)

---

## 1. Canonical Event-Sourced Umbrella Ledger (Zone 3)
The canonical project-wide history lives outside individual Git branches in:
`<HOLOCUBE_HOME>/projects/<slug>--<project_id>/ledger/`

- **`events.jsonl`:** Append-only hash-chained JSONL log validated against `core/schemas/ledger-event.schema.json`. Each record computes `entry_sha256` over canonical sorted JSON (`prev_entry_sha256` linking to `"GENESIS"` for `seq == 1` or the prior entry's `entry_sha256`).
- **Crash Durability & Torn-Tail Quarantine:** Appends use `os.open(..., O_CREAT | O_APPEND | O_WRONLY)` + `os.fsync()` + post-write re-read verification. If an interrupted write leaves an incomplete final line without `\n` or truncated JSON, `ledger verify` reports `LEDGER_TORN_TAIL_DETECTED` (`exit 10`), and `ledger recover-tail` quarantines those bytes into `ledger/corrupt-tails/` without losing any prior committed event. Interior tampering fails closed with `LEDGER_HASH_CHAIN_CORRUPT` (`exit 10`).
- **Idempotency:** Re-submitting an identical `event_id` deduplicates cleanly (`deduplicated: true`); reusing an `event_id` with a different payload/summary fails with `exit 20` (`EVENT_ID_CONFLICT`).
- **Additive Read-Time Schema Upcasters:** `_upcast_event_read_only()` upgrades historical in-memory event representations without rewriting immutable `events.jsonl` lines on disk.
- **Generated Derived Views (`ledger/views/`):** `UMBRELLA-HISTORY.md`, `VERSION-REGISTRY.md`, `VERSION-REGISTRY.json`, `DECISION-REGISTER.md`, `SECURITY-LOGBOOK.md`, `MAINTENANCE-LOGBOOK.md`, and `ARBITRATION-REGISTER.md` are deterministically generated from `events.jsonl` and fully reconstructible via `holocube ledger rebuild-views`.

---

## 2. Host-Scoped Cross-Machine Locking (`.lock.json`)
- Acquired atomically via `os.open(..., O_CREAT | O_EXCL | O_WRONLY)` + `fsync()`, recording `lock_id`, `machine_id`, `hostname`, `pid`, `worktree`, `acquired_epoch`, and `ttl_sec`.
- **Local Stale Recovery:** Auto-recovered (and quarantined to `corrupt-tails/`) **only** when `machine_id` matches the local machine, `age > ttl_sec`, and OS process inspection confirms the local PID is no longer alive.
- **Remote / Foreign Host Protection:** If `machine_id` differs from the local machine, Holocube **never** breaks the lock automatically—even if `ttl_sec` expired—and exits `50` (`LOCK_UNCERTAIN_REMOTE_HOST`).

---

## 3. Portable Snapshots & Divergence Detection
- `holocube ledger sync` exports `views/*` and `events.snapshot.jsonl` to `<repo>/.holocube/ledger-snapshot/` with `.snapshot-meta.json` (`source_rev`, per-file SHA-256) and applies OS read-only attributes.
- Before overwriting, `ledger sync` verifies every file against `.snapshot-meta.json`; any manual edit triggers `SNAPSHOT_DIVERGENCE_DETECTED` (`exit 20`) unless `--quarantine-diverged` is passed (archiving edited files to `.holocube/runtime/quarantined-snapshots/` first).
- On a fresh host, `holocube ledger import-snapshot` (or `project attach`) stages imported snapshots read-only (`READ_ONLY_PENDING_RECONCILIATION`) and blocks new ledger appends (`exit 30`) until `--reconcile-accept` verifies prefix compatibility without overwriting existing events.

---

## 4. Multiverse Major Version Isolation (`project new-version`)
- Major versions (e.g., `1.0` -> `2.0`) share the immutable `project_id` while receiving an independent `version_id` (`hc_ver_...`) and `VERSION-HISTORY.md`.
- `project new-version` archives the prior version's `.holocube/` records (`project.json`, `VERSION-HISTORY.md`, `specs/`, `development/`, `qa/`, `deployment/`, `maintenance/`, `emergency/`, `security/`) as a read-only snapshot under `.holocube/versions/<old_version_id>/` and resets clean working directories for the new version.
- **`inherit_prior_decisions_by_default` is strictly `false`:** Newer versions do NOT automatically inherit prior technical decisions. Decisions may only be carried forward explicitly via `--inherit-decision <id>`, which is verified against the Zone 3 ledger.
