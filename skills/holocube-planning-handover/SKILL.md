---
name: holocube-planning-handover
description: MNC Planning Department (Open-Minded Ideation). Protects IDE tokens by generating a DLP-scrubbed ISO/IEEE 29148 Planning Mega Prompt for ChatGPT/Gemini/Grok/DeepSeek (or isolated local subagent in enterprise mode), then ingesting the pasted handover into .holocube/docs/PRD.md and handing off to Resourcing.
---

# Holocube Planning Department — Open-Minded MNC Ideation

## 1. Core Rule: Don't Burn IDE Tokens on Brainstorming
- **In `external` mode (default):** Stop right there — do **NOT** run a 20-turn brainstorming chat inside the IDE sidebar. Generate the DLP-scrubbed **Planning Mega Prompt** and let the user ideate deeply in `chatgpt.com`, `gemini.com`, `grok.ai`, or `deepseek.com`.
- **In `enterprise` mode (air-gapped):** Spawn an isolated subagent using the exact same generated prompt so proprietary IP never leaves the corporate boundary.

## 2. Outbound Step (User Shares an Idea)
1. Ensure the workspace is initialized (`holocube init --project-dir . --name "<Name>" --mode external|enterprise`).
2. If the user shared competitor links or demo videos and `agent-reach` / `holocube-watch` is available, gather verified context first (never invent unvisited content).
3. Generate the DLP-scrubbed Mega Prompt (using the plugin CLI wrapper from `using-holocube`):
   ```bash
   holocube prompt generate --project-dir . --dept planning --idea "<user's idea>"
   ```
4. Check `dlp_redactions_applied` in the output (warn the user if any secret was caught and scrubbed).
5. Give the user the clickable path to `.holocube/prompts/planning-mega-prompt.md` and tell them:
   - *"Open a fresh chat in ChatGPT / Gemini / Grok / DeepSeek, paste this Mega Prompt, and ideate freely (Planning is open-minded and will help you structure your full vision). When you're happy, type `FINALIZE HANDOVER` and paste the final block back here."*

## 3. Inbound Step (User Pastes Planning Handover Back)
1. Save the pasted `# HOLOCUBE PLANNING HANDOVER — PRD` cleanly into `.holocube/docs/PRD.md` (preserving all `FR-xx`, `NFR-xx`, MoSCoW, and open questions).
2. Confirm what was saved in 2 concise lines — do **not** start coding yet.
3. Immediately transition to **`holocube-resourcing`** so the skeptical Resourcing Department can audit feasibility and bargain on v1 scope.
