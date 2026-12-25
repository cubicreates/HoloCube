# Sidebar-Powered Strix Playbook: Injection & Server-Side Attacks

**Scope:** `localhost` / `127.0.0.1` / explicitly authorized staging targets ONLY.

## High-Yield Targets in AI-Built Apps
1. **SQL / NoSQL Injection:**
   - Audit raw SQL string interpolation, ORM `.raw()` / `unsafe` calls, dynamic `ORDER BY`/column names, and MongoDB `$where` / `$ne` / `$gt` object injection in JSON bodies.
2. **OS Command & Argument Injection:**
   - Audit `subprocess(..., shell=True)`, `child_process.exec`, template commands, and untrusted filenames passed to CLI tools (including leading `-` argument injection).
3. **SSRF (Server-Side Request Forgery):**
   - Audit URL fetchers, webhooks, PDF/image generators, and link previewers for unvalidated targets (`127.0.0.1`, `169.254.169.254`, `file://`, redirect chains).
4. **Path Traversal & Insecure File Uploads:**
   - Test `../`, encoded `%2e%2e`, Windows `\` separators, symlink escapes, missing MIME/content verification, and executable upload paths.
5. **Mass Assignment & Prototype Pollution:**
   - Send privileged fields (`role: "admin"`, `is_verified: true`, `plan: "enterprise"`, `__proto__`) in registration/profile update JSON payloads.

## Proof Requirement
Provide a reproducible scratch-directory PoC script or exact request/response proving server-side impact.
