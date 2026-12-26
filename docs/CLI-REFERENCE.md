# Holocube CLI Reference (`v1.0.25.12.26`)

Invoke via `holocube <command>` (when wrappers are on `PATH`) or `py -3 -m core.tools.holocube_cli <command>` (`python3` on POSIX). Append `--json` for machine-readable output conforming to `core/schemas/cli-output.schema.json`.

---

## Environment, Lifecycle & Release
| Command | Purpose |
| :--- | :--- |
| `env` | Read-only probe of Python, Node, PowerShell, POSIX shell, Git, and optional plugins (`agent-reach`, `agent-browser`, `docker`, `uv`). |
| `install --source-dir <dir\|zip>` | Staged SHA-256 verified install into `<HOLOCUBE_HOME>/core/engine/`. |
| `update --source-dir <dir\|zip>` | Atomic update with customization quarantine and automatic rollback on failure. |
| `repair --source-dir <dir\|zip>` | Quarantine corrupted managed files and restore verified core integrity without touching user data. |
| `uninstall [--purge-all]` | Removes `core/engine/` while preserving `company/`, `projects/`, and `backups/` (purge requires explicit CEO auth). |
| `diag` | Strictly read-only SHA-256 health audit across all 4 zones. |
| `release build --output-dir <dir>` | Build deterministic reproducible ZIP, `release-manifest.json`, and `SHA256SUMS.txt` with secret/path leak scanning. |
| `release verify --archive <zip>` | Verify archive SHA-256, Zip Slip/symlink safety, manifest hashes, and leak cleanliness. |

---

## Daily Coding, Design & CEO Cockpit (`M11–M12`)
| Command | Purpose |
| :--- | :--- |
| `prime --project-dir .` | Compact session-boot briefing (project identity, active workflows, OpenSpec changes, ready/claimed tasks, durable memories). |
| `design stacks` | List all 23 supported UI framework stacks. |
| `design system "<query>" [--stack <name>]` | Offline zero-dep BM25 anti-slop UI/UX design system generator. |
| `backlog create \| dep \| ready \| claim \| close \| list \| compact` | Dependency-aware task DAG with collision-free hash IDs, cycle detection, atomic claiming, and closed-task compaction. |
| `remember --key <slug> --note "<fact>"` | Store a durable project technical insight injected into future `prime` sessions. |
| `recall [--key <slug>]` | Recall one or all durable project memories. |
| `dashboard export --output <file.html>` | Export an offline, XSS-safe single-file HTML CEO & QA cockpit. |
| `dashboard serve [--port 8765]` | Serve the live CEO & QA cockpit strictly on loopback (`127.0.0.1`). |
| `hive route \| plan \| assign \| complete-slice \| status` | Queen-Bee hierarchical swarm coordinator with disjoint `owned_paths` locking and 3-tier execution routing (`M13`). |
| `distill --project-dir .` | 4-step memory distillation (`RETRIEVE -> JUDGE -> DISTILL -> CONSOLIDATE`) and closed-task compaction (`M13`). |

---

## External Handovers, Workflows & Departments (`M3–M9`)
| Command | Purpose |
| :--- | :--- |
| `project init \| status \| version-create` | Initialize project `.holocube/` + Zone 3 Umbrella Ledger and manage major versions. |
| `handover create \| validate \| accept \| acknowledge \| revise \| status` | Strict 2-stage validated departmental handover records with revision history. |
| `handover mega-prompt --handover-id <id>` | Generate External Chatbot Mega Prompt with department rubric and return-envelope template. |
| `handover parse-inbound --reply-file <md>` | Extract and strictly validate fenced `holocube_envelope_v1` JSON from a pasted external chatbot reply. |
| `workflow create \| route \| submit-handover \| qa-result \| ceo-decision \| overview \| pause \| resume \| recover \| cancel` | 12-state SDLC orchestration engine across all 11 departments. |
| `dept list \| inspect \| activate \| submit-output \| status` | Inspect and operate all 11 canonical departments under 15-point contracts. |
| `deploy env-register \| readiness \| execute \| handover-maintenance` | Environment separation, secret-ref validation, and CEO-authorized production releases. |
| `maint status \| open \| log \| handover-planning \| close` | Dormant-by-default post-release Maintenance logbook. |
| `secops create \| transition \| status` | 10-state defensive SecOps incident lifecycle & 5-member committee governance. |

---

## Safety, Recovery, Ledger & Backups (`M1–M4`)
| Command | Purpose |
| :--- | :--- |
| `guard check \| set-mode \| approve \| snapshot-tree \| verify-tree-unchanged \| exec-checked \| status` | Policy-level authority gates and read-only QA tree integrity verification. |
| `sirrp begin \| step \| monitor \| safe-stop \| resume \| abort \| end \| reconcile \| status` | Crash-safe transactional operation journals. |
| `recover inspect \| rollback \| forward \| restore` | Honest exact/compensated/forward workspace recovery. |
| `ledger append \| verify \| sync \| rebuild-views \| lock-inspect \| recover-tail \| import-snapshot` | Hash-chained Zone 3 Umbrella Project Ledger operations. |
| `backup create \| verify \| list \| anchor \| test-restore \| restore \| prune` | 5-layer secret-sanitized Zone 4 backups with Level 3 restore testing. |
| `version-branch`, `specialist`, `task`, `skill` | Multiverse branching, specialist divisions, and reusable skill registry. |
