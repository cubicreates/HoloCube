# Holocube — M9 Environment and Release Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Schema Reference:** `core/schemas/deploy-record.schema.json`

---

## 1. Environment Inventory & Separation

Holocube maintains strict per-project, per-environment records under `.holocube/deployment/environments/<env>.json`:

- **`dev`** — Local/developer integration environment.
- **`test`** — Automated test environment.
- **`staging`** — Pre-production verification environment.
- **`production`** — Live customer environment (strictly gated behind Ed25519 CEO authorization; never executed in M9).

Each environment record is isolated by project ID, version ID, and environment name. Configuration files for `dev`, `test`, `staging`, and `production` cannot overwrite one another.

---

## 2. Secret Reference Management (Zero Plaintext Secrets)

Holocube enforces five-layer secret protection (D-14, D-20) across all deployment records:

1. **Reference-Only Storage:** Environment manifests accept only secret references prefixed with `env:`, `vault:`, `kms:`, or `secretref:`.
2. **Plaintext Secret Rejection:** `deploy env-register` and `deploy readiness` scan inputs for plaintext secret patterns (e.g., `sk-`, `ghp_`, `AKIA`, `BEGIN PRIVATE KEY`, inline `password=` / `token=`) and reject them with exit code `40`.
3. **Readiness Verification:** `deploy readiness` verifies that all required secret references are declared without writing or logging resolved secret values into `.holocube/`, Zone 3 ledgers, or stdout JSON.

---

## 3. Build, Packaging & Migration Validation

Before any deployment can reach `READY` status:

- **Build & Packaging:** A build artifact path and SHA-256 digest must be supplied and verified against the actual file on disk.
- **Database Migration Planning:** If a release includes schema/data migrations, it must declare:
  - Migration identifier and forward script/plan.
  - Explicit `reversible: true` declaration and a rollback plan/script.
  - A verified Zone 4 backup checkpoint (`backup_id`) predating execution.
- Irreversible migrations or missing backup checkpoints cause `deploy readiness` to fail closed (`NOT_READY`), blocking `deploy execute`.

---

## 4. Release Notes & Maintenance Handover

Upon verified non-production deployment completion, `deploy handover-maintenance`:

1. Writes a version-scoped release notes artifact under `.holocube/deployment/releases/`.
2. Emits a structured handover envelope to Maintenance referencing the deployed version, environment, build digest, migration status, and backup checkpoint.
3. Appends `DEPLOY_HANDOVER_TO_MAINTENANCE` to the Zone 3 Umbrella Ledger.
4. **Explicitly keeps Maintenance `DORMANT`** (handover delivery does not wake or activate Maintenance).

---

## 5. Honest Scope Boundaries

- **Automated in Holocube:** Schema validation, environment separation, secret-reference enforcement, artifact hashing, migration/backup gate checks, release notes generation, ledger logging.
- **Operator / External-Infrastructure Dependent:** Provisioning actual cloud servers, secret vaults (AWS KMS, HashiCorp Vault, etc.), and live production databases.
- **Deferred to M10+:** Live external cloud deployment adapters and CEO UAT sign-off.
