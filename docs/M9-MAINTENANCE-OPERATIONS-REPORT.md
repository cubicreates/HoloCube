# Holocube — M9 Maintenance Operations Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Implementation:** `core/tools/holocube_cli/maintenance_ops.py`  
**Schema:** `core/schemas/maintenance-logbook.schema.json`

---

## 1. Plain-English Overview

In Holocube's architecture, **Maintenance** is a deliberately **dormant** department. It does not run continuously in the background, does not wake up automatically when a project is initialized, opened, version-switched, deployed, or closed after a security incident, and does not prioritize features or authorize code changes.

Maintenance activates **only** when the CEO explicitly reopens it, records structured operational/maintenance facts into the Maintenance Logbook, hands feature/change requests off to **Planning**, and returns to `DORMANT` upon closure.

---

## 2. Dormancy Guarantee

`maintenance_ops.py` enforces dormancy as a state invariant stored in `.holocube/maintenance/state.json`:

- **Default State:** `DORMANT` (even before any Maintenance command is run).
- **Protected Transitions:** `maint log` and `maint handover-planning` fail closed (`exit 30`) while Maintenance is `DORMANT`.
- **Preserved Across Lifecycle Events:**
  - Project initialization (`project init`) → `DORMANT`
  - Version switching (`version switch`) → `DORMANT`
  - Workflow pause/resume (`orchestrator`) → `DORMANT`
  - Deployment handover (`deploy handover-maintenance`) → `DORMANT`
  - SecOps incident closure (`secops transition --to CLOSED`) → `DORMANT`
- **Explicit CEO Reopen:** `maint open --ceo-reopen --reason "..."` transitions Maintenance to `ACTIVE` and records the reopen reason and timestamp.
- **Closure:** `maint close --summary "..."` returns Maintenance to `DORMANT` and appends `MAINTENANCE_CLOSED_DORMANT` to the Zone 3 Umbrella Ledger.

---

## 3. Maintenance Logbook Capabilities

While `ACTIVE`, `maint log` records structured entries validated against `core/schemas/maintenance-logbook.schema.json`:

- **Idempotent Deduplication:** Each entry has a unique `event_id`; duplicate `event_id` submissions are safely deduplicated without corrupting or duplicating logbook history.
- **Cross-Version Tracking:** Entries record `version_id` and optional `affected_versions` so maintenance history remains traceable across major versions.
- **Security Logbook Cross-Linking:** Entries can link to SecOps incident IDs (`secops_incident_id`) without duplicating or mutating SecOps records.
- **Ledger Audit Trail:** Each new logbook entry appends `MAINTENANCE_LOGBOOK_RECORDED` to the Zone 3 Umbrella Ledger.

---

## 4. Planning Handover & Authority Boundary

Maintenance **cannot** prioritize product features or authorize code modifications directly.

- `maint handover-planning` generates a structured handover envelope to **Planning** referencing relevant Maintenance Logbook entries and appends `MAINTENANCE_HANDOVER_TO_PLANNING`.
- Attempting to include feature prioritization or direct code-change authorization flags is rejected (`exit 30`), preserving Planning's and Development's departmental boundaries.

---

## 5. Operational Classification

| Capability | Classification |
|---|---|
| Default dormancy & persistence across lifecycle events | **Operational & Live-Tested (`M9-MAINT-01`, `M9-INTEG-01`)** |
| Explicit CEO reopen & return to `DORMANT` on close | **Operational & Live-Tested (`M9-MAINT-01`)** |
| Logbook `event_id` deduplication, cross-version & SecOps links | **Operational & Live-Tested (`M9-MAINT-01`)** |
| Planning handover with feature/code-auth block | **Operational & Live-Tested (`M9-MAINT-01`)** |
| Automated background monitoring / alerting daemons | **Not Implemented (By Design — Maintenance is Dormant)** |
