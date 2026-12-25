# Holocube — M9 Security and Authority Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Governing Decisions:** D-00 through D-25 (especially D-14, D-18, D-20, D-21, M6-SEC-01, M8 Ed25519 CEO Auth)

---

## 1. Authority Boundaries Enforced in M9

| Action | Required Authority | Enforcement Mechanism |
|---|---|---|
| Production deployment (`deploy execute --env production`) | Authentic, single-use, time-limited, target- and operation-bound **Ed25519 CEO authorization token** | `ceo_auth.py` asymmetric signature verification + replay store (`deploy_ops.py`). Rejects missing auth (`exit 30`) and `--fixture-simulated-approval` (`exit 40`). |
| Maintenance activation (`maint open`) | Explicit CEO reopen (`--ceo-reopen`) | State machine gate in `maintenance_ops.py`; blocks `log` and `handover-planning` while `DORMANT` (`exit 30`). |
| Maintenance feature prioritization / code authorization | **Prohibited for Maintenance** (belongs to Planning / Development) | Explicitly blocked in `maint handover-planning` (`exit 30`). |
| Emergency Security Committee membership | Exact 5-member roster: `CEO`, `SecOps-Head`, `Development-Head`, `QA-Head`, `Todd` | Strict allowlist in `secops_ops.py`; rejects `Design-Head` or unlisted actors (`exit 40`). |
| Invoking Todd (Emergency Division) | Explicit CEO invocation (`--ceo-invoked-todd`) | Authority gate in `secops transition` (`exit 30`). |
| Permanent security remediation | Development department (`--remediated-by Development`) | Authority gate in `secops transition` (`exit 30`). |
| Security remediation verification | Independent **QA + SecOps** (`--verified-by-qa` AND `--verified-by-secops`) | Dual-verification gate in `secops transition` (`exit 30`). |
| Secret handling in Deployment | References only (`env:`, `vault:`, `kms:`, `secretref:`) | Plaintext pattern scanner + prefix validator (`exit 40`). |

---

## 2. Carry-Forward Security Limitations (Preserved Honestly)

1. **Application-Level vs. OS-Level Enforcement:**
   - Holocube's permission guard (`guard exec-checked`) and CLI authority gates are **application-level** controls, not an operating-system sandbox. Processes executed outside the Holocube CLI are governed by host OS permissions and platform sandboxing.
2. **Ed25519 CEO Signing vs. Hardware-Backed Signing:**
   - M8 migrated CEO authorization verification to asymmetric Ed25519 (`C:\Windows\System32\OpenSSH\ssh-keygen.exe`), separating verification (public key) from signing (private key). Hardware-backed signing (TPM / FIDO2 / HSM) is **not live-tested** on this Windows host.
3. **Monitoring Honesty:**
   - Holocube does not deploy or claim 24/7 continuous security telemetry; local operations are honestly classified as `EVENT_DRIVEN_LOCAL`.
4. **No Real Production Credentials or Targets Touched:**
   - Zero production environments, zero real user data, and zero `%LOCALAPPDATA%\holocube` directories were modified during M9.
