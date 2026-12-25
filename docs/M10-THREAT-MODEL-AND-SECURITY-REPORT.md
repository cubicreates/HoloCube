# Holocube — M10 Threat Model and Security Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`

---

## 1. Application-Level vs. Operating-System Security Boundary

Holocube maintains strict honesty regarding enforcement strength:

- **Policy-Level (`guard check`) & Application-Level (`guard exec-checked`, CLI authority gates):** Enforced deterministically for every operation routed through Holocube's CLI.
- **Operating-System Sandbox:** Holocube does **not** ship or claim a cross-platform OS sandbox. As verified live in `M10-SEC-01`, commands executed directly outside the Holocube CLI are governed solely by host OS user permissions and the host AI coding environment's own sandbox (e.g., Windows AppContainer/Job Objects, Linux seccomp/namespaces/Bubblewrap, macOS Seatbelt/sandbox-exec).
- **Detective Backstop:** Direct edits made outside Holocube's wrapper are detected post-hoc via SHA-256 integrity checks (`guard verify-tree-unchanged`, `diag`, `ledger verify`).

---

## 2. CEO Authorization & Asymmetric Signing

- **Asymmetric Ed25519 Verification:** `ceo_auth.py` verifies OpenSSH Ed25519 signatures via native `ssh-keygen -Y verify` using **only the CEO's public key**. Private signing keys never touch Holocube, the repository, CLI arguments, or agent workspaces.
- **Token Controls (Live-Tested):** Single-use nonce replay store, strict UTC expiry (`<= 3600s`), exact operation + canonical target binding, key revocation list by SHA-256 fingerprint, and interactive TTY challenge fallback.
- **Residual Risk (Same-User Compromise & Hardware Signing):**
  - Under the same OS user account, a compromised host process with unrestricted OS access could tamper with host-level files outside Holocube's workspace.
  - Hardware-backed signing (TPM / FIDO2 / HSM) is **not live-tested** on this Windows host and remains a documented future enhancement.

---

## 3. Supply-Chain & Secrets Hardening

- **Zero Plaintext Secrets:** Static scan of `core/` and `skills/` confirmed 0 secret hits and 0 personal host paths. Deployment rejects plaintext secrets (`exit 40`), backups apply 5-layer secret redaction, and `release build` / `release verify` scan every packaged file and fail closed (`exit 40`) on any secret or personal host path match.
- **Archive Attacks Blocked (Live-Tested in `M10-SEC-01`):**
  - Zip Slip (`../escape.txt`) → `exit 40` (`ARCHIVE_PATH_TRAVERSAL`)
  - ZIP symlink entry → `exit 40` (`ARCHIVE_SYMLINK_FORBIDDEN`)
  - Leaked secret in archive → `exit 40` (`RELEASE_SECRET_OR_PATH_LEAK`)
  - 1-byte archive tamper → `exit 10` (`RELEASE_CHECKSUM_MISMATCH`)

---

## 4. Threat Model Matrix (Distinguishing Tested vs. Documented Mitigations)

| Threat | Mitigation in Holocube | Verification Status | Residual Risk |
|---|---|---|---|
| Malicious / compromised AI agent bypassing CLI | Post-hoc hash detection (`diag`, `guard verify-tree-unchanged`, `ledger verify`); Ed25519 public-key-only CEO auth prevents self-signing. | **Live-Tested (Application + Detective)** | Direct OS shell access outside Holocube requires host/OS sandbox. |
| Malicious project files / symlink escape | TOCTOU-hardened `paths.py`, symlink & reparse-point rejection (`M0-PATH-08`). | **Live-Tested (`PASS`)** | Kernel/OS bugs outside user-space checks. |
| Prompt injection via skill manifests | Strict schema & injection-pattern validation in `skills_engine.py` (`M3`). | **Live-Tested (`PASS`)** | Subtle semantic prompt manipulation requires human/QA review. |
| Unauthorized tool / privileged execution | `guard`, Maintenance dormancy, 5-member SecOps committee, Todd CEO gate, dual QA+SecOps verification. | **Live-Tested (`PASS`)** | Application-level boundary only. |
| Compromised third-party dependencies | **Zero external dependencies** (Python stdlib + Node.js stdlib only). | **Live-Tested (`PASS`)** | Host Python/Node/Git runtime provenance remains operator-managed. |
| Malicious update / release packages | `release verify`, Zip Slip & symlink blocks, SHA-256 manifest + `SHA256SUMS.txt`, staged rollback. | **Live-Tested (`PASS`)** | External distribution channel TLS/PGP signing deferred to GA. |
| Credential theft / log leakage | 5-layer backup redaction, reference-only Deployment secrets, release leak scanner. | **Live-Tested (`PASS`)** | Same-user OS credential theft requires host OS isolation. |
| Cross-project / cross-version access | Independent `.holocube/`, scoped Zone 3 project ledgers, Multiverse version records. | **Live-Tested (`PASS`)** | OS-level filesystem permissions remain user-scoped. |
| Destructive operations (`uninstall --purge-all`, prod deploy) | Single-use Ed25519 CEO auth token or live TTY challenge; simulated approvals rejected (`exit 40`). | **Live-Tested (`PASS`)** | Physical/same-user host compromise. |
| Recovery / backup compromise | Hash-chained manifests, external anchor verification, Level 3 `test-restore`, never prune last known-good backup. | **Live-Tested (`PASS`)** | Off-host storage durability depends on operator backup target. |
