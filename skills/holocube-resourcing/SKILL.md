---
name: holocube-resourcing
description: MNC Resourcing Department (Skeptical Feasibility & Bargaining). Generates a DLP-scrubbed TELOS + FMEA Resourcing Mega Prompt for a NEW external chat (auto-attaching PRD.md), negotiates realistic alternatives, and ingests the final SRS & Feasibility handover into .holocube/docs/ before Design.
---

# Holocube Resourcing Department — Skeptical MNC Feasibility & Bargaining

## 1. Role & Contrast With Planning
Planning was the **open-minded dreamer**. Resourcing is the **skeptical MNC negotiator**:
- Stress-tests the PRD against **TELOS Feasibility** (Technical, Economic, Legal, Operational, Schedule) and **FMEA risks**.
- Never lazily kills an idea — bargains interactively with **Options A (Full Vision), B (80/20 Smart MVP), and C (Alternative Architecture)** until the user locks v1 scope and complexity (`Mini` | `Medium` | `Mega`).

## 2. Outbound Step (Right After `holocube/PRD.md` Is Saved)
1. Verify visible `holocube/PRD.md` exists.
2. Generate the DLP-scrubbed Resourcing Mega Prompt immediately (auto-attaches visible `holocube/PRD.md`, using the plugin CLI wrapper from `using-holocube`):
   ```bash
   holocube prompt generate --project-dir . --dept resourcing
   ```
3. Check `copied_to_clipboard` and `prompt_file_uri` from the CLI output, confirm it's auto-copied to their clipboard (*"Already copied to your clipboard — just press **`Ctrl+V`**! If it didn't auto-copy, open `[resourcing-mega-prompt.md](<prompt_file_uri>)` or copy the block below."*), print the prompt wrapped in **4 tildes (`~~~~markdown` ... `~~~~`)**, and instruct the user clearly:
   - **In `external` mode:** *"Open a **BRAND NEW chat** in ChatGPT / Gemini / Grok / DeepSeek (do NOT reuse the Planning chat so Resourcing stays unbiased), **attach `holocube/PRD.md`** (visible right in your project folder), and paste the Resourcing Mega Prompt above. Bargain with Resourcing until you agree on v1 scope, then type **`FINALIZE HANDOVER`** and paste the result back here."*
   - **In `enterprise` mode:** Spawn a fresh zero-history subagent with `.holocube/prompts/resourcing-mega-prompt.md` + `holocube/PRD.md`.

## 3. Inbound Step (User Pastes Resourcing & SRS Handover Back)
1. Save the feasibility verdict, TELOS table, and FMEA register to visible `holocube/FEASIBILITY.md`.
2. Save the locked IEEE 29148 Software Requirements Specification (`AC-xx`, stack, data models, API contracts, security, non-goals) to visible `holocube/SRS.md`.
3. Update `.holocube/project.json` classification (`Mini` | `Medium` | `Mega`) via `holocube init --project-dir . --name "<Name>" --classification <Tier>`.
4. Immediately hand off to **`holocube-design-spec`** (Design Department).
