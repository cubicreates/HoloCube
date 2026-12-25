# Getting Started with Holocube (`v1.0.25.12.26`)

This guide walks you through installing Holocube and running your first token-disciplined SDLC loop from idea to verified build.

---

## 1. Prerequisites
- **Python 3.11+** (primary runtime; zero external packages required)
- **Git 2.35+** (recommended for Multiverse version branching & backup bundles)
- **Optional:** Node.js 20.11+ LTS (Tier-0 safety fallback), OpenSSH `ssh-keygen` (Ed25519 CEO auth tokens), `agent-browser` (headless CLI E2E QA), `agent-reach` (read-only web research), Docker (optional pentest binary sandbox).

Check what is available on your machine (strictly read-only):
```powershell
py -3 -m core.tools.holocube_cli env --json
```

---

## 2. Install Holocube
Choose your AI coding harness (see [HARNESSES.md](HARNESSES.md) for full details):
- **Antigravity:** `agy plugin install https://github.com/cubicreates/HoloCube`
- **Claude Code:** `claude plugin marketplace add cubicreates/HoloCube` then `claude plugin install holocube@holocube-marketplace`
- **Standalone ZIP:**
  ```powershell
  py -3 -m core.tools.holocube_cli install --source-dir dist/holocube-1.0.25.12.26.zip
  py -3 -m core.tools.holocube_cli diag
  ```

---

## 3. Initialize a Customer Software Project
Inside your target software project repository:
```powershell
py -3 -m core.tools.holocube_cli project init --project-dir . --name "InvoiceFlow" --classification Medium
```
Holocube creates `.holocube/` locally for project state and registers an independent canonical Zone 3 Umbrella Ledger in `<HOLOCUBE_HOME>/projects/`.

---

## 4. Run the Hybrid SDLC Loop

### Step A — External Planning & Resourcing (0 IDE Sidebar Tokens)
1. Create a handover record and generate a persona-driven **External Mega Prompt**:
   ```powershell
   py -3 -m core.tools.holocube_cli handover mega-prompt --project-dir . --handover-id HO-PLAN-001
   ```
2. Copy the generated Markdown file (or click **Copy Mega Prompt** inside `holocube dashboard`) and paste it into ChatGPT, Claude web, or Gemini web.
3. Save the external chatbot's final reply (including its fenced `holocube-envelope` JSON block) and ingest it cleanly:
   ```powershell
   py -3 -m core.tools.holocube_cli handover parse-inbound --project-dir . --reply-file reply.md
   ```

### Step B — Design Department (Anti-Slop UI/UX + Elephant-Goldfish)
1. Generate an offline design system tailored to your product and framework:
   ```powershell
   py -3 -m core.tools.holocube_cli design system "B2B invoice SaaS dashboard" --stack nextjs
   ```
2. Draft your compact spec under `.holocube/changes/<slug>/` (`holocube-openspec`) and run the 5-stage **Elephant-Goldfish** fresh-subagent review (`holocube-design-spec`).

### Step C — Development Department (Prime, Backlog, TDD & Code Goldfish)
1. Boot each new sidebar session with `holocube prime --project-dir .` so the agent loads only active tasks and durable memories.
2. Track dependency-ordered work:
   ```powershell
   py -3 -m core.tools.holocube_cli backlog create --project-dir . --title "Build invoice API" --priority 0
   py -3 -m core.tools.holocube_cli backlog ready --project-dir .
   py -3 -m core.tools.holocube_cli backlog claim --project-dir . --task-id <ID> --owner Development
   ```
3. Implement under Red/Green TDD + SIRRP checkpoints, run **Code Goldfish** diff review (`agents/code_goldfish_reviewer.md`), record durable lessons with `holocube remember`, and close tasks.

### Step D — Independent QA & Sidebar-Powered Strix Security Testing
Invoke `holocube-qa-verify` to snapshot the workspace (`guard snapshot-tree`), run unit/E2E browser checks, fan out parallel Sidebar-Powered Strix attacker subagents against `localhost`, and filter every finding through `agents/qa_counterevidence_judge.md`.

### Step E — CEO Cockpit
Launch the loopback-only visual dashboard anytime:
```powershell
py -3 -m core.tools.holocube_cli dashboard serve --project-dir . --port 8765
```
