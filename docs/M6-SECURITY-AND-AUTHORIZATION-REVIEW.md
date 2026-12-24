# Holocube — M6 Security and Authorization Review

## 1. Finding `M6-SEC-01` — Destructive-Operation Authorization (High)

- **Area Tested:** `holocube uninstall --purge-all --ceo-authorized --confirm-purge-data`
- **Actual Boundary:** **Application-level caller-supplied CLI flags only.** There is **no** cryptographic user identity verification or out-of-band approval challenge.
- **Empirical Proof (Disposable Pilot Home Only):**
  1. `uninstall --purge-all` without flags → blocked (`exit 30`, `PURGE_REQUIRES_CEO_AUTH`).
  2. `uninstall --purge-all --ceo-authorized --confirm-purge-data` executed by a **non-interactive Python subprocess** → **succeeded (`exit 0`, `purged_all: true`)**, deleting `company/`, `projects/`, and `backups/` in `disposable_purge_home`.
- **Real User Data Touched:** **None** (disposable temp directory only; `%LOCALAPPDATA%\holocube` never existed).
- **Assessment:** Any agent or script running under the same OS user account that can invoke the CLI can self-assert CEO authorization flags. CLI flags must **never** be represented as authenticated CEO approval.
- **Recommended Remediation (Pre-Production Gate):**
  1. Require an interactive TTY confirmation prompt for `--purge-all` and production deploy gates (non-overridable by flags alone in non-interactive shells), **and/or**
  2. Require a short-lived signed approval token generated outside the agent's execution environment.

## 2. Application-Level vs OS-Level Security Boundary

- `holocube guard exec-checked` provides **`APPLICATION_LEVEL`** enforcement: it blocks unauthorized commands *invoked through Holocube CLI* before `subprocess.run`.
- It is **not** an operating-system sandbox: commands executed directly in a shell or by another tool outside Holocube bypass it.
- Host-level preventive sandboxing depends on the host AI platform and OS configuration.
