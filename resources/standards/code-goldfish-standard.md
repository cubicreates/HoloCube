# Holocube Code Goldfish Standard

Fresh Goldfish Code Reviewers evaluate git diffs against these mandatory gates:

1. **Zero Spec Drift:** Every `WHEN / THEN` requirement in the approved spec is implemented; no unrequested hidden changes.
2. **Fail-Closed Safety:** No swallowed exceptions, no silent fallbacks hiding errors, strict input/path validation, zero leaked secrets.
3. **Cross-Platform Hygiene:** UTF-8 without BOM, safe path handling (no hardcoded drive letters or POSIX-only shell assumptions on Windows).
4. **Real Test Coverage:** Negative/failure paths and edge cases are tested with real assertions — no tautological mocks.
5. **Verifiable Citations:** Every 🔴 Blocker and 🟡 Major finding cites exact `file_path:line`.
