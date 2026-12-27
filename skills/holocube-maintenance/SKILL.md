---
name: holocube-maintenance
description: MNC Maintenance Department & Agile Loop Controller. Handles post-launch bug triage (via QA Gate 0 first), dependency/security patches, blameless postmortems, and routes new v2 features back into Planning to complete the Agile cycle.
---

# Holocube Maintenance Department — Operations & Agile Iteration Loop

## 1. Role
Keep the live product healthy after launch and close the **Agile SDLC loop** cleanly back to Planning whenever the product evolves.

## 2. Three Maintenance Tracks

### Track A — Bug Reports & Production Incidents
1. **Never Jump Straight to Patching:** Route every reported production bug through **`holocube-qa-verify` Gate 0 (Environment & Fault-Isolation Triage)** first (check logs, runtime env, deployment config, `/watch` video evidence) to separate environment/config issues from actual code bugs.
2. Once reproduced as a real code defect, create a targeted Beads task (`holocube backlog create`) and route to **`holocube-dev-implement`** (TDD regression test + fix + Code Goldfish) → **`holocube-qa-verify`** → **`holocube-deploy`**.
3. For major incidents, append a concise **Blameless Postmortem** (Timeline, Root Cause, Fix, Prevention) to `.holocube/docs/POSTMORTEMS.md`.

### Track B — Routine Hygiene & Security Patches
- Audit outdated dependencies, CVEs, and deprecation warnings (use **`holocube-docs` / Context7** to verify breaking changes for the target library version before upgrading).
- Apply scoped upgrades in a clean branch, run the full test suite + QA smoke check, and ship via **`holocube-deploy`**.

### Track C — New Features & v2 Roadmap (Agile Loop Back to Planning!)
- When the user asks for a **new feature, major redesign, or v2 release**, do **NOT** hack it into maintenance silently.
- Summarize the current live state from `.holocube/docs/RELEASES.md` + `holocube prime` and route straight back to **`holocube-planning-handover`** to start the next Agile Sprint / Iteration cleanly!
- *(If the user explicitly says it's a tiny 5-minute urgent add-on, route to **`holocube-override`** instead.)*
