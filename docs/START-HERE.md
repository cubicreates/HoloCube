# Start Here — The 5-Minute Zero-Tech Guide to Holocube

> **Rule #1:** You do **NOT** need to know Git, terminal commands, or software engineering jargon.
> You only talk to your AI in **plain English** — Holocube runs automatically behind the scenes.

![How Holocube Works](assets/how-holocube-works.svg)

---

## 1. Pick the App You Are Using (Zero Terminal Required)

### Using Google Antigravity 2.0 (Desktop App or IDE)
1. Click **Plugins** in the sidebar (or type `/plugin` in chat) and add `https://github.com/cubicreates/HoloCube`.
2. Open any empty folder (for a new idea) or your existing project folder.
3. Click the starter button: **`"I'm new to Holocube — walk me through my first project step by step"`**.
4. Whenever Antigravity asks permission to run a command or create a file, just click **Approve**.

### Using an IDE Sidebar (VS Code / Cursor / Antigravity IDE)
1. Open your project folder in your IDE and open the **AI Chat Sidebar**.
2. Install Holocube from the Plugins panel (or unzip the GitHub download and point the plugin loader at it).
3. Type plain English into the chat sidebar — **never touch the bottom terminal panel**.

### Using Claude Code or OpenAI Codex App
- **Claude Code:** Type `/plugin marketplace add cubicreates/HoloCube` then `/plugin install holocube@holocube-marketplace` right inside chat, then start a new chat.
- **Codex App:** Click **Plugins** in the sidebar → add `https://github.com/cubicreates/HoloCube` → open a new chat and type `"I'm new to Holocube — guide me!"`.

---

## 2. The ONLY 5 Sentences You Ever Need to Copy-Paste

You never need to memorize commands. Just copy-paste whichever sentence matches what you want to do right now:

| When You Want To... | Copy-Paste This Exact Sentence Into Your AI Chat |
| :--- | :--- |
| **1. Start a new idea** | `Set up Holocube in this folder and give me a Planning Mega Prompt for my idea: [describe your idea in 2 sentences].` |
| **2. Bring your plan back from ChatGPT / Claude** | `Here is the plan from my external chat. Import it, generate a custom anti-slop UI design system, and review the design with fresh Goldfish eyes.` |
| **3. Build it like a senior engineer** | `Start building the next ready task using TDD, then review your own code with a fresh Code Goldfish.` |
| **4. Try to break & hack it before launch** | `Run independent QA and Sidebar-Powered Strix security testing on my local app.` |
| **5. See everything visually** | `Open my Holocube CEO Dashboard.` |

---

## 3. Watch a Real 5-Minute Example ("Building an Invoice Tracker")

1. **You (in Antigravity / IDE Sidebar):**
   > *"Set up Holocube in this folder and give me a Planning Mega Prompt for my idea: a simple invoice tracker for freelance designers."*
   - **What happens:** Holocube initializes your project and creates a ready-to-copy Mega Prompt file (taking almost zero coding tokens).
2. **You (in free ChatGPT / Claude / Gemini web):**
   - Paste the Mega Prompt. Chat back and forth until your plan feels sharp. At the end, the chatbot gives you a clean summary with a fenced `holocube-envelope` block.
3. **You (back in Antigravity / IDE Sidebar):**
   > *"Here is the plan from ChatGPT. Import it, generate an anti-slop UI design system for Next.js, and review the design with fresh Goldfish eyes."*
   - **What happens:** Holocube locks a clean color palette, font pairing, and layout (no generic purple AI slop!) and spawns **fresh reviewers with zero chat bias** to catch design flaws before a single line of code is written.
4. **You (in Antigravity / IDE Sidebar):**
   > *"Start building the next ready task using TDD, then review your own code with a fresh Code Goldfish."*
   - **What happens:** Your AI writes tests first, builds clean code, and spawns a fresh Code Goldfish reviewer to hunt for bugs.
5. **You (before showing anyone):**
   > *"Run independent QA and Sidebar-Powered Strix security testing on my local app."*
   - **What happens:** Your AI tests the live app in a browser AND tries to hack it (IDOR, auth bypass, XSS, injection) — fixing real vulnerabilities before launch.

---

## 4. Panic Button Table (If Anything Feels Stuck)

| Problem | Just Say This in Plain English |
| :--- | :--- |
| "The AI forgot what we were working on!" | `Run holocube prime so you remember our project and next ready task.` |
| "The UI looks like boring generic AI slop." | `Generate a Holocube UI design system before editing the frontend.` |
| "The AI broke code that used to work!" | `Inspect Holocube recovery and roll back to our last clean checkpoint.` |
| "I'm lost — what should I do next?" | `I'm new to Holocube — check my project and tell me the single next step.` |
| "I want a visual overview instead of chat." | `Open my Holocube CEO Dashboard.` |
