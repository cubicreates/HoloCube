# Holocube — M7 Common 15-Point Department Operating Contracts

- **Schema:** [department-contract.schema.json](file:///d:/Github/RocketSingh/core/schemas/department-contract.schema.json)
- **Canonical Contracts:** [operating-contracts.json](file:///d:/Github/RocketSingh/core/departments/operating-contracts.json)
- **Activity Schema:** [department-activity.schema.json](file:///d:/Github/RocketSingh/core/schemas/department-activity.schema.json)
- **Runtime Engine:** [departments_engine.py](file:///d:/Github/RocketSingh/core/tools/holocube_cli/departments_engine.py)

Every one of the 11 canonical departments (`Planning`, `Resourcing`, `Design`, `Development`, `QA`, `Deployment`, `Maintenance`, `Marketing`, `Mediator`, `Todd`, `SecOps`) defines all 15 required contract fields:
1. `department_id`
2. `head_and_responsibilities`
3. `activation_conditions` (`mode`, `triggers`, `prohibited_triggers`)
4. `required_inputs`
5. `preconditions`
6. `execution_procedure`
7. `available_tools_and_skills`
8. `permission_ceiling` (verified equal to `core/departments/departments.json`)
9. `prohibited_actions`
10. `required_outputs`
11. `handover_destinations`
12. `failure_handling`
13. `escalation_conditions`
14. `documentation_requirements`
15. `verification_requirements`

CLI commands:
- `holocube dept list`
- `holocube dept inspect --dept <Name>`
- `holocube dept activate --project-dir . --dept <Name> --task-id <id> [...]`
- `holocube dept submit-output --project-dir . --activity-id <id> --deliverables-json '{...}' [--next-dept <Name>]`
- `holocube dept status --project-dir .`
