# Holocube — M8 Security and Authority Report (Asymmetric Ed25519 Upgrade)

## 1. M7 Carry-Forward Remediated: Asymmetric Ed25519 CEO Signing

- **Implementation:** [ceo_auth.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/ceo_auth.py) + [ceo-auth-token.schema.json](file:///d:/Github/RocketSingh/core/schemas/ceo-auth-token.schema.json).
- **How It Works (Zero Third-Party Dependencies):**
  - Uses native OpenSSH `ssh-keygen -Y verify` (`signature_algorithm: "ed25519_ssh"`, namespace `holocube-ceo-auth`).
  - **Key Separation:** The CEO keeps the Ed25519 **private key** strictly offline / outside agent reach. Holocube only reads the **public key** (`ssh-ed25519 ...`) to verify signatures — giving agents verification-only capability without signing authority!
  - Preserves exact `operation` binding, exact canonical `target` binding, short expiry (`1s..3600s`), single-use replay ledger, and SHA-256 key fingerprint revocation (`HOLOCUBE_CEO_REVOKED_KEYS_FILE`).
  - Retains backward compatibility with M6/M7 HMAC-SHA256 tokens.
- **Honest Residual Limitation:** Hardware-backed signing (YubiKey/FIDO2/TPM) is not live-tested on this host; software Ed25519 keypair separation with OS file permissions on the private key is the strongest zero-dependency practical baseline here.

## 2. Orchestration Isolation & Guard Enforcement

- Orchestration cannot bypass department guards: `workflow route` and `workflow submit-handover` delegate directly to M7's `dept_activate` / `dept_submit_output` and M3/M4's `guard`.
- Verified cross-project isolation, cross-version isolation (`CROSS_VERSION_WORKFLOW_DENIED`, `exit 40`), QA read-only enforcement, Maintenance dormancy, Todd CEO invocation gate, and SecOps committee integrity.
- `workflow overview` never exposes secrets, credentials, or private signing material.
