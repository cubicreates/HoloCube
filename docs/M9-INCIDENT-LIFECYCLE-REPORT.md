# Holocube — M9 Incident Lifecycle Report

**Milestone:** M9 — Deployment, Maintenance & SecOps Operational Completion  
**Engine Version:** `0.9.0-m9`  
**Schema Reference:** `core/schemas/secops-incident.schema.json`

---

## 1. Strict 10-State Defensive Lifecycle

Every SecOps incident follows a strict, non-skippable state machine:

```
1. DETECTED
   └─> 2. TRIAGED
          └─> 3. INVESTIGATING
                 └─> 4. CONTAINMENT_REQUIRED  [DEFCON1 eligible]
                        └─> 5. CONTAINED       [Todd requires --ceo-invoked-todd]
                               └─> 6. RECOVERY_REQUIRED
                                      └─> 7. RECOVERED   [Requires --remediated-by Development]
                                             └─> 8. VERIFICATION_REQUIRED
                                                    └─> 9. VERIFIED  [Requires --verified-by-qa AND --verified-by-secops]
                                                           └─> 10. CLOSED  [DEFCON3 permanent closure; Maintenance stays DORMANT]
```

Any attempt to skip states (e.g., `DETECTED -> CLOSED` or `CONTAINED -> VERIFIED`) is rejected with exit code `20` (validation/transition error).

---

## 2. DEFCON Progression & Authority Gates

| Stage | DEFCON Level | Required Authority / Proof | Rejection Code on Violation |
|---|---|---|---|
| `DETECTED` → `INVESTIGATING` | Elevated / Assessment | Valid 5-member committee (`CEO`, `SecOps-Head`, `Development-Head`, `QA-Head`, `Todd`) and honest monitoring classification. | `40` (policy/schema violation) |
| `CONTAINMENT_REQUIRED` → `CONTAINED` | **DEFCON1** (Containment) | If Todd is invoked, `--ceo-invoked-todd` is mandatory. | `30` (authority gate violation) |
| `RECOVERY_REQUIRED` → `RECOVERED` | Transitioning | `--remediated-by Development` is mandatory. SecOps cannot self-remediate application code. | `30` (authority gate violation) |
| `VERIFICATION_REQUIRED` → `VERIFIED` | Pre-Closure | Both `--verified-by-qa` and `--verified-by-secops` are mandatory. No self-certification. | `30` (authority gate violation) |
| `VERIFIED` → `CLOSED` | **DEFCON3** (Permanent Verified Remediation) | Requires prior `VERIFIED` state; logs `SECOPS_INCIDENT_CLOSED`; Maintenance remains `DORMANT`. | `20` (state order violation) |

---

## 3. Audit Trail & Immutability

Every incident creation and state transition:
1. Persists the full incident record and transition history in `.holocube/secops/incidents/<incident_id>.json`.
2. Appends a hash-chained event (`SECOPS_INCIDENT_CREATED`, `SECOPS_INCIDENT_TRANSITIONED`, or `SECOPS_INCIDENT_CLOSED`) to the Zone 3 Umbrella Ledger.
3. Never wakes Maintenance automatically; if post-incident maintenance tracking is later desired, the CEO must explicitly reopen Maintenance and link the `secops_incident_id`.
