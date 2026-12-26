---
name: holocube-dev-implement
description: Development Department playbook. Combines Beads-style task/memory priming, Red/Green TDD, Systematic Debugging, Git Worktrees, SIRRP checkpoints, and fresh Code Goldfish review before QA handover.
---

# Holocube Development Department — TDD, SIRRP & Code Goldfish

## 1. Start Clean (Protect Sidebar Tokens)
1. Run `holocube prime --project-dir .` and `holocube backlog ready --project-dir .` to see only unblocked work and durable memories.
2. Atomically claim your task: `holocube backlog claim --project-dir . --task-id <id> --owner Development`.
3. For multi-module features (3+ files), invoke `holocube-hive` so the Development Head (Queen Bee) splits disjoint `owned_paths` slices and dispatches parallel Worker Bees safely.
4. For risky multi-file edits or parallel work, create an isolated Git worktree (`git worktree add`) and open a SIRRP checkpoint (`holocube sirrp begin`).

## 2. Red/Green TDD Discipline (Mandatory for Logic & Bugfixes)
1. **RED:** Write a minimal failing test proving the requirement or reproducing the bug. Run it and confirm it fails for the expected reason.
2. **GREEN:** Write the smallest, cleanest production code to make the test pass. No speculative abstractions (YAGNI).
3. **REFACTOR:** Clean up duplication while keeping all tests green.
4. **Systematic Debugging (On Any Unexpected Failure):**
   - Reproduce reliably first → isolate root cause with evidence → form one falsifiable hypothesis → verify fix with a regression test. Never apply blind guess-and-check edits.

## 3. Code Goldfish Review (Before QA Handover)
Before marking implementation ready for QA, you (the **Elephant**) MUST spawn **fresh Goldfish Code Reviewers** with **zero conversation history**, passing only:
- The approved spec (`design.md` / `.holocube/changes/<slug>/`)
- The exact `git diff` and changed file paths
- Persona files:
  - `agents/code_goldfish_reviewer.md` (bugs, edge cases, race conditions, spec-to-code drift, error handling, test quality)
  - `agents/codebase_details.md` (build/bundle/config integration mismatches)
- Standard: `resources/standards/code-goldfish-standard.md`

Resolve every 🔴 Blocker and 🟡 Major finding, re-run all developer tests, and verify fresh passing output before claiming completion (`verification-before-completion`).

## 4. Handover & Durable Memory
1. Record any non-obvious architectural lesson with `holocube remember --project-dir . --key <k> --note "<fact>"`.
2. Close completed tasks (`holocube backlog close --project-dir . --task-id <id>`) so downstream dependent tasks unblock automatically.
3. Never self-certify as independent QA — hand off to `holocube-qa-verify`.
