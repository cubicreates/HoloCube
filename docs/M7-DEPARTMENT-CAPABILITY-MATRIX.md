# Holocube — M7 Department Capability Matrix

**Engine Version:** `0.7.0-m7`  
**Honesty Rule:** No department is labeled "Fully operational" merely because a manifest exists; external-first and host-dependent constraints are stated plainly.

| # | Department | Execution Mode | Status | Rationale & Actual Operational Capability |
|---|---|---|---|---|
| 1 | **Planning** | `external_first` | **Operational with limitations** | 15-point contract, `dept activate`/`submit-output`, unsupported-fact guard, `holocube-planning-handover` skill, Mega Prompt generation & revision lineage. External AI execution requires manual CEO courier (by design). |
| 2 | **Resourcing** | `external_first` | **Operational with limitations** | 15-point contract, `holocube-resourcing-feasibility` skill, infra-cost & AI-vs-human-labor guard, `Mini`/`Medium`/`Mega` validation, Mega Prompt courier. Manual CEO courier required (by design). |
| 3 | **Design** | `in_ide` | **Operational with limitations** | 15-point contract, `holocube-design-spec` skill, writable path enforcement (`.holocube/specs/`, `docs/`), unauthorized scope-expansion block. Optional Google Stitch MCP not live-invoked in M7. |
| 4 | **Development** | `in_ide` | **Fully operational** | Unified Development Head + 6 specialist divisions (`Frontend`, `Backend`, `Database`, `API-Integration`, `Infra-DevOps`, `Build-Tooling`), file-ownership conflicts, parallel batch planning, verified integration, version branching, SIRRP, and 3 canonical skills. |
| 5 | **QA** | `in_ide_isolated` | **Fully operational** | Strictly read-only audit window (`guard snapshot-tree` / `verify-tree-unchanged` with `M6-INT-01` fix), `Modify` denial, `exec-checked` pre-exec block, unexecuted-as-PASS block, `holocube-qa-verify` skill. |
| 6 | **Deployment** | `in_ide` | **Operational with limitations** | 15-point contract, self-QA block, cryptographic/TTY CEO authorization gate for production (`ceo_auth.py`), SIRRP & backup hooks. Live cloud/CI production deployment execution is intentionally prohibited in M7. |
| 7 | **Maintenance** | `dormant_until_ceo_reopen` | **Fully operational** | Strictly dormant by default (`MAINTENANCE_DORMANT_REQUIRES_CEO_REOPEN`), explicit CEO reopen (`MAINTENANCE_REOPENED_BY_CEO`), authority guard blocking unauthorized feature prioritization/implementation, version `security-maint` lineage. |
| 8 | **Marketing** | `external_first` | **Operational with limitations** | 15-point contract, external-first Mega Prompt courier, unverified-claim / assumptions-as-facts guard. Manual CEO courier required (by design). |
| 9 | **Mediator** | `external_first` | **Operational with limitations** | 15-point contract, external-first arbitration Mega Prompt, CEO-override & silent-architecture-change block, Zone 3 `ARBITRATION_RECORDED` support. Manual CEO courier required (by design). |
| 10 | **Todd** | `explicit_ceo_only` | **Fully operational** | Explicit CEO invocation required (`TODD_EXPLICIT_CEO_INVOCATION_REQUIRED` blocks urgent wording alone), full-QA-claim block, SIRRP checkpoint integration, mandatory post-incident QA cleanup handover. |
| 11 | **SecOps** | `incident_or_ceo` | **Operational with limitations** | 15-point contract, `holocube-secops-incident` skill, DEFCON1/DEFCON3 validation, 5-member Emergency Security Committee enforcement (blocking Design Head), telemetry-required monitoring guard. No live 24/7 SIEM/alerting backend deployed. |
