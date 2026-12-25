# Holocube — M9 Deployment Operations Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Status:** Engineering Milestone Complete (Pending Independent QA; Production Deployment Prohibited in M9)  
**Authoritative Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (D-00 through D-25)

---

## 1. Plain-English Overview

In M9, the **Deployment** department is operationalized as a deterministic, SIRRP-protected release-preparation and deployment-management capability inside Holocube's primary CLI (`core/tools/holocube_cli/deploy_ops.py`).

Deployment manages environment inventories, secret reference validation, build/package verification, reversible database migration planning, Zone 4 backup checkpoint verification, deployment readiness assessment, non-production execution and rollback, release notes, and formal handover to Maintenance.

**Hard M9 Safety Boundary:** No real production deployment is executed in M9. Production deployment execution requires an authentic, single-use, target- and operation-bound Ed25519 CEO authorization token (and never accepts simulated approvals or plain CLI flags).

---

## 2. Implemented CLI Capabilities

All commands operate through the single canonical Holocube CLI (`holocube deploy ...`) and validate inputs against `core/schemas/deploy-record.schema.json`:

| Command | Purpose | Authority & Safeguards |
|---|---|---|
| `deploy env-register` | Registers or updates an environment record (`dev`, `test`, `staging`, `production`) under `.holocube/deployment/environments/`. | Rejects unknown environment names; enforces secret references only (`env:` / `vault:` / `kms:` / `secretref:`); blocks plaintext secret values (`sk-`, `ghp_`, `AKIA`, `BEGIN PRIVATE KEY`, `password=`, etc.). |
| `deploy readiness` | Evaluates deployment readiness for a project version and target environment, writing a readiness report under `.holocube/deployment/readiness/`. | Validates registered environment, build artifact digest, secret reference resolution, reversible migration plan + rollback script, and verified Zone 4 backup checkpoint. Records `DEPLOY_READINESS_ASSESSED` in the Zone 3 Umbrella Ledger. |
| `deploy execute` | Executes a non-production deployment (or validates the CEO authorization boundary for `production`) wrapped in a SIRRP transaction journal. | Fails closed if readiness is not `READY`. For `production`, requires an authentic Ed25519 CEO authorization token (`--ceo-auth-token` / `--ceo-public-key`) bound to `deploy_production` and the target project; explicitly rejects `--fixture-simulated-approval` (`exit 40`). On failure, performs verified rollback and records `DEPLOY_FAILED_ROLLED_BACK`. |
| `deploy handover-maintenance` | Produces release notes and a structured handover envelope from Deployment to Maintenance. | Records `DEPLOY_HANDOVER_TO_MAINTENANCE` in the Umbrella Ledger while preserving Maintenance in `DORMANT` state. |

---

## 3. Operational Classification Matrix

| Capability | Classification | Notes |
|---|---|---|
| Environment inventory & secret-reference validation | **Operational & Live-Tested** | Enforced deterministically in `deploy_ops.py` (`M9-DEPLOY-01`). |
| Build artifact & reversible migration + backup gate | **Operational & Live-Tested** | Blocks missing/irreversible migrations and missing Zone 4 backup checkpoints (`M9-DEPLOY-01`). |
| Non-production execution & verified rollback | **Operational & Live-Tested (Local/Simulated Target)** | Verified in disposable test workspaces with SIRRP journals (`M9-DEPLOY-02`). |
| Production deployment CEO authorization gate | **Operational & Live-Tested (Fail-Closed Gate)** | Blocks missing auth (`exit 30`) and simulated approvals (`exit 40`). Actual production infrastructure deployment is **prohibited in M9** and **external-infrastructure-dependent**. |
| Cloud / Kubernetes / CI-CD provider execution | **External-Infrastructure-Dependent / Deferred** | Holocube prepares, validates, and governs releases; external target execution depends on host/operator infrastructure and credentials. |
| CEO UAT & Production Release Acceptance | **CEO-Required / Deferred (`DEFERRED_BY_CEO / PENDING_CEO_REVIEW`)** | Not claimed in M9. |
