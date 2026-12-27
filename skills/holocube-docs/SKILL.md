---
name: holocube-docs
description: Live, version-exact library and framework documentation engine powered by bundled Context7 MCP (with ctx7 CLI fallback). Use before writing code, verifying API signatures, or upgrading dependencies on fast-moving frameworks (Next.js, React, Tailwind, FastAPI, Supabase, Prisma, Flutter, etc.) to prevent outdated API hallucinations.
---

# Holocube Live Docs — Context7 Integration

## 1. When to Activate
Use this skill whenever Design, Coding, or Maintenance touches an external library, framework, or SDK whose API may have changed since model training (e.g., Next.js 15/16, React 19, Tailwind v4, Supabase, FastAPI, Pydantic v2, Prisma, Flutter, Stripe).

## 2. Primary Path — Bundled `context7` MCP Server (`https://mcp.context7.com/mcp`)
1. **Step 1 — Resolve Library ID:** Call `resolve-library-id` with `libraryName` and a focused `query`. Pick the exact official library match (highest benchmark score).
2. **Step 2 — Fetch Version-Exact Docs:** Call `query-docs` with:
   - `libraryId`: the resolved ID (must start with `/`, e.g. `/vercel/next.js`)
   - `query`: scoped to **one single concept** per call (split multi-topic questions into separate calls so ranking stays sharp)
   - `version`: exact version pinned in `package.json` / `pyproject.toml` / `pubspec.yaml` when known

## 3. Fallback Path — `ctx7` CLI (For Non-MCP Harnesses)
If `context7` MCP tools are unavailable in the current harness, use the CLI (`ctx7` or `npx ctx7@latest`):
```bash
ctx7 library <name> "<query>"        # Step 1: resolve /org/repo ID
ctx7 docs <libraryId> "<query>"      # Step 2: fetch live docs
```
If offline or rate-limited, fall back to `search_web` against official documentation domains.

## 4. Enterprise Privacy Note
Only send **public library names and generic API questions** to Context7 — never include proprietary business logic, internal URLs, or secrets in doc queries.
