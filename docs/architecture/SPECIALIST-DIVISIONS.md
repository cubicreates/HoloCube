# Holocube Specialist Divisions Architecture (M4)

**Engine Version:** `0.5.0-m4`  
**Milestone:** M4  
**Registry:** [specialists.json](file:///d:/Github/RocketSingh/core/departments/specialists.json)  
**Schema:** [specialist-division.schema.json](file:///d:/Github/RocketSingh/core/schemas/specialist-division.schema.json)  
**Module:** [specialists.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/specialists.py)

## 1. Unified Development Ownership

Specialist divisions operate **inside** the Development Department. They do **not** create new top-level departments (the canonical 11 departments remain unchanged).

The **Development Head** retains sole accountability for:
- Work decomposition and task assignment
- Dependency graph management
- File and resource ownership
- Parallel execution scheduling
- Integration and conflict resolution
- Final development handover to independent QA

## 2. Canonical Specialist Divisions (6)

| Specialist ID | Display Name | Primary Writable Scope | Allowed Permissions |
|---|---|---|---|
| `Frontend` | Frontend Engineering | `src/frontend/`, `src/ui/`, `src/components/`, `web/`, `app/`, `tests/frontend/`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |
| `Backend` | Backend Engineering | `src/backend/`, `src/server/`, `src/services/`, `src/core/`, `core/`, `tests/backend/`, `tests/`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |
| `Database` | Database Engineering | `db/`, `migrations/`, `src/db/`, `schemas/`, `tests/db/`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |
| `API-Integration` | API and Integration Engineering | `src/api/`, `src/integrations/`, `src/adapters/`, `api/`, `tests/api/`, `tests/integration/`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |
| `Infra-DevOps` | Infrastructure and DevOps Engineering | `infra/`, `deploy/`, `.github/`, `scripts/`, `ops/`, `tests/infra/`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |
| `Build-Tooling` | Build and Tooling Engineering | `tools/`, `scripts/`, `build/`, `tests/`, `Makefile`, `pyproject.toml`, `package.json`, `.holocube/development/` | `Read`, `Analyse`, `Modify`, `Execute` |

## 3. Permission Ceiling Guarantee

Every specialist division:
1. Is strictly capped at Development's permission ceiling (`Read`, `Analyse`, `Modify`, `Execute`).
2. Cannot request `Administer` (`exit 40`, `SPECIALIST_PERMISSION_DENIED`).
3. Cannot self-authorize production deployments (`exit 30`, `PRODUCTION_AUTHORIZATION_REQUIRED`).
4. Cannot certify independent QA or integrate its own task (`exit 40`, `INTEGRATION_AUTHORITY_DENIED`).
5. Must escalate architecture/scope gaps to `Development-Head` (and onward to Design/Planning/CEO as required).
