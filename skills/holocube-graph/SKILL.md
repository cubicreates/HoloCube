---
name: holocube-graph
description: Codebase Knowledge Graph engine powered by Graphify (Tree-sitter AST + docs). Use before blindly grepping large or unfamiliar repos to map module communities, God Nodes, blast radius, callers/callees, and attack paths at ~10x lower token cost.
---

# Holocube Knowledge Graph — Graphify Integration

## 1. Golden Token-Saving Rule (Graph First, Grep Second)
Whenever `graphify-out/graph.json` or `graphify-out/GRAPH_REPORT.md` exists in the project root (surfaced automatically by `holocube prime`):
1. **Read `graphify-out/GRAPH_REPORT.md` FIRST** to get the complete module map, communities, and high-blast-radius **God Nodes** in one read instead of scanning 50 files.
2. **Query the graph before raw file search:**
   - Broad architectural question: `graphify query "<question>" --budget 1500`
   - Trace exact dependency/attack path: `graphify path "<SourceSymbol>" "<TargetSymbol>"` (or `--dfs`)
   - Explain a specific node/module: `graphify explain "<Symbol>"`
   - Fast structural `file:line` lookups: `def`, `callers`, `callees`, `chain`, `importers`, `tests`, `outline`

## 2. Building or Updating the Graph
- **Check availability:** Run `holocube doctor --project-dir .` (`graphify_knowledge_graph`).
- **If `graphify` is installed:**
  - Initial build: `graphify .` (outputs `graphify-out/GRAPH_REPORT.md`, `graph.json`, interactive `graph.html`)
  - Fast incremental update (SHA-256 cached): `graphify . --update`
  - Zero-LLM background watcher: `graphify . --watch`
- **If not installed yet:** Install once via `uv tool install graphifyy` (or `pip install graphifyy`), or run ephemerally via `uvx --from graphifyy graphify`. If offline/unavailable, fall back cleanly to `holocube-openspec` recon.

## 3. Where Every Department Uses Graphify
- **Design Queen Bee:** Inspects God Nodes and module communities before writing `design.md`.
- **Coding Queen Bee (Ruflo / Worker Bees):** Queries `callers` / `importers` to carve truly disjoint file-ownership slices and checks diff **blast radius** during Code Goldfish review.
- **Paranoid QA & Strix Security:** Uses `graphify path` to trace `Entrypoint -> Auth -> DB` attack surfaces in seconds.
