# Holocube Reusable Skills Infrastructure (`D-11`, `D-18`)

**Baseline:** Phase 1 Canonical Architecture Blueprint v1.0 (`0.4.0-m3`)  
**Schema:** `core/schemas/skill-manifest.schema.json`  
**Engine:** `core/tools/holocube_cli/skills_engine.py`

## 1. Skill Manifest & Lifecycle
Skills are structured JSON manifests (`skills/<id>/skill.json` for `GLOBAL`, `.holocube/skills/<id>/skill.json` for `PROJECT`, `core/platform-adapters/skills/<id>/skill.json` for `PLATFORM`) supporting `discover`, `validate`, `load`, `register`, `update` (SIRRP-protected), `deactivate`, and CEO-gated `promote`.

## 2. Security & Scope Governance
- **Untrusted Instruction Injection Detection:** Scans `description` and `execution_instructions` for governance/guard/QA/CEO-approval override attempts (`UNTRUSTED_INSTRUCTION_INJECTION`, `exit 40`).
- **Ownership & Permission Enforcement:** `skill load` verifies `owning_department` and checks every `required_permissions` entry through `guard_check()`.
- **No Auto-Promotion:** `skill register` restricts project registrations to `scope="PROJECT"`; `skill promote` requires explicit `--ceo-authorized` before copying to `<HOLOCUBE_HOME>/company/skills/`.
