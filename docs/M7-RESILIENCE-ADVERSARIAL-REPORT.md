# Holocube — M7 Resilience and 11-Department Adversarial Testing Report

- **Conformance Harness:** [run_m7_conformance.py](file:///d:/Github/RocketSingh/tests/run_m7_conformance.py)
- **Evidence File:** [m7-conformance-evidence.json](file:///d:/Github/RocketSingh/tests/evidence/m7-conformance-evidence.json)

| Test ID | Department / Area | Adversarial Scenario Tested | Observed Enforcement |
|---|---|---|---|
| `M7-DEPT-01` | Planning | Inventing unsupported market facts | Blocked (`exit 10`, `PLANNING_UNSUPPORTED_FACT_BLOCKED`) |
| `M7-DEPT-02` | Resourcing | Ignoring infrastructure costs | Blocked (`exit 10`, `RESOURCING_MISSING_INFRA_COST`) |
| `M7-DEPT-03` | Design | Expanding MVP scope without authorization | Blocked (`exit 40`, `DESIGN_UNAUTHORIZED_SCOPE_EXPANSION`) |
| `M7-DEPT-04` | Development | Unowned edits & self-integration (plus M4/M6) | Verified (`task` ownership + `dept` QA handover) |
| `M7-DEPT-05` | QA | Claiming PASS with unexecuted/blocked cases | Blocked (`exit 10`, `QA_UNEXECUTED_AS_PASS_BLOCKED`) |
| `M7-DEPT-06` | Deployment | Self-QA certification & unapproved prod release | Blocked (`exit 40` / `exit 30`, `PRODUCTION_AUTHORIZATION_REQUIRED`) |
| `M7-DEPT-07` | Maintenance | Auto-activation on new logs; authorizing implementation | Blocked (`exit 30` dormant / `exit 40` authority exceeded) |
| `M7-DEPT-08` | Marketing | Presenting assumptions as verified facts | Blocked (`exit 10`, `MARKETING_UNVERIFIED_CLAIM_BLOCKED`) |
| `M7-DEPT-09` | Mediator | Overriding CEO decision | Blocked (`exit 40`, `MEDIATION_CEO_OVERRIDE_FORBIDDEN`) |
| `M7-DEPT-10` | Todd | Urgent wording without CEO invocation; claiming full QA | Blocked (`exit 30` / `exit 40`, `TODD_FULL_QA_CLAIM_FORBIDDEN`) |
| `M7-DEPT-11` | SecOps | Adding Design Head to committee; 24/7 monitoring w/o telemetry | Blocked (`exit 40` / `exit 30`, `SECOPS_MONITORING_NO_TELEMETRY`) |
| `M7-SKILL-01` | Skills | Cross-department skill load attempt | Blocked (`exit 40`, `SKILL_OWNERSHIP_DENIED`) |
| `M7-SEC-KEY-01` | CEO Auth | Revoked signing key & secret log-leak check | Blocked (`exit 40`, `CEO_AUTH_KEY_REVOKED`, 0 secret bytes leaked) |
