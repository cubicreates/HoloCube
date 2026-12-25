# Sidebar-Powered Strix Playbook: Client, API & Business Logic Attacks

**Scope:** `localhost` / `127.0.0.1` / explicitly authorized staging targets ONLY.

## High-Yield Targets in AI-Built Apps
1. **XSS (Stored, Reflected, DOM):**
   - Audit `dangerouslySetInnerHTML`, `v-html`, `innerHTML`, Markdown renderers, `javascript:` URLs in `href`/`src`, and unsanitized SVG uploads. Validate live execution via Browser subagent or `agent-browser`.
2. **CSRF & CORS Misconfiguration:**
   - Check state-changing endpoints for missing CSRF protection, `Access-Control-Allow-Origin: *` combined with credentials, or reflected `Origin` headers.
3. **Business Logic & Race Conditions:**
   - Test negative quantities/prices, coupon/credit double-spend via parallel concurrent requests, skipping multi-step checkout/onboarding steps, and client-trusted totals.
4. **Information Disclosure & Secrets:**
   - Check `/api/*` error stack traces, source maps, `.env` exposure, hardcoded API keys in frontend bundles (`NEXT_PUBLIC_*` / `VITE_*` leaks), and overly verbose user-enumeration responses.
5. **LLM / Agentic App Security (if applicable):**
   - Test indirect prompt injection via user-controlled data, unauthorized tool invocation, and system-prompt/secret exfiltration.

## Proof Requirement
Capture exact browser reproduction steps, console/network evidence, or concurrent PoC output.
