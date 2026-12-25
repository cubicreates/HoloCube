# Holocube — M9 Rollback and Recovery Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Governing Decisions:** D-13, D-14, D-21 (SIRRP)

---

## 1. SIRRP-Protected Deployment Execution

Every `deploy execute` invocation is wrapped in Holocube's existing M2 SIRRP engine (`sirrp_begin`, `sirrp_step`, `sirrp_complete` / `sirrp_fail`):

1. **Pre-Flight Gate:** Confirms `readiness == READY`, verified Zone 4 backup checkpoint, and (for `production`) valid single-use Ed25519 CEO authorization.
2. **Transaction Open (`sirrp_begin`):** Creates a durable transaction journal under `.holocube/runtime/sirrp/` referencing the target environment, release version, and pre-deployment backup checkpoint.
3. **Execution Phase (`sirrp_step` → `EXECUTION_CONFIRMED_STARTED`):** Records deployment start and writes the staged deployment state.
4. **Verification & Completion (`sirrp_step` → `COMPLETION_VERIFIED`):** Verifies post-deployment target state before marking the deployment `SUCCEEDED` and recording `DEPLOY_EXECUTED_NONPROD` in the Zone 3 ledger.

---

## 2. Failure Detection & Verified Rollback

When a deployment encounters an error (verified live in `M9-DEPLOY-02` via controlled failure injection on a disposable `staging` environment):

1. Deployment halts immediately and does **not** report success.
2. Rollback restores the previous known-good deployment state (and references the verified Zone 4 backup checkpoint for data/migration recovery).
3. Rollback performs post-rollback verification against the actual filesystem state before marking the outcome `ROLLED_BACK`.
4. The SIRRP transaction is closed with failure/rollback evidence preserved, and `DEPLOY_FAILED_ROLLED_BACK` is recorded in the Zone 3 Umbrella Ledger.

---

## 3. Recovery Boundaries & Honest Limitations

| Scenario | Status | Evidence / Limitation |
|---|---|---|
| Controlled non-prod deployment failure & verified rollback | **Live-Tested (`PASS`)** | Verified in `M9-DEPLOY-02` on disposable staging workspace. |
| SIRRP journal creation, step transitions, and evidence preservation | **Live-Tested (`PASS`)** | Reuses M2 SIRRP engine (`M2` 18/18 + `M9-DEPLOY-02`). |
| Actual power-loss / kernel crash mid-NTFS rename | **Unverified / Known Platform Limitation** | Carried forward honestly from M2/M6/M7/M8; cannot be simulated safely without host kernel fault injection. |
| Live production database rollback | **External-Infrastructure-Dependent / Prohibited in M9** | Requires operator-managed production DB infrastructure and CEO authorization. |
