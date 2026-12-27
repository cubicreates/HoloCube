---
name: holocube-dev-implement
description: MNC Coding Department (Queen Bee + Ruflo / Subagents + Beads + TDD + Google Elephant-Goldfish Code Review). Executes approved design tasks with disjoint file ownership, strict TDD, and fresh-context Code Goldfish diff review before QA.
---

# Holocube Coding Department — Queen Bee, Ruflo, Beads, TDD & Code Goldfish

## 1. Boot Clean (Single Source of Truth)
1. Run `holocube prime --project-dir .` and `holocube backlog ready --project-dir .` (via the plugin CLI wrapper from `using-holocube`) to see only unblocked tasks and durable memories.
2. Check available execution engine via `holocube doctor --project-dir .`.

## 2. Queen-Bee + Worker-Bee Execution (Ruflo Primary / Native Fallback)
You are the **Coding Head (Queen Bee)**. Never let multiple workers edit the same file simultaneously:
- **Fast Lane (1–2 files):** Claim the task (`holocube backlog claim --project-dir . --task-id <id> --owner dev-lead`) and implement directly under TDD.
- **Swarm / Multi-Module (3+ files):**
  - If `graphify-out/graph.json` exists, use `holocube-graph` (`callers` / `importers`) to verify **blast radius** and split work into **strictly disjoint file-ownership slices** mapped to Beads task IDs.
  - **Primary:** Dispatch Worker Bees through **Ruflo** (`ruflo` / `npx ruflo`) when installed and enabled.
  - **Seamless Fallback:** Dispatch parallel fresh subagents (`invoke_subagent` / `Agent` / `spawn_agent`) in isolated **Git worktrees** (`git worktree add`).
  - Each Worker Bee receives ONLY: its task spec, relevant `design.md` section, and its strict owned file paths.

## 3. Mandatory Engineering Discipline (Live Docs + Superpowers TDD + Debugging)
0. **Verify Live APIs First (`holocube-docs`):** Before writing code against fast-moving external frameworks/SDKs, fetch exact version-matched docs via bundled **Context7 MCP** (`resolve-library-id` → `query-docs`) instead of guessing from stale training data.
1. **Red / Green / Refactor:** Write a failing test proving the requirement/bug → write minimal clean production code to pass → refactor while green.
2. **Systematic Debugging:** On any failure, reproduce first → isolate root cause with evidence → test one falsifiable hypothesis → add a regression test. Never guess-and-patch blindly.
3. **Real Proof Only:** Run the actual build & test commands and observe exit code `0`. Never claim "tests pass" without fresh execution output.

## 4. Mandatory Pre-QA Gate: Google Elephant-Goldfish Code Review
Before handing off to QA, you (the **Elephant**) MUST spawn **fresh Goldfish Code Reviewers** with **zero conversation history**, passing ONLY:
- The approved spec (`.holocube/changes/<slug>/design.md` and `.holocube/docs/SRS.md`)
- The exact `git diff` and changed file paths (plus Graphify caller/blast-radius output if `graphify-out/graph.json` exists)
- Personas: `agents/code_goldfish_reviewer.md` + `agents/codebase_details.md` + `resources/standards/code-goldfish-standard.md`

Fix every 🔴 Blocker and 🟡 Major finding, re-run all developer tests, record any non-obvious architectural lesson with `holocube remember`, close completed Beads tasks (`holocube backlog close`), and hand off to **`holocube-qa-verify`**. Never self-certify as QA.
