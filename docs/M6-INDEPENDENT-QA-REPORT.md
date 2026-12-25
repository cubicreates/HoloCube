# Holocube — M6 Independent QA Report (Post-Remediation)

## 1. Original Pre-Remediation Audit (Preserved)
- **Subagent ID:** `b18b6c8c-2616-4714-83b3-1e5d93758ca9` (2026-12-24)
- **Original Verdict:** `FAIL` (strict gate) / `PASS WITH FINDINGS` (`11/13` pilot; open findings `M6-SEC-01` High and `M6-INT-01` Low-Medium).

## 2. Post-Remediation Independent Read-Only QA Audit
- **Subagent ID:** `6848514e-5203-4366-85d3-7e98aff059d6` (strict read-only charter, 2026-12-25)
- **Final Verdict:** **`PASS`**

### Code Audit Confirmed
- **`M6-SEC-01`:** Zero embedded signing secrets in [ceo_auth.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ceo_auth.py); bare CLI flags fail closed (`exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`) in non-interactive sessions for both `uninstall --purge-all` and `guard approve --action deploy_prod`; HMAC-SHA256 tokens verified constant-time against out-of-band key strictly outside repo/target, bound to exact `operation` + `target`, time-limited (`1s..3600s`), and replay-protected via fsynced nonce ledger.
- **`M6-INT-01`:** `.holocube/VERSION-HISTORY.md` is **NOT** excluded from `_protected_tree_hashes()` in [guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py); read-only QA audit window defers workspace mirror sync while durably recording Zone 3 events; external tampering of `.holocube/VERSION-HISTORY.md` still triggers `exit 20` (`PROTECTED_TREE_MODIFIED`).

### Independent Suite Re-Execution (`74 / 74 PASS`, `$env:TEMP`)
- M6 Remediated Pilot (`%TEMP%\qa_m6r_pilot.json`): **14 / 14 PASS** (exit `0`)
- M3 Conformance (`%TEMP%\qa_m6r_m3.json`): **11 / 11 PASS** (exit `0`)
- M5 Conformance (`%TEMP%\qa_m6r_m5.json`): **9 / 9 PASS** (exit `0`)
- M0 Conformance (`%TEMP%\qa_m6r_m0.json`): **40 / 40 PASS** (exit `0`)

### Independent Adversarial Probes (`%TEMP%\qa_m6r_adv`, cleaned up — `3 / 3 PASS`)
1. `uninstall --purge-all --ceo-authorized --confirm-purge-data` (no token) → `exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`, `PROBE1_HOME_INTACT=True`.
2. `guard approve --scope PROJECT --action deploy_prod --ceo-authorized` (no token) → `exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`.
3. External tamper of `.holocube/VERSION-HISTORY.md` during active `guard snapshot-tree` window → `exit 20`, `PROTECTED_TREE_MODIFIED`.

### Zero-Mutation & Host Isolation Proof
- Baseline `%TEMP%\hc_m6r_pre_qa_hashes.json`: `PRE_COUNT=136`, `CURR_COUNT=136`, `ADDED=[]`, `REMOVED=[]`, `MODIFIED=[]`, **`EXACT_MATCH=True`**
- `%LOCALAPPDATA%\holocube` exists: **`False`**
- Original evidence [m6-pilot-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-evidence.json) preserved; CEO UAT remains **`PENDING_CEO_REVIEW`**.
