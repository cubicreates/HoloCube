"""Unified One-Plugin Capability Broker (`holocube doctor`).

Detects available native, MCP, and external CLI capabilities across all integrated
inspirations (Ruflo, Stitch, UI UX Pro Max, Beads, EGM, OpenSpec, Strix,
Agent-Browser, Agent-Reach, Video /watch, Git) and declares deterministic zero-friction
fallbacks so Holocube works out-of-the-box as a single plugin.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

from .project import repo_root


def _which_any(*names: str) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def inspect_capabilities(*, project_dir: str | Path | None = None) -> dict[str, Any]:
    """Probe all integrated plugin capabilities read-only and report primary + fallback paths."""
    root = repo_root()
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    git_bin = _which_any("git")
    node_bin = _which_any("node")
    npx_bin = _which_any("npx", "npx.cmd")
    uvx_bin = _which_any("uvx")
    ruflo_bin = _which_any("ruflo")
    agent_browser_bin = _which_any("agent-browser")
    agent_reach_bin = _which_any("agent-reach")
    graphify_bin = _which_any("graphify")
    ctx7_bin = _which_any("ctx7")
    ffmpeg_bin = _which_any("ffmpeg")
    ytdlp_bin = _which_any("yt-dlp")
    docker_bin = _which_any("docker")

    ui_engine_ok = (root / "core" / "tools" / "holocube_cli" / "ui_design_engine" / "scripts" / "design_system.py").is_file()
    playbooks_dir = root / "resources" / "security-playbooks"
    strix_playbooks_count = len(list(playbooks_dir.rglob("*.md"))) if playbooks_dir.is_dir() else 0
    agents_dir = root / "agents"
    egm_personas_count = len(list(agents_dir.glob("*.md"))) if agents_dir.is_dir() else 0

    capabilities: list[dict[str, Any]] = [
        {
            "id": "ui_ux_pro_max",
            "department": "Design",
            "tier": "native_builtin",
            "status": "READY" if ui_engine_ok else "MISSING",
            "primary": "Bundled Python stdlib BM25 design-system engine",
            "fallback": None,
        },
        {
            "id": "stitch",
            "department": "Design",
            "tier": "mcp_with_fallback",
            "status": "READY_VIA_HOST_MCP_OR_PROMPT",
            "primary": "Host IDE StitchMCP (generate_screen_from_text / generate_variants)",
            "fallback": "DLP-scrubbed stitch.com Mega Prompt (`holocube prompt generate --dept stitch`)",
        },
        {
            "id": "ruflo",
            "department": "Design & Coding",
            "tier": "managed_or_fallback",
            "status": "READY_LOCAL" if ruflo_bin else ("READY_EPHEMERAL_NPX" if npx_bin else "FALLBACK_NATIVE_SUBAGENTS"),
            "binary": ruflo_bin or npx_bin,
            "primary": "Ruflo Queen-Bee/Worker-Bee swarm (`ruflo` / `npx ruflo`)",
            "fallback": "Native IDE subagents (`invoke_subagent`/`Agent`/`spawn_agent`) + Git worktrees",
        },
        {
            "id": "beads_task_memory",
            "department": "Coding",
            "tier": "native_builtin",
            "status": "READY",
            "primary": "Bundled Python stdlib task DAG (`backlog`, `prime`, `remember`, `recall`)",
            "fallback": None,
        },
        {
            "id": "elephant_goldfish_model",
            "department": "Design & Coding",
            "tier": "native_builtin",
            "status": "READY" if egm_personas_count > 0 else "MISSING",
            "personas_count": egm_personas_count,
            "primary": "Fresh zero-history Goldfish subagents using bundled `agents/*.md` personas",
            "fallback": None,
        },
        {
            "id": "openspec",
            "department": "Design & Coding",
            "tier": "native_builtin",
            "status": "READY",
            "primary": "Native `.holocube/changes/<slug>/` delta spec convention (`proposal/specs/design/tasks`)",
            "fallback": None,
        },
        {
            "id": "strix_security_qa",
            "department": "QA",
            "tier": "native_builtin",
            "status": "READY" if strix_playbooks_count > 0 else "MISSING",
            "playbooks_count": strix_playbooks_count,
            "docker_sandbox_available": bool(docker_bin),
            "primary": "Sidebar-Powered Strix playbooks + Counterevidence Judge (0 extra LLM API keys)",
            "fallback": "Optional Docker tool sandbox (`nuclei`, `ffuf`, `sqlmap`) when Docker is running",
        },
        {
            "id": "agent_browser",
            "department": "QA",
            "tier": "managed_or_fallback",
            "status": "READY_LOCAL" if agent_browser_bin else ("READY_EPHEMERAL_NPX" if npx_bin else "FALLBACK_HOST_BROWSER"),
            "binary": agent_browser_bin or npx_bin,
            "primary": "Vercel Labs `agent-browser` accessibility-tree E2E CLI",
            "fallback": "Host IDE built-in `browser` subagent",
        },
        {
            "id": "claude_video_watch",
            "department": "QA & Planning",
            "tier": "managed_or_fallback",
            "status": "READY_LOCAL" if ffmpeg_bin else "FALLBACK_HOST_VIDEO_READER",
            "binaries": {"ffmpeg": ffmpeg_bin, "yt_dlp": ytdlp_bin},
            "primary": "Timestamped frame & transcript extraction (`/watch`)",
            "fallback": "Host IDE native multimodal video reader (`read_file` with VideoOptions)",
        },
        {
            "id": "agent_reach",
            "department": "Planning & Resourcing",
            "tier": "managed_or_fallback",
            "status": "READY_LOCAL" if agent_reach_bin else ("READY_EPHEMERAL_UVX" if uvx_bin else "FALLBACK_WEB_SEARCH"),
            "binary": agent_reach_bin or uvx_bin,
            "primary": "`agent-reach` multi-platform reader (GitHub, YouTube, Reddit, X)",
            "fallback": "Host IDE `search_web` / browser research",
        },
        {
            "id": "graphify_knowledge_graph",
            "department": "Design, Coding, QA & Brownfield",
            "tier": "managed_or_fallback",
            "status": "READY_LOCAL" if graphify_bin else ("READY_EPHEMERAL_UVX" if uvx_bin else "FALLBACK_OPENSPEC_RECON"),
            "binary": graphify_bin or uvx_bin,
            "graph_present": bool(project_dir and (Path(project_dir).resolve() / "graphify-out" / "graph.json").is_file()),
            "primary": "Graphify Tree-sitter AST knowledge graph (`graphify` / `uv tool install graphifyy` -> `GRAPH_REPORT.md`, `callers`, `path`, `query`)",
            "fallback": "Native `holocube prime` + `OpenSpec` codebase recon",
        },
        {
            "id": "context7_live_docs",
            "department": "Design, Coding & Maintenance",
            "tier": "mcp_with_fallback",
            "status": "READY_VIA_BUNDLED_MCP" if (root / "mcp_config.json").is_file() else ("READY_LOCAL" if ctx7_bin else "FALLBACK_WEB_SEARCH"),
            "binary": ctx7_bin or npx_bin,
            "mcp_endpoint": "https://mcp.context7.com/mcp",
            "primary": "Bundled Context7 MCP (`resolve-library-id` + `query-docs` for live version-exact library docs)",
            "fallback": "`ctx7` / `npx ctx7@latest` CLI or `search_web` against official docs",
        },
        {
            "id": "dlp_secrets_guard",
            "department": "All (Outbound Firewall)",
            "tier": "native_builtin",
            "status": "READY",
            "primary": "Deterministic 5-layer outbound secret & credential scrubber (`secrets_guard.py`)",
            "fallback": None,
        },
        {
            "id": "git_vcs",
            "department": "Coding, QA & Deployment",
            "tier": "system_tool",
            "status": "READY" if git_bin else "MISSING",
            "binary": git_bin,
            "primary": "Git worktrees, clean-tree QA diff checks, release tags & rollbacks",
            "fallback": None,
        },
    ]

    workspace_info: dict[str, Any] | None = None
    if project_dir is not None:
        pdir = Path(project_dir).resolve()
        workspace_info = {
            "project_dir": str(pdir),
            "initialized": (pdir / ".holocube" / "project.json").is_file(),
            "is_engine_repo": (pdir / ".holocube-engine-repo").is_file(),
            "is_git_repo": (pdir / ".git").exists(),
        }

    return {
        "python_version": py_ver,
        "node_available": bool(node_bin),
        "plugin_root": str(root),
        "workspace": workspace_info,
        "capabilities": capabilities,
    }
