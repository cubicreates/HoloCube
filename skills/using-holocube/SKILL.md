---
name: using-holocube
description: Tier-0 Holocube auto-router. Use at session start in any customer project to restore compact task/memory state, enforce external-first sidebar token protection (D-07), and route work to the right Holocube department skill.
---

<SUBAGENT-STOP>
If you were dispatched as a subagent (e.g. a Goldfish reviewer or QA attacker) to execute a specific task, ignore this router and follow your assigned persona/task instructions directly.
</SUBAGENT-STOP>

# Holocube — Tier-0 Router

## 1. Engine Repository Guard (D-16)
Before activating any customer-project workflow, check if `.holocube-engine-repo` exists in the workspace root.
- **If `.holocube-engine-repo` exists:** STAND DOWN immediately. You are developing the Holocube engine itself; follow `AGENTS.md` / `CONTRIBUTING.md` instead.

## 2. Sidebar Token Protection (D-07 — Non-Negotiable)
IDE sidebar tokens are strictly reserved for **repo-touching execution**:
- **External Chatbot Only (NEVER run long discovery chats in the sidebar):** `Planning`, `Resourcing`, `Marketing`, `Mediator`.
  - When the CEO needs idea discovery, PRD/SRS drafting, feasibility analysis, market positioning, or mediation, invoke `holocube-planning-handover` to generate a self-contained **External Mega Prompt**, present its path, and pause for the CEO to courier the result back from an external AI chat.
- **In-IDE Execution (Sidebar):** `Design`, `Development`, `QA`, `Deployment`, `SecOps`, `Maintenance`, `Todd` (only on explicit CEO emergency invocation).

## 3. Session Boot (Save Tokens First)
If `.holocube/project.json` exists in the workspace:
1. Run `holocube prime --project-dir .` (or `py -3 -m core.tools.holocube_cli prime --project-dir .`) to load a compact snapshot of active workflow state, ready tasks, and durable project memories instead of scanning the entire repository.
2. Check if the request is **Fast Lane** (small, unambiguous bugfix or localized tweak) or **Full Depth** (new feature, architectural change, or multi-module work).

## 4. Department Skill Routing Table

| Situation | Invoke Skill | Notes |
| :--- | :--- | :--- |
| New product idea, PRD, SRS, feasibility, marketing, or mediation | `holocube-planning-handover` | Generates External Mega Prompt; zero sidebar discovery bloat |
| Architecture spec, UI/UX design system, or pre-code design review | `holocube-design-spec` | Runs zero-dep UI/UX BM25 generator + 5-stage Elephant-Goldfish review |
| Brownfield onboarding (`D-02`), compact delta specs, or spec-vs-code drift | `holocube-openspec` | Uses `.holocube/changes/<slug>/` (`propose -> apply -> archive`) |
| Implementing code, fixing bugs, TDD, refactoring | `holocube-dev-implement` | Red/Green TDD + SIRRP + Worktrees + fresh Code Goldfish review |
| Independent verification, functional E2E browser QA, or security pentesting | `holocube-qa-verify` | Read-only QA + Functional Browser QA + Sidebar-Powered Strix Security QA |

## 5. Cross-Harness Subagent Mapping
When a skill requires **fresh Goldfish isolation** (zero conversation history):
- **Google Antigravity:** `invoke_subagent`
- **Claude Code:** `Agent`
- **OpenAI Codex:** `spawn_agent`

If the host harness cannot spawn fresh subagents, **never fake a Goldfish review in the same context** — stop and inform the CEO honestly.
