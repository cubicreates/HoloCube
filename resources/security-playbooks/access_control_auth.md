# Sidebar-Powered Strix Playbook: Access Control & Authentication

**Scope:** `localhost` / `127.0.0.1` / explicitly authorized staging targets ONLY.

## High-Yield Targets in AI-Built Apps
1. **IDOR / BOLA (Broken Object Level Authorization):**
   - Inspect every route taking an `id`, `user_id`, `org_id`, `file_id`, or `slug`.
   - Test accessing User B's record using User A's session/token (GET, PUT, PATCH, DELETE).
2. **BFLA (Broken Function Level Authorization):**
   - Check admin/staff/internal endpoints (`/api/admin/*`, `/api/export`, `/api/debug`, server actions).
   - Verify server-side role checks exist — not just hidden UI buttons.
3. **JWT & Session Flaws:**
   - Check for `alg: none`, weak/hardcoded signing secrets, missing `exp`/signature verification, predictable reset tokens, and missing `HttpOnly`/`SameSite` flags on session cookies.
4. **Multi-Tenant / Row-Level Isolation (Supabase/Firebase/Postgres):**
   - Check for missing RLS policies, overly broad `USING (true)` rules, or client-supplied `tenant_id` trusted blindly by the server.

## Proof Requirement
Record exact HTTP method, URL, headers (redacted), payload, and server response proving unauthorized access.
