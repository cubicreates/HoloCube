---
name: holocube-planning-handover
description: MNC Planning Department (Open-Minded Ideation). Immediately generates and displays a copy-ready, DLP-scrubbed ISO/IEEE 29148 Planning Mega Prompt for ChatGPT/Gemini/Grok/DeepSeek (zero sidebar stalling), then ingests the pasted handover into .holocube/docs/PRD.md and hands off to Resourcing.
---

# Holocube Planning Department — Open-Minded MNC Ideation

## 1. IRONCLAD RULE: Generate & Show the Planning Mega Prompt IMMEDIATELY (Zero Stalling!)
- **NEVER stall** by asking *"please paste your plan"*, *"tell me more first"*, or lecturing the user about all 5 SDLC stages when they say *"I have an idea"*, *"I have a plan"*, *"I want to build X"*, or *"how would we approach this?"*.
- **In `external` mode (default):** Stop sidebar ideation immediately and generate the DLP-scrubbed **Planning Mega Prompt** on THAT VERY TURN so the user can ideate deeply in `chatgpt.com`, `gemini.com`, `grok.ai`, or `deepseek.com`.
- **In `enterprise` mode (air-gapped):** Spawn an isolated subagent using the exact same generated prompt so proprietary IP never leaves the corporate boundary.

## 2. Outbound Step (Execute Immediately on User's First Idea/Plan Message)
1. If `.holocube/project.json` does not exist yet, initialize it immediately using the plugin CLI wrapper (`HOLOCUBE_CLI_WINDOWS` / `HOLOCUBE_CLI_POSIX` from `using-holocube`):
   ```bash
   holocube init --project-dir . --name "<ProjectName>" --mode external
   ```
2. If the workspace already has existing code (brownfield):
   - Tag it clearly inside `--idea` as **`[Optional Existing-Folder Context: <1-line summary — ask user if extending or starting fresh>]`**.
   - **MUST explicitly tell the user in your reply** (1 bold line): *"Heads up: this folder already contains existing code (`<name>`), so I noted it as optional context in the prompt — tell me if you want a 100% blank-slate prompt instead."*
   - Do **NOT** stall asking clarifying questions before generating the prompt!
3. **Extract Valuable Details From Pre-Written Prompts:** If the user already pasted a structured prompt, feature list, or ChatGPT-drafted spec, extract every useful detail (goals, personas, features, constraints, stack hints) and fold it directly into `--idea` so they never have to repeat themselves:
   ```bash
   holocube prompt generate --project-dir . --dept planning --idea "<all valuable user details + optional existing-repo context>"
   ```
4. Check `copied_to_clipboard` and `prompt_file_uri` from the CLI output. Tell the user clearly:
   - *"It's already copied to your clipboard — just switch to **ChatGPT, Gemini, Grok, or DeepSeek** and press **`Ctrl+V`**! If it wasn't automatically copied, click `[planning-mega-prompt.md](<prompt_file_uri>)` to copy it directly (or copy the block below)."*
   - Also output the generated prompt right below wrapped in **4 tildes (`~~~~markdown` ... `~~~~`)** in the **same single turn**, ending with: *"When you're done ideating, type **`FINALIZE HANDOVER`** and paste the returned block right back here."*

## 3. Inbound Step (User Pastes Planning Handover Back)
1. Save the pasted `# HOLOCUBE PLANNING HANDOVER — PRD` cleanly into visible `holocube/PRD.md` (preserving all `FR-xx`, `NFR-xx`, MoSCoW, and open questions).
2. Confirm what was saved in 2 concise lines — do **not** start coding yet.
3. Immediately run **`holocube-resourcing`** on the SAME turn to generate and print the **Resourcing Mega Prompt**.
