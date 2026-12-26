---
name: holocube-hive
description: Queen-Bee Hierarchical Swarm & 3-Tier Execution Router. Use when a Design, Development, QA, or SecOps task spans multiple independent modules or files so the Department Head (Queen Bee) splits disjoint file-ownership slices and dispatches parallel fresh Worker Bees without drift or merge collisions.
---

# Holocube Queen-Bee Hive Execution Protocol

## 1. Fast Lane vs. Hive Mode (Protect Sidebar Tokens)
Before spawning parallel subagents, run the deterministic 3-tier router:
```bash
py -3 -m core.tools.holocube_cli hive route --task "<task description>" --files <count>
```
- **Fast Lane (1–2 files / simple fix):** Execute directly without spawning a swarm.
- **Hive Mode (3+ files / multi-module feature / parallel QA):** The active **Department Head** acts as **Queen Bee** and never mixes worker code into one polluted context.

## 2. 3-Tier Execution Routing
- **`tier1_deterministic`:** Run Holocube's Python CLI directly (0 frontier tokens — schema checks, `design system`, `prime`, `backlog ready`, `diag`).
- **`tier2_fast_scout`:** Delegate read-only codebase recon, comprehension checks, or scoped edits to fast lightweight subagents.
- **`tier3_frontier`:** Reserve frontier models for architecture critique, complex multi-file coding, and Sidebar-Powered Strix security exploitation.

## 3. Anti-Drift Hierarchical Protocol (Queen -> Workers -> Queen)
1. **Plan Disjoint Slices (Strict File Ownership):**
   Create a Hive plan via `holocube hive plan --project-dir . --dept Development --goal "<goal>" --slices-json <file.json>`. Holocube **blocks overlapping `owned_paths` fail-closed** (`HIVE_PATH_OWNERSHIP_COLLISION`).
2. **Spawn Parallel Worker Bees:**
   Assign each slice via `holocube hive assign` and launch fresh subagents (`invoke_subagent` in Antigravity, `Agent` in Claude Code, `spawn_agent` in Codex). Pass each worker ONLY:
   - Its slice spec and strict `owned_paths` boundary
   - The rule: **NEVER modify any file outside `owned_paths`**
3. **Verify Boundary & Integrate:**
   When each worker returns, record `holocube hive complete-slice --changed-file ...` (blocks boundary escapes fail-closed with `HIVE_OWNERSHIP_BOUNDARY_VIOLATION`).
4. **Post-Hive Code Goldfish & Memory Distillation:**
   Once all slices are `COMPLETED` (`READY_FOR_INTEGRATION`), run full project tests, spawn fresh **Code Goldfish** reviewers (`agents/code_goldfish_reviewer.md`), and run `holocube distill --project-dir .` (`RETRIEVE -> JUDGE -> DISTILL -> CONSOLIDATE`).
