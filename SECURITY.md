# Security Policy — Holocube

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.25.12.26` (`main`) | Yes |
| `< 1.0.0-rc.1` | No |

## Honest Security Architecture & Boundaries

Holocube is designed with **defense-in-depth at the application and policy layer**, and discloses its boundaries honestly:

1. **Application-Level vs. OS-Level Enforcement:**
   - `holocube guard`, read-only QA tree snapshots (`guard verify-tree-unchanged`), and department permission ceilings provide **policy-level and application-level enforcement**, **not** an OS kernel sandbox.
   - Host tool-approval prompts, containerization, and OS permissions remain the primary OS-level boundary.
2. **Sidebar-Powered Strix Security QA Scope:**
   - Holocube's offensive security playbooks (`resources/security-playbooks/`) are strictly restricted to **`localhost`, `127.0.0.1`, or explicitly authorized staging targets**. Never run dynamic attack tests against third-party or unauthorized production infrastructure.
3. **Loopback-Only Local CEO Dashboard:**
   - `holocube dashboard serve` refuses to bind to non-loopback addresses (`0.0.0.0` or LAN IPs) fail-closed (`DASHBOARD_NON_LOOPBACK_DENIED`).
4. **Zero-Secret & Supply-Chain Hygiene:**
   - Zone 4 backups apply 5-layer secret defense (denylist, allowlist, content scan, structured redaction, fail-closed quarantine).
   - Release builds (`holocube release build` / `release verify`) reject Zip Slip path traversal, ZIP symlinks, API keys/private keys, and personal host paths fail-closed.
   - Production deployments and destructive full-data purges require cryptographic single-use CEO authorization tokens (Ed25519 via OpenSSH `ssh-keygen`).

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Instead:
1. Use GitHub's **Private Vulnerability Reporting** ("Security" → "Advisories" → "Report a vulnerability") on `cubicreates/HoloCube`.
2. Include a clear description, affected file paths or CLI commands, reproduction steps (or PoC), and potential impact.
3. We aim to acknowledge reports within **72 hours** and provide a remediation plan or fix verification promptly.
