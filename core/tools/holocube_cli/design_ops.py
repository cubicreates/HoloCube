"""Holocube Design Department Engine (M11): Zero-Dependency BM25 Anti-Slop UI/UX Design System Generator.

Wraps the vendored MIT-licensed BM25 design-system reasoning engine (pure Python 3 stdlib)
so Design and Development agents can generate tailored palettes, typography pairings,
layout patterns, anti-patterns, and stack-specific checklists offline in <0.1s.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

from .errors import CeoBrief, EXIT_VALIDATION_FAILED, HolocubeError

_ENGINE_ROOT = Path(__file__).resolve().parent / "ui_design_engine"
_SCRIPTS_DIR = _ENGINE_ROOT / "scripts"
_DATA_DIR = _ENGINE_ROOT / "data"


def _load_engine_modules() -> tuple[Any, Any]:
    """Load vendored stdlib core & design_system modules cleanly without colliding with Holocube's `core` package."""
    if "_hc_ui_core" in sys.modules and "_hc_ui_design_system" in sys.modules:
        return sys.modules["_hc_ui_core"], sys.modules["_hc_ui_design_system"]

    saved_core = sys.modules.get("core")
    saved_rc = sys.modules.get("reasoning_contract")
    saved_ds = sys.modules.get("design_system")
    try:
        loaded: dict[str, Any] = {}
        for mod_name, alias in (
            ("core", "_hc_ui_core"),
            ("reasoning_contract", "_hc_ui_reasoning_contract"),
            ("design_system", "_hc_ui_design_system"),
        ):
            mod_path = _SCRIPTS_DIR / f"{mod_name}.py"
            if not mod_path.is_file():
                raise HolocubeError(
                    error_code="DESIGN_ENGINE_MISSING",
                    message=f"Bundled UI/UX design engine module not found: {mod_path}",
                    exit_code=EXIT_VALIDATION_FAILED,
                    ceo_brief=CeoBrief(
                        what_happened="Bundled UI/UX design engine files are missing.",
                        why_holocube_stopped="Cannot generate design system without core scripts.",
                        risk_if_ignored="Broken Design department tooling.",
                        action_required="Run `holocube repair` to restore core engine files.",
                    ),
                )
            spec = importlib.util.spec_from_file_location(alias, str(mod_path))
            assert spec is not None and spec.loader is not None
            module = importlib.util.module_from_spec(spec)
            sys.modules[mod_name] = module
            sys.modules[alias] = module
            spec.loader.exec_module(module)
            loaded[alias] = module
        return loaded["_hc_ui_core"], loaded["_hc_ui_design_system"]
    finally:
        if saved_core is not None:
            sys.modules["core"] = saved_core
        else:
            sys.modules.pop("core", None)
        if saved_rc is not None:
            sys.modules["reasoning_contract"] = saved_rc
        else:
            sys.modules.pop("reasoning_contract", None)
        if saved_ds is not None:
            sys.modules["design_system"] = saved_ds
        else:
            sys.modules.pop("design_system", None)


def list_supported_stacks() -> list[str]:
    stacks_dir = _DATA_DIR / "stacks"
    if not stacks_dir.is_dir():
        return []
    return sorted(p.stem for p in stacks_dir.glob("*.csv"))


def design_system_generate(
    *,
    query: str,
    project_name: str | None = None,
    stack: str | None = None,
    output_format: str = "markdown",
) -> dict[str, Any]:
    """Generate a tailored UI/UX design system and optional stack guidelines."""
    if not query or not query.strip():
        raise HolocubeError(
            error_code="DESIGN_QUERY_EMPTY",
            message="Design system query must be a non-empty product/domain description.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Empty design system query supplied.",
                why_holocube_stopped="A product domain or style description is required for BM25 ranking.",
                risk_if_ignored="Generic UI output.",
                action_required='Pass a query such as `holocube design system "fintech SaaS dashboard" --stack nextjs`.',
            ),
        )
    if output_format not in ("markdown", "ascii"):
        raise HolocubeError(
            error_code="INVALID_DESIGN_FORMAT",
            message=f"Unsupported output format {output_format!r}. Use 'markdown' or 'ascii'.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"Invalid format '{output_format}'.",
                why_holocube_stopped="Only markdown and ascii formats are supported.",
                risk_if_ignored="None.",
                action_required="Use --format markdown or --format ascii.",
            ),
        )

    core_mod, ds_mod = _load_engine_modules()
    raw = ds_mod.generate_design_system(
        query=query.strip(),
        project_name=project_name or query.strip().title(),
        output_format=output_format,
        persist=False,
    )

    stack_guidance: dict[str, Any] | None = None
    if stack:
        supported = list_supported_stacks()
        if stack not in supported:
            raise HolocubeError(
                error_code="UNSUPPORTED_DESIGN_STACK",
                message=f"Unknown UI stack '{stack}'. Supported stacks: {', '.join(supported)}",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Stack '{stack}' is not in the bundled UI/UX stack catalog.",
                    why_holocube_stopped="Invalid stack name cannot be queried.",
                    risk_if_ignored="Missing framework guidelines.",
                    action_required=f"Choose from: {', '.join(supported[:10])}...",
                ),
            )
        stack_guidance = core_mod.search_stack(query.strip(), stack, max_results=5)

    text_out = raw.get("text", "") if isinstance(raw, dict) else str(raw)
    return {
        "query": query.strip(),
        "project_name": project_name or query.strip().title(),
        "output_format": output_format,
        "stack": stack,
        "available_stacks_count": len(list_supported_stacks()),
        "design_system_text": text_out,
        "stack_guidance": stack_guidance,
    }
