# Sidebar-Powered Strix Protocol: Counterevidence & Fix Verification

## 1. Counterevidence Protocol (Zero False Positives)
Before any security finding is marked `CONFIRMED`, a fresh Counterevidence Judge MUST attempt to disprove it:
1. **Verify Reachability:** Is the vulnerable code actually reachable from an attacker-controlled entry point?
2. **Check Upstream Defenses:** Does middleware, framework auto-escaping, ORM parameterization, CSP, or RLS neutralize the attack?
3. **Demand Working PoC:** If no reproducible PoC succeeds against the live local app (or provable concrete exploit path), downgrade to `UNVERIFIED` or `REJECTED`.

## 2. Severity Calibration
- **Critical:** Unauthenticated RCE, full auth bypass, cross-tenant data dump, or direct secret/credential compromise.
- **High:** Authenticated IDOR/BFLA exposing sensitive user data, stored XSS on privileged surface, SQLi, or payment/logic bypass.
- **Medium:** Limited information disclosure, CSRF on non-critical action, missing rate limiting on sensitive endpoints, moderate CORS misconfig.
- **Low:** Defense-in-depth hardening, missing security headers without direct exploit chain.

## 3. Fix Verification
After Development patches a confirmed finding:
1. Re-run the exact original PoC — confirm it is cleanly blocked.
2. Check for bypass variants (case changes, encoding, alternate HTTP methods).
3. Confirm legitimate user workflows still pass.
