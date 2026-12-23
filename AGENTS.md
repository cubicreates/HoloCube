# Holocube Engine Repository — Contributor Instructions

**Notice:** This repository contains `.holocube-engine-repo`. You are working on the **Holocube engine source code**, NOT inside a customer software project. Do NOT activate customer-project Planning/Resourcing/QA routing here.

- Follow `CONTRIBUTING.md` and `docs/architecture/PHASE1-CANONICAL-BLUEPRINT.md`.
- Locked decisions `D-00` through `D-25` are authoritative. Do not silently simplify safeguards, drop strict duplicate-key rejection, or introduce external package dependencies.
- Verify changes by running `py -3 tests/run_conformance.py` (or `python3 tests/run_conformance.py` on POSIX).
