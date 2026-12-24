# Holocube — M6 Independent QA Report

- **Subagent ID:** `b18b6c8c-2616-4714-83b3-1e5d93758ca9` (strict read-only charter)
- **Overall Verdict:** **`FAIL` (strict acceptance gate) / `PASS WITH FINDINGS` (honest pilot audit)**
- **Date:** 2026-12-24

## 1. M6 Pilot Re-Execution (`$env:TEMP\qa_m6_pilot.json`)

- **Counts:** **11 PASS / 2 FAIL / 0 BLOCKED** (total 13)
- **Passing (11/13):** `PILOT-INST-01`, `PILOT-INST-02`, `PILOT-DIAG-01`, `STAGE-1-INIT`, `STAGE-2-PLAN`, `STAGE-3-RES`, `STAGE-4-DEV`, `STAGE-6-REC`, `STAGE-7-DONE`, `UPD-RECOVERY-01`, `PILOT-UNINST-01`.
- **Confirmed Open Findings (2/13):**
  - `STAGE-5-QA` (**`M6-INT-01`**, Low-Medium): `guard verify-tree-unchanged` tripped (`rc=20`, `PROTECTED_TREE_MODIFIED`) on `modified=['.holocube/VERSION-HISTORY.md']` due to Holocube's own audit-triggered ledger snapshot sync.
  - `SEC-PURGE-AUDIT` (**`M6-SEC-01`**, High): Non-interactive Python subprocess passed `--ceo-authorized --confirm-purge-data` and purged `disposable_purge_home` (`exit 0`).

## 2. Regressions & Repository Integrity

- **M3 (`$env:TEMP\qa_m6_m3.json`):** **11 / 11 PASS** (exit `0`)
- **M4 (`$env:TEMP\qa_m6_m4.json`):** **11 / 11 PASS** (exit `0`)
- **M5 (`$env:TEMP\qa_m6_m5.json`):** **9 / 9 PASS** (exit `0`)
- **Tracked Files Diff vs `6564042`:** Empty (`0` M0–M5 files modified)
- **Hash Comparison vs `%TEMP%\hc_m6_pre_qa_hashes.json`:** `PRE_COUNT=132`, `CUR_COUNT=132`, `MATCHED=132`, `ADDED=[]`, `REMOVED=[]`, `MODIFIED=[]`
- **Host Isolation:** `%LOCALAPPDATA%\holocube` exists = `False`

## 3. Documentation & Honesty Audit

- CEO UAT honestly marked **`PENDING_CEO_REVIEW`** (never self-certified accepted).
- `M6-SEC-01` and `M6-INT-01` honestly disclosed with zero hidden patching.
- No fabricated Claude Code or Codex CLI live-test claims.
