# Holocube — M8 Independent QA Report

- **Subagent ID:** `342b1458-cd01-4539-9cd8-13778f8447ac` (strict read-only charter)
- **Verdict:** **`PASS`**
- **Date:** 2026-12-25

## 1. Static Security & Architecture Audit — PASS
- **Asymmetric Ed25519 CEO Auth ([ceo_auth.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ceo_auth.py)):** Public-key-only `ssh-keygen -Y verify` (`ssh-ed25519 `), zero embedded private keys, out-of-band key location check, SHA-256 fingerprint revocation, operation/target binding, expiry (`<= 3600s`), fsynced single-use replay ledger, fail-closed non-interactive gate.
- **Orchestrator & Schema ([orchestrator.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/orchestrator.py), [workflow-state.schema.json](file:///d:/Github/RocketSingh/core/schemas/workflow-state.schema.json)):** Exact 12-state parity, strict `VALID_TRANSITIONS`, Waterfall vs Agile methodology gating, cross-project & cross-version isolation, and M7 `dept_activate` / `dept_submit_output` delegation.

## 2. Independent Suite Re-Execution (`44 / 44 PASS`, `$env:TEMP`)
- M8 Conformance (`%TEMP%\qa_m8_m8.json`): **7 / 7 PASS** (20 scenarios, Waterfall/Agile/Hybrid, `asymmetric_ed25519_verified: true`)
- M7 Conformance (`%TEMP%\qa_m8_m7.json`): **14 / 14 PASS**
- M6 Pilot (`%TEMP%\qa_m8_m6.json`): **14 / 14 PASS** (`ceo_uat_status: PENDING_CEO_REVIEW`)
- M5 Conformance (`%TEMP%\qa_m8_m5.json`): **9 / 9 PASS**

## 3. Independent Live Adversarial Probes (`5 / 5 PASS`, `%TEMP%\qa_m8_adv` cleaned up)
1. Waterfall route to `Design` before `Planning` & `Resourcing` → `exit 30`, `STAGE_GATE_UNMET`
2. Duplicate handover submission (`ho_plan_001`) → `exit 20`, `DUPLICATE_HANDOVER_SUBMISSION`
3. `workflow cancel` followed by `workflow resume` → `exit 20`, `INVALID_STATE_TRANSITION`
4. `workflow route --dept Maintenance` without `--ceo-reopen-maintenance` → `exit 30`, `MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN`
5. `workflow ceo-decision --decision approve --privileged-auth` without token → `exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`

## 4. Zero-Mutation & Host Proof
- Pre-QA baseline `%TEMP%\hc_m8_pre_qa_hashes.json`: `169 / 169` exact SHA-256 match (`0` added, `0` removed, `0` modified).
- `%LOCALAPPDATA%\holocube` exists: **`False`**.
