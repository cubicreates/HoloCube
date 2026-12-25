# Holocube — M10 Platform Compatibility Matrix

**Milestone:** M10 — Production Hardening and Holocube v1.0 Release Readiness  
**Release Candidate:** `1.0.0-rc.1`  
**Evidence Register:** `core/platform-adapters/capabilities.json`

---

## 1. Host OS & Runtime Matrix

| Surface / Runtime | Supported Baseline | Tested on Verification Host | Evidence Classification |
|---|---|---|---|
| **Windows 11 (AMD64)** | Windows 10/11 | Windows 11 (`10.0.26100`) | **Live-Tested** |
| **macOS / Linux** | POSIX + Python 3.11+ | Not executed on this Windows host | **Documentation-Verified / Untested on Native OS** |
| **Python (Primary CLI)** | `>= 3.11.0` (stdlib only) | `3.13.5` | **Live-Tested** |
| **Node.js (Tier-0 Fallback)** | `>= 20.11.0` LTS | `22.18.0` | **Live-Tested** |
| **PowerShell (Windows Wrapper)** | `>= 5.1.0` | `5.1.26100` | **Live-Tested** |
| **Git (Optional VCS)** | `>= 2.35.0` | `2.50.1` | **Live-Tested** |
| **OpenSSH `ssh-keygen`** | Built-in OpenSSH | Windows System32 `ssh-keygen.exe` | **Live-Tested (Ed25519)** |

---

## 2. AI Coding Environment Capability Matrix

| Capability | Google Antigravity (Desktop App) | Claude Code (CLI) | OpenAI Codex (CLI Local) |
|---|---|---|---|
| **Evidence Classification** | **Locally Inspected & Live-Tested (CLI/Subagents)** | **Documentation-Verified (Not Installed on Host)** | **Documentation-Verified (Not Installed on Host)** |
| **Instruction Installation** | Adapter-Mediated (read-only detection; never mutates `~/.gemini` silently) | Adapter-Mediated (untested live) | Adapter-Mediated (untested live) |
| **Department & Specialist Routing** | Application-Level Policy (`dept`, `workflow`, `task`) | Application-Level Policy | Application-Level Policy |
| **Skills Integration** | Native + Application-Level (`skill`) | Adapter-Mediated | Adapter-Mediated |
| **MCP Availability** | Native | Native (doc-verified) | Native (doc-verified) |
| **Hooks & Lifecycle Enforcement** | Detective-Only / Host Tool Approval Prompts | Preventive (`PreToolUse` / `PreCompact` — doc-verified) | Preventive (`hooks.json` with user trust — doc-verified; Unsupported on Codex Cloud) |
| **Terminal Execution & Filesystem Permissions** | Host-Controlled + Application-Level (`guard exec-checked`) | Host-Controlled + Application-Level | Host-Controlled (`sandbox_mode=read-only` — doc-verified) + Application-Level |
| **Approval Controls** | Native Host Prompts + Cryptographic CEO Auth | Native Host Prompts + Cryptographic CEO Auth | Native Host Prompts + Cryptographic CEO Auth |
| **Context Persistence & Interrupted Recovery** | Application-Level (`SIRRP`, `recover`, `workflow`) | Application-Level (`SIRRP`, `recover`, `workflow`) | Application-Level (`SIRRP`, `recover`, `workflow`) |
| **Agent Isolation** | Native Subagent Context Isolation (NOT OS sandbox) | Subagent Markdown (doc-verified) | `fork_turns=none` (doc-verified) |
| **Evidence Capture** | Native + Application-Level (SHA-256 JSON evidence) | Application-Level | Application-Level |

---

## 3. Explicit Release Limitations

- **Claude Code CLI** and **OpenAI Codex CLI** are **not installed** on this Windows host; Holocube never silently installs them and does **not** claim live end-to-end verification on those surfaces.
- **macOS** and **Linux** native runs remain untested on this Windows host (code uses cross-platform `pathlib`/stdlib and POSIX wrappers, but live OS certification requires native macOS/Linux runners).
