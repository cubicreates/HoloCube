# Sidebar-Powered Strix Stack Playbook: Next.js & React

**Scope:** `localhost` / authorized staging only.

## High-Yield Checks
1. **Unprotected Server Actions & Route Handlers:** Check every `'use server'` action and `app/api/**/route.ts` for explicit server-side session + ownership checks (never rely solely on middleware or hidden UI).
2. **Client Bundle Secret Leaks:** Scan for `NEXT_PUBLIC_*` / `VITE_*` variables holding private keys, database URLs, or admin tokens.
3. **Middleware Bypass & Open Redirects:** Verify `middleware.ts` matcher coverage and check `next`/`redirect`/`callbackUrl` query params for external redirect injection.
4. **XSS & Hydration Injection:** Audit `dangerouslySetInnerHTML`, `href={userUrl}` (`javascript:` scheme), and unsanitized Markdown/HTML rendering.
5. **SSRF in Image/API Proxies:** Check `next.config` `remotePatterns` and custom `/api/proxy` or `/api/fetch` routes.
