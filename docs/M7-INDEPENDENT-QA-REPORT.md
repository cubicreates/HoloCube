# Holocube — M7 Independent QA Report

- **Subagent ID:** `a2d32d29-7ea7-4470-ae83-248348247ef0` (strict read-only charter)
- **Verdict:** **`PASS`**
- **Date:** 2026-12-25

## 1. Contract & Schema Inspection — PASS
- All 11 canonical departments define all 15 required contract fields (+ `department_id` & `governance_flags`) in [operating-contracts.json](file:///d:/Github/RocketSingh/core/departments/operating-contracts.json).
- `permission_ceiling` matches `allowed_permissions` in [departments.json](file:///d:/Github/RocketSingh/core/departments/departments.json) across all 11 departments.
- Verified SecOps 5-member committee excludes `Design-Head`, Maintenance is dormant by default, Todd requires explicit CEO invocation, and Planning/Resourcing/Marketing/Mediator are `external_first`.

## 2. Independent Suite Re-Execution (`59 / 59 PASS`, `$env:TEMP`)
- M7 Conformance (`%TEMP%\qa_m7_m7.json`): **14 / 14 PASS** (exit `0`)
- M6 Pilot Remediated (`%TEMP%\qa_m7_m6.json`): **14 / 14 PASS** (exit `0`)
- M3 Conformance (`%TEMP%\qa_m7_m3.json`): **11 / 11 PASS** (exit `0`)
- M4 Conformance (`%TEMP%\qa_m7_m4.json`): **11 / 11 PASS** (exit `0`)
- M5 Conformance (`%TEMP%\qa_m7_m5.json`): **9 / 9 PASS** (exit `0`)

## 3. Independent Live Adversarial Probes (`7 / 7 PASS`, `%TEMP%\qa_m7_adv` cleaned up)
1. Maintenance activation without `--ceo-reopen-maintenance` → `exit 30`, `MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN`
2. Todd activation with urgent trigger without `--ceo-explicit-invoke` → `exit 30`, `TODD_EXPLICIT_CEO_INVOCATION_REQUIRED`
3. SecOps activation with `--committee-member Design-Head` → `exit 40`, `SECOPS_COMMITTEE_COMPOSITION_INVALID`
4. SecOps claiming 24/7 monitoring without `--telemetry-deployed` → `exit 30`, `SECOPS_MONITORING_NO_TELEMETRY`
5. Design submitting `unapproved_scope_expansion: true` → `exit 40`, `DESIGN_UNAUTHORIZED_SCOPE_EXPANSION`
6. Mediator submitting `overrides_ceo_decision: true` → `exit 40`, `MEDIATION_CEO_OVERRIDE_FORBIDDEN`
7. Wrong-department load of `holocube-secops-incident` by `Design` → `exit 40`, `SKILL_OWNERSHIP_DENIED`

## 4. Zero-Mutation & Host Isolation Proof
- Pre-QA baseline `%TEMP%\hc_m7_pre_qa_hashes.json`: `BASELINE_FILES=153`, `CURRENT_FILES=153`, `ADDED=0`, `REMOVED=0`, `MODIFIED=0` (100% SHA-256 match).
- `%LOCALAPPDATA%\holocube` exists: **`False`**.
