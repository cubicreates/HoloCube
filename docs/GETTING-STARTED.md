# Getting Started With Holocube (`v1.3.27.12.26`)

## 1. Install the Plugin
- **Antigravity:** `agy plugin install github:cubicreates/HoloCube`
- **Claude Code:** `/plugin marketplace add cubicreates/HoloCube` → `/plugin install holocube@holocube-marketplace`
- **OpenAI Codex:** Plugins → Add Plugin → `https://github.com/cubicreates/HoloCube`

## 2. Open a Customer Project & Verify Capabilities
Open any project folder **outside** the Holocube source repository (because `.holocube-engine-repo` stands Holocube down inside its own source repo) and run:

```powershell
holocube init --project-dir . --name "MyApp" --mode external
holocube doctor --project-dir .
```

- Use `--mode external` (default) for $0 IDE-token Planning & Resourcing via ChatGPT/Gemini/Grok/DeepSeek.
- Use `--mode enterprise` for air-gapped corporate environments (runs Planning & Resourcing in isolated local subagents with zero data leaving the network).

## 3. Run the Full MNC Agile Loop (Active UAT)
> Holocube separates **hidden `.holocube/`** (internal engine state, OS-hidden + `.git/info/exclude`) from **visible `holocube/`** (human-readable `PRD.md`, `FEASIBILITY.md`, `SRS.md`, `QA-REPORT.md`, `changes/` — visible in Explorer & auto-`.gitignore`d).

1. **Planning:** Say `"hi"` or run `holocube prompt generate --project-dir . --dept planning --idea "<your idea>"` (auto-copies to clipboard!) → paste into browser chat → paste `PRD` handover back → saved to `holocube/PRD.md`.
2. **Resourcing:** `holocube prompt generate --project-dir . --dept resourcing` (auto-attaches visible `holocube/PRD.md` and auto-copies!) → paste into a **new** browser chat → negotiate Options A/B/C → paste back → saved to `holocube/FEASIBILITY.md` & `holocube/SRS.md`.
3. **Design:** Queen Bee runs `holocube design system`, Stitch MCP (or `stitch.com` fallback), OpenSpec `holocube/changes/<slug>/`, and fresh EGM Goldfish review.
4. **Coding:** Queen Bee runs `holocube prime`, pulls live library docs via bundled **Context7 MCP**, checks callers via **Graphify**, dispatches disjoint-file Worker Bees via **Ruflo** (or native subagent Git worktrees) under TDD, and gates QA with fresh **Code Goldfish**.
5. **Paranoid QA:** Gate 0 Environment & Fault Isolation → Functional E2E (`agent-browser` / native browser) → Strix Security Red-Team + Counterevidence Judge (`holocube/QA-REPORT.md`) → `git status --porcelain` read-only check.
6. **Deploy & Maintenance:** Real build + Git release tag (`holocube/RELEASES.md`) → Maintenance (`holocube/POSTMORTEMS.md`) routes v2 features cleanly back to Planning.
7. **Emergency Override:** Say *"Emergency override"* anytime for a 10-minute hackathon / MVP bypass with zero ceremony.
