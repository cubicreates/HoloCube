# Start Here — The 5-Minute Guide to Holocube (`v1.3.27.12.26`)

> **You do NOT need to memorize terminal commands.** Talk to your AI in plain English — Holocube runs its Python CLI and 14 integrated capabilities behind the scenes.

---

## 1. Install in 30 Seconds

- **Google Antigravity (CLI):**
  ```powershell
  agy plugin install github:cubicreates/HoloCube
  agy plugin list
  ```
- **Claude Code:**
  ```text
  /plugin marketplace add cubicreates/HoloCube
  /plugin install holocube@holocube-marketplace
  ```
- **OpenAI Codex:** Sidebar **Plugins** → **Add Plugin** → `https://github.com/cubicreates/HoloCube`

*(Tip: If you have another workflow plugin like `superpowers` enabled, disable it so Holocube is your front-foot orchestrator.)*

---

## 2. The 6 Plain-English Sentences You Ever Need

| Department / Step | Copy-Paste This Into Your AI Chat |
| :--- | :--- |
| **1. Planning (Dreamer)** | `I have a project idea: [describe it]. Initialize Holocube and give me the Planning Mega Prompt.` |
| **2. Resourcing (Skeptic Bargainer)** | `Here is the Planning Handover from my browser chat. Save PRD.md and give me the Resourcing Mega Prompt.` |
| **3. Queen-Bee Design** | `Here is the negotiated SRS from Resourcing. Save it, run UI UX Pro Max + Stitch, and review with fresh Goldfish eyes.` |
| **4. Queen-Bee Coding** | `Dispatch Coding Worker Bees on the ready Beads tasks with TDD, then run a fresh Code Goldfish diff review.` |
| **5. Paranoid QA + Strix Security** | `Run zero-trust QA (check environment first, then functional E2E) and Strix security red-teaming on my local app.` |
| **6. 10-Min Emergency Override** | `Emergency override: skip all SDLC ceremony and build this quick prototype right now.` |

---

## 3. How the Dual-Window Flow Works
1. **Planning (Browser Chat 1 — 0 IDE Tokens):** Paste `.holocube/prompts/planning-mega-prompt.md` into ChatGPT, Gemini, Grok, or DeepSeek. Dream big, structure `FR-xx`/`NFR-xx`/MoSCoW, type `FINALIZE HANDOVER`, and paste the Markdown block back into your IDE.
2. **Resourcing (NEW Browser Chat 2 + `PRD.md`):** Open a fresh chat, attach `.holocube/docs/PRD.md`, paste `.holocube/prompts/resourcing-mega-prompt.md`, bargain Options A / B / C until locked, type `FINALIZE HANDOVER`, and paste back to save `FEASIBILITY.md` & `SRS.md`.
3. **IDE Sidebar Execution:** Design (UI UX Pro Max + Stitch + OpenSpec + Goldfish) → Coding (Ruflo/worktrees + Beads + bundled Context7 MCP + Graphify AST + Code Goldfish) → Paranoid QA (Gate 0 Env Triage + `/watch` + `agent-browser` + Strix) → Chill Deployment → Agile Maintenance looping v2 back to Planning.
