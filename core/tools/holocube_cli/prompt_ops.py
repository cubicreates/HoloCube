"""DLP-Scrubbed Outbound Mega-Prompt Generator.

Generates clean, persona-driven SDLC Mega Prompts for external chatbots
(ChatGPT / Gemini / Grok / DeepSeek) or Stitch (`stitch.com`), while:
1. Automatically scrubbing secrets/credentials via `secrets_guard.scrub_outbound_text`.
2. Listing exact local files the user should attach (e.g., `PRD.md` for Resourcing).
3. Respecting `enterprise` privacy mode (explicitly advising local isolated subagent
   execution instead of public consumer browser chatbots).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from .errors import (
    CeoBrief,
    EXIT_PRECONDITION_BLOCKED,
    EXIT_VALIDATION_FAILED,
    HolocubeError,
)
from .output import utc_now_iso
from .paths import safe_write_bytes
from .project import load_project_identity, repo_root
from .secrets_guard import scrub_outbound_text

VALID_PROMPT_DEPTS = ("planning", "resourcing", "stitch")


def _copy_to_clipboard(text: str) -> bool:
    """Copy UTF-8 text to the OS clipboard using native tools (zero external Python deps)."""
    try:
        if sys.platform == "win32":
            ps = shutil.which("powershell") or shutil.which("pwsh")
            if ps:
                proc = subprocess.run(
                    [
                        ps,
                        "-NoProfile",
                        "-NonInteractive",
                        "-Command",
                        "[Console]::InputEncoding = [System.Text.Encoding]::UTF8; Set-Clipboard -Value ([Console]::In.ReadToEnd())",
                    ],
                    input=text.encode("utf-8"),
                    capture_output=True,
                    timeout=4,
                    check=False,
                )
                if proc.returncode == 0:
                    return True
            clip = shutil.which("clip")
            if clip:
                proc = subprocess.run([clip], input=text.encode("utf-16-le"), capture_output=True, timeout=3, check=False)
                return proc.returncode == 0
            return False
        if sys.platform == "darwin":
            pb = shutil.which("pbcopy")
            if pb:
                proc = subprocess.run([pb], input=text.encode("utf-8"), capture_output=True, timeout=3, check=False)
                return proc.returncode == 0
            return False
        for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]):
            if shutil.which(cmd[0]):
                proc = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, timeout=3, check=False)
                if proc.returncode == 0:
                    return True
        return False
    except Exception:
        return False


def copy_existing_mega_prompt(*, project_dir: str | Path, department: str) -> dict[str, Any]:
    """Re-copy an already generated Mega Prompt to the OS clipboard."""
    dept = department.strip().lower()
    if dept not in VALID_PROMPT_DEPTS:
        raise HolocubeError(
            error_code="INVALID_PROMPT_DEPARTMENT",
            message=f"Unsupported prompt department '{department}'. Choose from {VALID_PROMPT_DEPTS}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown Mega Prompt department '{department}'.",
                why_holocube_stopped="Choose planning, resourcing, or stitch.",
                risk_if_ignored="None.",
                action_required="Pass --dept planning, --dept resourcing, or --dept stitch.",
            ),
        )
    pdir, _ = load_project_identity(project_dir)
    out_path = pdir / ".holocube" / "prompts" / f"{dept}-mega-prompt.md"
    if not out_path.is_file():
        raise HolocubeError(
            error_code="PROMPT_FILE_NOT_FOUND",
            message=f"No generated prompt found at '{out_path}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Prompt file '{out_path}' does not exist yet.",
                why_holocube_stopped="Generate the prompt before copying it.",
                risk_if_ignored="None.",
                action_required=f"Run `holocube prompt generate --project-dir . --dept {dept}` first.",
            ),
        )
    copied = _copy_to_clipboard(out_path.read_text(encoding="utf-8"))
    return {
        "department": dept,
        "prompt_path": str(out_path),
        "prompt_file_uri": out_path.as_uri(),
        "copied_to_clipboard": copied,
    }


def generate_mega_prompt(
    *,
    project_dir: str | Path,
    department: str,
    idea: str = "",
    attach_files: list[str] | None = None,
    copy_to_clipboard: bool = True,
) -> dict[str, Any]:
    """Build and DLP-scrub an outbound Mega Prompt saved under `.holocube/prompts/`."""
    dept = department.strip().lower()
    if dept not in VALID_PROMPT_DEPTS:
        raise HolocubeError(
            error_code="INVALID_PROMPT_DEPARTMENT",
            message=f"Unsupported prompt department '{department}'. Choose from {VALID_PROMPT_DEPTS}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Unknown Mega Prompt department '{department}'.",
                why_holocube_stopped="Mega Prompts are generated for planning, resourcing, or stitch.",
                risk_if_ignored="Wrong prompt rubric.",
                action_required="Pass --dept planning, --dept resourcing, or --dept stitch.",
            ),
        )

    pdir, meta = load_project_identity(project_dir)
    tpl_path = repo_root() / "core" / "templates" / "mega-prompts" / f"{dept}.md"
    if not tpl_path.is_file():
        raise HolocubeError(
            error_code="PROMPT_TEMPLATE_MISSING",
            message=f"Mega Prompt template not found at '{tpl_path}'.",
            exit_code=EXIT_PRECONDITION_BLOCKED,
            ceo_brief=CeoBrief(
                what_happened=f"Template '{dept}.md' is missing from core/templates/mega-prompts/.",
                why_holocube_stopped="Cannot assemble Mega Prompt without its SDLC rubric.",
                risk_if_ignored="Generic ungrounded prompt.",
                action_required="Restore core/templates/mega-prompts/ templates.",
            ),
        )

    template_body = tpl_path.read_text(encoding="utf-8").strip()
    attachments: list[str] = []
    missing_attachments: list[str] = []
    for raw_att in attach_files or []:
        rel = raw_att.strip().replace("\\", "/")
        if not rel:
            continue
        attachments.append(rel)
        if not (pdir / rel).is_file():
            missing_attachments.append(rel)

    # Auto-suggest PRD.md for Resourcing if it exists and user didn't pass explicit attachments
    if dept == "resourcing" and not attachments:
        default_prd = pdir / ".holocube" / "docs" / "PRD.md"
        if default_prd.is_file():
            attachments.append(".holocube/docs/PRD.md")

    mode = meta.get("mode", "external")
    header_lines = [
        f"# HOLOCUBE MEGA PROMPT — {dept.upper()} DEPARTMENT",
        f"- **Project:** {meta.get('project_name', meta['project_slug'])} (`{meta['project_id']}`)",
        f"- **Privacy Mode:** `{mode}`",
        f"- **Generated (UTC):** {utc_now_iso()}",
    ]
    if mode == "enterprise":
        header_lines.append(
            "- **ENTERPRISE AIR-GAP NOTICE:** Run this prompt inside an **approved internal/local subagent** — do NOT paste proprietary context into public consumer chatbots."
        )
    else:
        header_lines.append(
            "- **External Browser Courier:** Open a **FRESH chat** in ChatGPT, Gemini, Grok, or DeepSeek, attach any listed files, and paste this entire prompt."
        )

    sections = ["\n".join(header_lines), "", template_body]
    if idea.strip():
        sections.extend(["", "## Project Idea / Context Provided by User", idea.strip()])
    if attachments:
        att_lines = [f"- `{a}`" + (" *(WARNING: not yet found on disk)*" if a in missing_attachments else "") for a in attachments]
        sections.extend(["", "## Files to Attach in This Chat", *att_lines])

    raw_prompt = "\n".join(sections).strip() + "\n"
    scrubbed_prompt, dlp_rules = scrub_outbound_text(raw_prompt)

    prompts_dir = pdir / ".holocube" / "prompts"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    out_path = prompts_dir / f"{dept}-mega-prompt.md"
    safe_write_bytes(out_path, scrubbed_prompt.encode("utf-8"), [prompts_dir])
    copied = _copy_to_clipboard(scrubbed_prompt) if copy_to_clipboard else False

    return {
        "department": dept,
        "privacy_mode": mode,
        "prompt_path": str(out_path),
        "prompt_file_uri": out_path.as_uri(),
        "copied_to_clipboard": copied,
        "copy_command": f"holocube prompt copy --project-dir . --dept {dept}",
        "attachments": attachments,
        "missing_attachments": missing_attachments,
        "dlp_redactions_applied": dlp_rules,
        "dlp_clean": len(dlp_rules) == 0,
    }
