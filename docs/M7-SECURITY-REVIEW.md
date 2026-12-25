# Holocube — M7 Security Review (M6 Carry-Forward Audit)

## 1. CEO Authorization & Signing-Key Trust Boundary

- **Verification vs Issuance (Explicit Distinction):**
  - Holocube CLI (`ceo_auth.py`) **verifies** HMAC-SHA256 single-use tokens (`verify_ceo_authorization`); it does **not** embed a signing key and does **not** issue tokens automatically for agents.
  - Token **issuance** must occur out-of-band by the CEO using a key stored strictly outside the repository, project workspace, and `<HOLOCUBE_HOME>` (`CEO_AUTH_KEY_UNSAFE_LOCATION` enforces this boundary).
- **Honest Trust-Boundary Finding (Same-OS-User Threat Model):**
  - Because HMAC-SHA256 is symmetric, if the CEO stores the verification key in a file readable by the same Windows/POSIX user account under which an AI coding agent executes, an agent with arbitrary shell access could read that file and forge a token.
  - **Recommended production hardening (future asymmetric upgrade):** Move to asymmetric Ed25519 / OS-hardware-backed signing (private key stays on CEO hardware/passkey; Holocube holds only the public key).
- **Key Rotation & Revocation (Added in M7):**
  - Added SHA-256 fingerprint revocation check via `HOLOCUBE_CEO_REVOKED_KEYS_FILE` in [ceo_auth.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ceo_auth.py) (`exit 40`, `CEO_AUTH_KEY_REVOKED`), verified in `M7-SEC-KEY-01`.
  - Verified zero raw key bytes or reusable tokens are leaked in error messages, audit logs, or ledger events.

## 2. Preserved Limitations (Honest Carry-Forward)

- **Power-Loss / Kernel Crash:** Controlled OS `subprocess.terminate()` mid-staging was tested in M6; real power-loss / kernel crash mid-NTFS-rename remains untested.
- **Application vs OS Security:** `guard exec-checked` is `APPLICATION_LEVEL` enforcement, not an OS sandbox.
- **Platform Compatibility:** Antigravity is `locally_inspected`; Claude Code CLI and Codex CLI remain `documentation_verified` (not installed on this Windows host).
- **CEO UAT:** Remains **`PENDING_CEO_REVIEW`** (explicitly deferred; never claimed accepted).
