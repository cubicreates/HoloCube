# Holocube — M10 Release Engineering Report

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `HOLOCUBE v1.0 RELEASE CANDIDATE` (`1.0.0-rc.1`)  
**Publication Status:** **LOCAL ONLY — NOT PUBLISHED PUBLICLY**

---

## 1. Reproducible Release Artifacts (`dist/`)

Built deterministically via `py -3 -m core.tools.holocube_cli release build --output-dir dist` and verified via `release verify`:

| Artifact | Path | Size (Bytes) | Exact SHA-256 |
|---|---|---:|---|
| Release Archive | `dist/holocube-1.0.0-rc.1.zip` | `250,433` | `1e3cb24c4fc02b2e601870c2a667a2d5df10617d393603f1e995ee5750fca8bd` |
| Release Manifest | `dist/release-manifest.json` | — | `f12da43045c7185b9ad201023831f119add97153e74f34e6b10bdf918524f51b` |
| Checksums File | `dist/SHA256SUMS.txt` | — | Lists both verified SHA-256 digests |

---

## 2. Reproducibility & Cleanliness Verification

- **Byte-for-Byte Reproducibility (`M10-REL-01`):** Two independent builds into separate disposable directories produced the **exact same SHA-256** (`1e3cb24c4fc02b2e601870c2a667a2d5df10617d393603f1e995ee5750fca8bd`) using fixed ZipInfo timestamps (`2026-01-01T00:00:00Z`) and sorted POSIX member paths.
- **Included Canonical Files:** `86` files (`core/`, `skills/`, `README.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `docs/HOLOCUBE-v1.0-RELEASE-NOTES.md`, `docs/HOLOCUBE-v1.0-QUICK-START.md`).
- **Excluded Categories:** `.git/`, `__pycache__/`, `*.pyc`, `tests/`, `dist/`, private keys, user project data, temporary files, test credentials, and personal host paths.
- **Secret & Personal-Path Leak Scan:** `secret_and_path_scan_clean = true` (`0` matches).
- **Clean-Environment Installation Verified:** Installed directly from `holocube-1.0.0-rc.1.zip` into clean disposable `HOLOCUBE_HOME` directories in both `M10-INST-01` and `M10-E2E-01` with `integrity_verified = true`.
