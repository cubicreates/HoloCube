---
name: holocube-design-spec
description: Design Department playbook. Generates anti-slop UI/UX design systems via Holocube's zero-dep BM25 engine and runs the 5-stage Elephant-Goldfish fresh-subagent adversarial review before any code is written.
---

# Holocube Design Department — Anti-Slop UI/UX & Elephant-Goldfish Review

## 1. Scope & Constraints
- **Design-Only Boundary:** Do NOT modify production application source files during design drafting or review. Write specs under `.holocube/specs/` or `.holocube/changes/<slug>/design.md`, and review reports under `.holocube/specs/reviews/`.
- **Anti-Sycophancy Standard:** Never agree by default, never flatter (`"brilliant"`, `"great"`, `"perfect"`, `"spot-on"`), never apologize. Lead with gaps, contradictions, and risks. Every Blocker and Major finding MUST carry a checkable citation (`file path` + section heading or quote).
- **Artifact-First Delivery:** Write all specs and review reports to files and share clickable links — never dump giant reports into chat.

## 2. Step A — Anti-Slop UI/UX Design System (For Any UI/Frontend Feature)
Before drafting UI architecture or writing frontend code, run Holocube's offline zero-dependency BM25 design system generator:
```bash
py -3 -m core.tools.holocube_cli design system "<product domain and style keywords>" --stack <nextjs|react|shadcn|html-tailwind|flutter|swiftui|vue|svelte>
```
Lock the generated palette, typography pairing, layout pattern, anti-patterns to avoid, and pre-delivery accessibility checklist into your `design.md` before Development starts.

## 3. Step B — 5-Stage Elephant-Goldfish Adversarial Review
You (the **Elephant**) hold the conversation history. Before approving any non-trivial spec for Development, spawn **fresh Goldfish subagents** with **zero conversation history** passing only:
- Target spec path + referenced codebase files (`GoldfishContext`)
- Absolute path to the reviewer persona under `agents/`
- Absolute path to the rubric under `resources/standards/`

| Stage | Fresh Goldfish Subagent(s) | Persona & Rubric | Output File |
| :--- | :--- | :--- | :--- |
| **1. Initial Zoom Out** | `zoom-out` + `inventive-catalyst` (parallel) | `agents/zoom_out.md`, `agents/inventive_catalyst.md` + `resources/standards/design-review-standard.md` | `zoom_out_report.md` |
| **2. Comprehension Test** | `comprehension` (NO extra context!) | `agents/comprehension.md` (reads spec alone; paraphrases verbatim to expose unstated assumptions) | `comprehension_report.md` |
| **3. Critic Review** | `design-critic` + `structural` (parallel) | `agents/design_critic.md`, `agents/structural.md` + `resources/standards/design-review-standard.md` | `critic_report.md` |
| **4. Intermediate Zoom Out** | `zoom-out` (audits fixes from Stages 2–3) | `agents/zoom_out.md` | `intermediate_zoom_out_report.md` |
| **5. Implementation Readiness** | `implementation-readiness` + `codebase-details` | `agents/implementation_readiness.md`, `agents/codebase_details.md` + `resources/standards/implementation-readiness-standard.md` | `implementation_readiness_report.md` |

- **Fast Lane (`Mini` projects):** Run Stages 2 + 5 (`comprehension` + `implementation-readiness`) in one consolidated pass.
- **Full Depth (`Medium` / `Mega`):** Run all 5 stages, consolidating findings into `consolidated_review_report.md` with 🔴 Blocker / 🟡 Major / 🟢 Nit counts and citations.
- **Hard Guardrail:** If the harness cannot spawn fresh subagents, STOP and tell the CEO — never pretend an in-context self-review is a Goldfish review.

## 4. Escalation
- Non-material technical tweaks: record in `SRS-AMENDMENTS.md` with CEO approval (`D-01`).
- Material scope, cost, or security contradiction: STOP editing and route back to external Planning/Resourcing or Mediator.
