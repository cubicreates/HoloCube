---
name: holocube-openspec
description: Brownfield onboarding (D-02), lightweight delta specifications (.holocube/changes/<slug>/), and spec-vs-code drift detection. Keeps sidebar context compact and integrates directly with Elephant-Goldfish reviews.
---

# Holocube OpenSpec — Brownfield Onboarding & Compact Delta Specs

## 1. When to Use
- Onboarding an existing (brownfield) repository (`D-02`) before making risky changes.
- Scoping an iterative feature or refactor with minimal token overhead (`propose -> apply -> archive`).
- Auditing whether checked-in specifications have drifted from the live codebase (`drift-report`).

## 2. Brownfield Onboarding (`D-02` Non-Destructive Audit)
Before modifying an unfamiliar codebase:
1. Run a read-only reconnaissance pass (directory layout, entry points, build/test commands, external dependencies, auth/data boundaries).
2. Write a compact `.holocube/docs/PROJECT-CONTEXT.md` (max ~150 lines) and store durable architectural facts via `holocube remember`.
3. Run existing tests first to establish a verified baseline without altering source files.

## 3. Compact Change Bundle (`propose -> apply -> archive`)
For each feature or non-trivial change, create `.holocube/changes/<slug>/` containing only 4 focused files:
1. `proposal.md` — Why we are making this change, explicit non-goals, and affected boundaries.
2. `specs/delta.md` — Plain Markdown delta requirements using `## ADDED Requirements`, `## MODIFIED Requirements`, `## REMOVED Requirements`, each with concrete `WHEN / THEN` scenarios.
3. `design.md` — Technical approach, file touch list, and (if UI) the locked output from `holocube design system`.
4. `tasks.md` — Granular, verifiable checklist (mirrored in `holocube backlog create` for dependency tracking).

Once implemented and QA-verified, archive the folder to `.holocube/changes/archive/YYYY-MM-DD-<slug>/` and merge accepted deltas into `.holocube/specs/`.

## 4. Drift Report
To audit spec-vs-code alignment, compare `.holocube/specs/` against the current codebase and write `.holocube/docs/YYYY-MM-DD_DRIFT_REPORT.md` listing exact file:line divergences so the CEO decides whether to update the spec or fix the code.
