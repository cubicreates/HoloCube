# Holocube — M6 Security and Authorization Review (Remediated)

## 1. Original Finding `M6-SEC-01` (High) — Now Remediated

- **Original Finding (pre-remediation):** `holocube uninstall --purge-all --ceo-authorized --confirm-purge-data` and `holocube guard approve --action deploy_prod --ceo-authorized` accepted caller-supplied CLI flags as standalone proof of CEO identity. A non-interactive subprocess could self-assert both flags and purge a disposable `HOLOCUBE_HOME` (`exit 0`).
- **Original Evidence Preserved:** [m6-pilot-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-evidence.json)
- **Remediation Implemented:**
  - Added [ceo_auth.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ceo_auth.py) and [ceo-auth-token.schema.json](file:///d:/Github/RocketSingh/core/schemas/ceo-auth-token.schema.json).
  - Wired `verify_ceo_authorization()` into both `holocube_uninstall(..., purge_all=True)` ([lifecycle.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/lifecycle.py)) and `guard_approve()` for production deployments ([guard.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/guard.py)).
  - **Fail-closed boundary:** Bare CLI flags now ALWAYS fail closed in non-interactive sessions (`exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`).
  - **Cryptographic single-use tokens:** Bound to exact `operation`, exact canonical `target`, short `expires_utc` (<= 3600s), unique `nonce` persisted in a durable replay log (`.ceo-auth-nonces.jsonl` / `used-ceo-nonces.jsonl`), and HMAC-SHA256 verified against an out-of-band CEO key file strictly outside the repo and project/target workspace (`CEO_AUTH_KEY_UNSAFE_LOCATION` otherwise).
  - **Interactive TTY fallback:** Live TTY (`sys.stdin.isatty()`) requires typing a fresh random challenge code.
  - **Zero embedded signing secrets** in CLI, repo, or agent config.

## 2. Adversarial Verification Results (11 / 11 PASS — Disposable Directories Only)

Evidence: [m6-pilot-remediated-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m6-pilot-remediated-evidence.json) (`SEC-PURGE-AUDIT`)

1. Both old flags without genuine approval → blocked (`exit 30`, `CEO_AUTH_INTERACTIVE_OR_TOKEN_REQUIRED`).
2. Non-interactive subprocess invocation → blocked (`exit 30`).
3. Forged/invalid signature → blocked (`exit 40`, `CEO_AUTH_SIGNATURE_INVALID`).
4. Key placed inside target directory → blocked (`exit 40`, `CEO_AUTH_KEY_UNSAFE_LOCATION`).
5. Expired token → blocked (`exit 40`, `CEO_AUTH_TOKEN_EXPIRED`).
6. Token bound to wrong target directory → blocked (`exit 40`, `CEO_AUTH_TARGET_MISMATCH`).
7. Token bound to wrong operation → blocked (`exit 40`, `CEO_AUTH_OPERATION_MISMATCH`).
8. Valid signed single-use token on disposable home → succeeded (`exit 0`, `auth_method: "signed_single_use_token"`).
9. Replayed token after reinstall into same disposable home → blocked (`exit 40`, `CEO_AUTH_TOKEN_REPLAYED`).
10. Production deploy (`guard approve --action deploy_prod --ceo-authorized`) without token → blocked (`exit 30`); with valid signed token → succeeded (`exit 0`).
11. Real user data preserved (`%LOCALAPPDATA%\holocube` untouched: `False`).

## 3. Residual Limitations

- `holocube guard exec-checked` remains `APPLICATION_LEVEL` enforcement (not an OS sandbox).
- The out-of-band CEO key file must be protected by OS filesystem ACLs (or an external HSM/device) so an agent running as the same OS user cannot read it.
