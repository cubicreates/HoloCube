# Departmental Capability & Skills Gap Report (M4 Follow-Up)

**Engine Version:** `0.5.0-m4`  
**Canonical Departments:** `11` ([departments.json](file:///d:/Github/RocketSingh/core/departments/departments.json))  
**Canonical Skills:** `5` (3 from M3 + 2 added strictly for M4 scope)

## 1. Department-by-Department Assessment

| Department | Execution Mode | Existing Skills | Assessment | Action in M4 |
|---|---|---|---|---|
| **Planning** | `external_first` | `holocube-planning-handover` | Adequate foundation via Mega Prompts & handover validation. | None (avoid bloat) |
| **Resourcing** | `external_first` | *(Uses Planning handover envelope)* | Native external-AI responsibility; reusable feasibility skill deferred to M5/post-M4. | Documented gap |
| **Design** | `in_ide` | *(None yet)* | Native architectural spec responsibility; UI/Stitch adapter skill deferred outside M4. | Documented gap |
| **Development** | `in_ide` | `holocube-dev-implement`, `holocube-version-branch` **(new)**, `holocube-specialist-coord` **(new)** | Core M4 scope: version branching and 6 specialist divisions coordinated by Development Head. | Added 2 M4 skills |
| **QA** | `in_ide_isolated` | `holocube-qa-verify` | Adequate read-only verification skill paired with `guard verify-tree-unchanged`. | None |
| **Deployment** | `in_ide` | *(None yet)* | CEO-gated production deploy checks live natively in Guard + Deployment contract. Dedicated release-checklist skill deferred to M5. | Documented gap |
| **Maintenance** | `in_ide` | *(None yet)* | Version-level `security-maint` covers older-version lineage in M4; logbook skill deferred. | Documented gap |
| **Marketing** | `external_first` | *(Uses handover envelope)* | External-first; no in-IDE skill needed in M4. | None |
| **SecOps** | `in_ide_isolated` | *(None yet)* | Native contract + SIRRP forensics + version security maintenance. Dedicated incident-triage skill deferred. | Documented gap |
| **Todd** | `in_ide_emergency` | *(None yet)* | Intentionally rare CEO-gated emergency division; no routine skill created to avoid accidental activation. | Native only |
| **Mediator** | `external_first` | *(None yet)* | External-first arbitration register; handled via handover envelopes. | Native only |

## 2. Skills Added in M4 (Strictly Scoped)

1. [holocube-version-branch/skill.json](file:///d:/Github/RocketSingh/skills/holocube-version-branch/skill.json) — clean-worktree version branching, explicit decision inheritance, archival, and security maintenance.
2. [holocube-specialist-coord/skill.json](file:///d:/Github/RocketSingh/skills/holocube-specialist-coord/skill.json) — specialist division assignment, file ownership, parallel batching, handover, and verified integration.
