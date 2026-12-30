# Holocube v1.3.27.12.26 CLI Reference

All commands run on **Python 3.11+ standard library only** (`py -3 -m core.tools.holocube_cli` on Windows, `python3 -m core.tools.holocube_cli` on macOS/Linux). Pass `--json` before any subcommand for machine-readable output.

---

## Commands

### `init`
Initialize the two-folder workspace layout: hidden `.holocube/` (OS-hidden like `.git`, excluded via `.git/info/exclude`) for internal engine state (`project.json`, `AGENTS.md`, `prompts/`, `tasks/`, `memory/`) and visible `holocube/` (auto-added to `.gitignore`) for human-readable deliverables (`PRD.md`, `FEASIBILITY.md`, `SRS.md`, `QA-REPORT.md`, `changes/`).
```bash
holocube init --project-dir . --name "MyApp" --mode external|enterprise --classification TBD|Mini|Medium|Mega
```

### `prime`
Return a compact session-start snapshot: project metadata, deterministic `resume_state` (for `"Hey, where were we?"`), ready Beads tasks, durable memories, visible `holocube/*.md` docs, Graphify `graph_available` status, and cached `pip`-style `update_status`.
```bash
holocube prime --project-dir .
```

### `doctor`
Run the **Unified One-Plugin Capability Broker** to inspect all 14 integrated capabilities (`ui_ux_pro_max`, `stitch`, `ruflo`, `beads_task_memory`, `elephant_goldfish_model`, `openspec`, `strix_security_qa`, `agent_browser`, `claude_video_watch`, `agent_reach`, `graphify_knowledge_graph`, `context7_live_docs`, `dlp_secrets_guard`, `git_vcs`) and their active primary/fallback paths.
```bash
holocube doctor --project-dir .
```

### `update`
Check GitHub for newer Holocube releases (24-hour local cache; automatically skipped in `--mode enterprise` air-gap workspaces) or apply an update in 1 command via `agy plugin install github:cubicreates/HoloCube` / `git pull --ff-only`.
```bash
holocube update --check [--force]
holocube update --apply [--dry-run]
```

### `prompt generate` / `prompt copy` / `prompt scrub`
Generate DLP-scrubbed outbound Mega Prompts (`planning`, `resourcing`, `stitch`) saved to `.holocube/prompts/<dept>-mega-prompt.md` — **automatically copied to your OS clipboard** (pass `--no-copy` to disable) with a clickable `prompt_file_uri` (`file:///...`) fallback link and persistent prompt history.
```bash
holocube prompt generate --project-dir . --dept planning --idea "Your idea" [--no-copy]
holocube prompt generate --project-dir . --dept resourcing [--attach holocube/PRD.md]
holocube prompt generate --project-dir . --dept stitch --idea "Design tokens + screens"
holocube prompt copy --project-dir . --dept planning|resourcing|stitch
holocube prompt scrub --file path/to/file.md
```
- `resourcing` automatically attaches visible `holocube/PRD.md` when present.
- All outbound prompts pass through `secrets_guard.scrub_outbound_text()` (redacting PEM keys, AWS/GitHub/API tokens, JWTs, URI passwords, and secret key-value fields).

### `design system` / `design stacks`
Run the offline pure-Python BM25 anti-slop UI/UX design-system generator (feeds Stitch MCP or `stitch.com`).
```bash
holocube design stacks
holocube design system "fintech analytics dashboard" --stack nextjs --format markdown
```

### `backlog` (Single Beads-Style Task DAG)
```bash
holocube backlog create --project-dir . --title "Build API" --priority 1 [--parent <id>] [--depends-on <id>]
holocube backlog ready --project-dir .
holocube backlog claim --project-dir . --task-id <id> --owner worker-1
holocube backlog close --project-dir . --task-id <id> --summary "Verified with tests"
holocube backlog list --project-dir . [--include-closed]
holocube backlog compact --project-dir .
```

### `remember` / `recall`
Store and retrieve durable cross-session architectural facts.
```bash
holocube remember --project-dir . --key db-engine --note "PostgreSQL 16 with pgvector" --category architecture
holocube recall --project-dir . [--key db-engine]
```
