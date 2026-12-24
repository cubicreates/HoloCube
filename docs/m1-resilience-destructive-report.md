# Holocube — M1 Resilience & Destructive Testing Report

**Milestone:** `M1` (`0.2.0-m1`)  
**Host Surface:** Windows 11 (`10.0`, Non-Elevated, Developer Mode ON) / Python `3.13.5` / Node.js `v22.18.0`  
**Evidence Bundle:** `tests/evidence/m1-conformance-evidence.json`

---

## Fault-Injection & Destructive Test Summary

| Scenario | Test ID | Fault / Attack Injected | Observed Fail-Closed Behavior | Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **Torn Ledger Tail** | `M1-LEDGER-03` | Appended truncated JSON bytes without `\n` to `events.jsonl` | `ledger verify` returned `exit 10` (`LEDGER_TORN_TAIL_DETECTED`); `ledger recover-tail` quarantined torn bytes to `corrupt-tails/` and preserved 100% of prior committed events | **PASS** |
| **Interior Ledger Tampering** | `M1-LEDGER-04` | Modified `summary` on line 1 of `events.jsonl` | `ledger verify` failed closed (`exit 10` `LEDGER_HASH_CHAIN_CORRUPT`) | **PASS** |
| **Local Dead-PID Lock vs. Foreign-Host Lock** | `M1-LEDGER-05` | Injected expired local dead-PID `.lock.json`, then expired foreign `machine_id` lock | Dead local lock quarantined & recovered (`exit 0`); foreign-host lock refused (`exit 50` `LOCK_UNCERTAIN_REMOTE_HOST`) | **PASS** |
| **Manual Snapshot Edit Divergence** | `M1-LEDGER-06` | Altered `UMBRELLA-HISTORY.md` inside `.holocube/ledger-snapshot/` | `ledger sync` refused overwrite (`exit 20` `SNAPSHOT_DIVERGENCE_DETECTED`); `--quarantine-diverged` archived edits before refresh | **PASS** |
| **5-Layer Secret Exfiltration Corpus** | `M1-BACKUP-02` | Planted `.env`, `.pem`, unstructured `ghp_` PAT, `config.json` with `sk-` & URI password, `node_modules/` | Zero raw secrets anywhere in Zone 4; `config.json` redacted in backup only (`[REDACTED_BY_HOLOCUBE:*]`); `.pem` & `notes_key.txt` quarantined/omitted | **PASS** |
| **Interrupted Backup Staging + Bit-Rot + Anchor Tamper** | `M1-BACKUP-03` | Created leftover `.staging/partial_crash_sim/`, flipped 1 byte in `files/main.py`, tested mismatched external anchor | Staging flagged in `unsealed_interrupted_staging`; 1-byte corruption failed (`exit 10` `BACKUP_INTEGRITY_FAILED`); anchor mismatch failed (`exit 10` `ANCHOR_MISMATCH_TAMPER_DETECTED`) | **PASS** |
| **Level 3 Failed-Command Non-Promotion** | `M1-BACKUP-04` | Ran `backup test-restore` with failing `--verify-cmd` (`exit 1`) vs. passing `--verify-cmd` | Failed test exited `10` and kept `SOURCE_RECOVERY_SNAPSHOT`; passing test promoted to `TESTED_RESTORATION_POINT` | **PASS** |
| **Restore Over Dirty Worktree** | `M1-BACKUP-05` | Modified tracked `main.py` and created `uncommitted_dirty.txt` before `backup restore` | Pre-existing dirty files preserved in Class `S1` `.holocube/runtime/stash/`; `main.py` restored & SHA-verified; SIRRP journal completed | **PASS** |
| **Aggressive Prune (`--keep-routine 0`)** | `M1-BACKUP-06` | 3 unpinned snapshots with `snap[0]` referenced by active SIRRP journal | Protected `snap[0]` (`ACTIVE_SIRRP_REFERENCE`) and `snap[2]` (`LAST_KNOWN_GOOD_PROTECTED`); pruned only `snap[1]` via `.trash/` | **PASS** |
| **Symlink Escape Into Workspace** | `M1-SEC-01` | Created `os.symlink` inside workspace pointing to external directory | `backup create` blocked with `exit 40` (`REPARSE_POINT_DETECTED`) | **PASS** |
| **Engine Self-Activation Trap** | `M1-ZONE-04` | Ran `project init --project-dir D:\Github\RocketSingh` | Blocked with `exit 30` (`ENGINE_REPO_GUARD_TRIGGERED`) | **PASS** |
