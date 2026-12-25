# Holocube — M7 Skills Capability Report

**Total Canonical Skills:** `8` (5 from M3–M4 + 3 added strictly where useful in M7; NOT artificially inflated to 11).

| Skill ID | Owning Department | Scope | Milestone | Purpose |
|---|---|---|---|---|
| `holocube-planning-handover` | Planning | GLOBAL | M3 | External-first Planning discovery & Mega Prompt handover |
| `holocube-qa-verify` | QA | GLOBAL | M3 | Read-only independent QA verification |
| `holocube-dev-implement` | Development | GLOBAL | M3 | SIRRP-guarded Development implementation |
| `holocube-version-branch` | Development | GLOBAL | M4 | Independent major version branching & lifecycle |
| `holocube-specialist-coord` | Development | GLOBAL | M4 | Specialist task ownership & verified integration |
| `holocube-resourcing-feasibility` | Resourcing | GLOBAL | **M7 (new)** | Feasibility, infra/cost separation & Mini/Medium/Mega classification |
| `holocube-design-spec` | Design | GLOBAL | **M7 (new)** | Architecture/UI/DB/API/Security spec protecting MVP scope |
| `holocube-secops-incident` | SecOps | GLOBAL | **M7 (new)** | DEFCON1/DEFCON3 containment, 5-member committee & forensics |

## Why Other Departments Remain Native Contracts (No Bloat)
- **Deployment:** Production gating lives natively in `guard` + `ceo_auth.py` + SIRRP.
- **Maintenance:** Intentionally dormant until CEO reopen; handled natively via `dept activate --ceo-reopen-maintenance` + `ledger` + `version-branch security-maint`.
- **Marketing & Mediator:** External-first Mega Prompt workflows already handled natively by `handover` + `dept`.
- **Todd:** Intentionally rare CEO-gated emergency division; no routine skill created to avoid accidental invocation.
