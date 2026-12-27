---
name: holocube-design-spec
description: MNC Design Department (Queen Bee + Worker Bees). Orchestrates UI UX Pro Max BM25 tokens, Google Stitch MCP (or stitch.com fallback), OpenSpec architecture design, and fresh Elephant-Goldfish adversarial review before Coding.
---

# Holocube Design Department — Queen Bee, UI UX Pro Max, Stitch & Goldfish

## 1. Design-Only Boundary
Do **NOT** edit production application source code (`src/`) during Design. All outputs go to `.holocube/changes/<slug>/` (OpenSpec) or `.holocube/specs/`.

## 2. Queen-Bee + Worker-Bee Orchestration
You act as the **Design Head (Queen Bee)** reading `.holocube/docs/PRD.md` and `.holocube/docs/SRS.md`. For `Medium`/`Mega` projects, dispatch parallel **Design Worker Bees** (via **Ruflo** if available, or native subagents `invoke_subagent` / `Agent` / `spawn_agent`) with disjoint output files:

### Worker Bee 1 — UI/UX System & Visual Screens (UI UX Pro Max + Stitch)
1. **Generate Anti-Slop Design Tokens (Zero-Dep BM25, via plugin CLI wrapper):**
   ```bash
   holocube design system "<product domain & aesthetic>" --stack <nextjs|react|shadcn|flutter|swiftui|vue|svelte|html-tailwind>
   ```
2. **Generate Real Visual Screens via Stitch:**
   - **Primary (If `StitchMCP` is connected):** Use `StitchMCP` tools (`create_project`, `create_design_system`, `generate_screen_from_text`, `generate_variants`) fed directly by the BM25 tokens and `SRS.md` journeys. Let the user inspect and iterate on the UI/UX visually.
   - **Fallback (No Stitch MCP):** Generate the DLP-scrubbed `stitch.com` prompt:
     ```bash
     holocube prompt generate --project-dir . --dept stitch --idea "<BM25 tokens + core screens>"
     ```
     Give the user `.holocube/prompts/stitch-mega-prompt.md` to run on `stitch.com` and bring back the approved layout/screens.

### Worker Bee 2 — System Architecture & OpenSpec Delta Bundle
If working in an existing repo and `graphify-out/GRAPH_REPORT.md` exists (or `graphify` is available), inspect module communities and God Nodes via `holocube-graph` first so your architecture respects real boundaries. Write a compact **OpenSpec** bundle under `.holocube/changes/<slug>/`:
- `proposal.md` (why + scope linked to `SRS.md`)
- `specs/` (`ADDED / MODIFIED / REMOVED` requirements with `WHEN / THEN`)
- `design.md` (locked architecture, API/DB contracts, UI tokens + Stitch screen references)
- `tasks.md` (clean atomic work breakdown ready to seed into the Beads backlog)

### Worker Bee 3 — Fresh Elephant-Goldfish Adversarial Review
Spawn **fresh Goldfish subagents** (zero conversation history) passing ONLY the spec files + persona files:
- **`Mini` projects (1 consolidated pass):** `agents/comprehension.md` + `agents/implementation_readiness.md`
- **`Medium` / `Mega` projects (3 high-signal passes):**
  1. `agents/comprehension.md` (reads spec alone to expose unstated assumptions)
  2. `agents/design_critic.md` + `agents/structural.md` + `resources/standards/design-review-standard.md`
  3. `agents/implementation_readiness.md` + `agents/codebase_details.md` + `resources/standards/implementation-readiness-standard.md`

- Every 🔴 Blocker and 🟡 Major MUST have a checkable citation (`file` + heading/line). Zero flattery.
- Resolve all Blockers/Majors, get user approval on the visual UI & design, then seed tasks into `holocube backlog create` and hand off to **`holocube-dev-implement`**.
