# Sidebar-Powered Strix Stack Playbook: Supabase & Firebase

**Scope:** `localhost` / authorized staging only.

## High-Yield Checks
1. **Exposed `service_role` / Admin Credentials:** Confirm `SUPABASE_SERVICE_ROLE_KEY` or Firebase Admin SDK JSON never appears in frontend code, client env files, or git history.
2. **Missing or Overly Broad RLS / Firestore Rules:** Inspect migrations and rule files for tables without `ENABLE ROW LEVEL SECURITY`, `USING (true)` write policies, or `allow read, write: if true;`.
3. **Storage Bucket Misconfiguration:** Check whether user-uploaded buckets allow public listing, unauthenticated writes, or cross-user file overwrites.
4. **Edge Functions / Cloud Functions Auth:** Verify JWT verification is enforced inside function handlers, not disabled globally.
