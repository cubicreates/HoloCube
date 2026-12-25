# Sidebar-Powered Strix Stack Playbook: LLM & Agentic Applications

**Scope:** `localhost` / authorized staging only.

## High-Yield Checks
1. **Indirect Prompt Injection:** Test untrusted user/document/web inputs fed into prompts for instruction override, tool hijacking, or data exfiltration via Markdown images/links.
2. **Unauthorized Tool / Action Execution:** Verify destructive or privileged tool calls require server-side authorization and explicit human confirmation — never trust model output alone.
3. **System Prompt & Secret Leakage:** Check whether system prompts embed API keys, internal URLs, or tenant secrets that can be extracted via prompt probing.
4. **Unsafe Output Handling:** Audit LLM-generated SQL, shell commands, HTML, or code executed without strict sandboxing, parameterization, or schema validation.
