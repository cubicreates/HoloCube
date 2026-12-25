---
name: holocube-qa-verify
description: Independent QA & SecOps playbook. Combines read-only integrity guards, token-light functional E2E browser testing (Browser subagent or agent-browser), and Sidebar-Powered Strix offensive security testing with zero extra LLM API keys.
---

# Holocube Independent QA & Sidebar-Powered Strix Security Verification

## 1. Strict Independence & Read-Only Guard (D-08)
- QA MUST run in an isolated context and MUST NOT modify application implementation source files.
- Before starting verification, snapshot the protected tree (`holocube guard snapshot-tree`); after verification, confirm zero unauthorized edits (`holocube guard verify-tree-unchanged`).
- **Target Scoping Safety (Non-Negotiable):** Dynamic functional and security tests are strictly restricted to `localhost`, `127.0.0.1`, or explicitly CEO-authorized staging targets. Never attack external production hosts.

## 2. Track A — Functional & E2E Browser Verification
1. Execute the project's real unit, integration, and build suites — never certify unexecuted or skipped checks as PASS.
2. For web/UI apps, exercise live user journeys against the running local server:
   - **In Antigravity:** Delegate live UI flows to the built-in `browser` subagent.
   - **In Claude Code / Codex (or headless CLI):** If `agent-browser` is installed, use token-light accessibility snapshots:
     ```bash
     agent-browser open http://localhost:<PORT>
     agent-browser snapshot -i
     agent-browser console
     agent-browser errors
     agent-browser a11y
     ```
   - Verify happy paths, invalid inputs, console errors, broken layouts, and accessibility regressions.

## 3. Track B — Sidebar-Powered Strix Security QA (Zero Extra `LLM_API_KEY`)
Instead of running a separate paid LLM inside Strix, use the host IDE's own sidebar AI + **fresh parallel attacker subagents** executing Holocube's bundled offensive playbooks (`resources/security-playbooks/`):

1. **Whitebox + Blackbox Parallel Attack Fan-Out:**
   - **Attacker 1 (Access Control & Auth):** IDOR, Broken Function-Level Authorization (BFLA), JWT/session flaws, privilege escalation (`resources/security-playbooks/access_control_auth.md`).
   - **Attacker 2 (Injection & Server-Side):** SQLi/NoSQLi, OS command injection, SSRF, path traversal, insecure file uploads, mass assignment (`resources/security-playbooks/injection_server_side.md`).
   - **Attacker 3 (Client, API & Business Logic):** XSS, CSRF, race conditions, workflow/payment bypasses, Supabase/Firebase/LLM prompt-injection misconfigs (`resources/security-playbooks/client_business_logic.md`).
   - Write disposable PoC reproduction scripts ONLY in scratch space (never inside `src/`).
2. **Optional Docker Tool Sandbox (Still Zero Extra LLM Key):**
   - If Docker is available and deeper scanning is requested, run standard security binaries (`opengrep`, `nuclei`, `ffuf`, `httpx`) inside a disposable container via `docker exec` while the sidebar AI orchestrates and interprets results.
3. **Mandatory Counterevidence Judge (Anti-False-Positive Gate):**
   - Spawn a fresh subagent using `agents/qa_counterevidence_judge.md` and `resources/security-playbooks/counterevidence.md`.
   - Every reported vulnerability MUST have: (a) a working PoC or concrete reproducible evidence, (b) an explicit attempt to *disprove* it, and (c) calibrated severity (Critical / High / Medium / Low).
4. **Fix Verification:**
   - After Development patches a finding, re-run the exact PoC exploit to prove the vulnerability is genuinely dead before signing off.

## 4. Deliverable
Write the consolidated QA & Security Evidence Report under `.holocube/qa/` with clickable file:line citations and pass/fail/blocked counts.
