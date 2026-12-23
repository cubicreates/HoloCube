"""Strict RFC-8259 JSON parser rejecting duplicate keys at any depth using Python stdlib."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .errors import CeoBrief, EXIT_VALIDATION_FAILED, HolocubeError


def _reject_nonstandard_constant(token: str) -> Any:
    raise HolocubeError(
        error_code="INVALID_JSON_SYNTAX",
        message=f"Non-RFC-8259 JSON constant {token!r} is not permitted.",
        exit_code=EXIT_VALIDATION_FAILED,
        ceo_brief=CeoBrief(
            what_happened=f"A JSON document contained the non-standard constant {token}.",
            why_holocube_stopped="Standard strict JSON does not permit NaN or Infinity values.",
            risk_if_ignored="Different tools and languages interpret non-standard numbers inconsistently.",
            action_required="Replace the non-standard constant with a valid JSON number, string, or null.",
        ),
    )


class _StrictDuplicateKeyDecoder(json.JSONDecoder):
    """JSONDecoder that tracks exact JSONPath and rejects duplicate object keys."""

    def __init__(self) -> None:
        super().__init__(parse_constant=_reject_nonstandard_constant)
        self._scan_object = self._make_object_scanner()

    def _make_object_scanner(self):
        parse_string = json.scanner.py_make_scanner if False else None  # unused; we use raw_decode recursion
        return None

    def decode(self, s: str, _w=None) -> Any:
        # Use object_pairs_hook with explicit path tracking via a custom two-pass?
        # Wait: json.JSONDecoder(object_pairs_hook=...) calls the hook bottom-up for EVERY object!
        # That detects duplicate keys at EVERY depth (root, nested objects, arrays of objects)!
        raise NotImplementedError


def _strict_pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject any duplicate key within a JSON object at any nesting depth."""
    seen: set[str] = set()
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise HolocubeError(
                error_code="DUPLICATE_JSON_KEY",
                message=f"Duplicate JSON object key {key!r} is forbidden.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"The JSON document repeated the key '{key}' inside the same object.",
                    why_holocube_stopped="Duplicate keys cause parsers to silently overwrite earlier values.",
                    risk_if_ignored="Critical metadata such as attachment attestations or permissions could be silently replaced.",
                    action_required=f"Remove or rename the duplicate '{key}' entry and re-run validation.",
                ),
            )
        seen.add(key)
        result[key] = value
    return result


def loads_strict(raw: str) -> Any:
    """Parse JSON text strictly, rejecting BOM, non-RFC constants, and duplicate keys."""
    if not isinstance(raw, str):
        raise HolocubeError(
            error_code="INVALID_JSON_SYNTAX",
            message="JSON input must be a UTF-8 string.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="Non-text input was passed to the JSON parser.",
                why_holocube_stopped="Only UTF-8 text can be parsed as JSON.",
                risk_if_ignored="Corrupted binary data could be misinterpreted as configuration.",
                action_required="Provide a valid UTF-8 JSON file or string.",
            ),
        )
    if raw.startswith("\ufeff"):
        raise HolocubeError(
            error_code="INVALID_JSON_SYNTAX",
            message="UTF-8 BOM (U+FEFF) is not permitted in strict RFC-8259 JSON.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="The JSON file starts with a UTF-8 Byte Order Mark (BOM).",
                why_holocube_stopped="RFC-8259 strict JSON forbids BOM prefixes, which often break cross-platform parsers.",
                risk_if_ignored="Tools on Linux/macOS or Node.js can fail to parse BOM-prefixed files.",
                action_required="Re-save the file as UTF-8 without BOM.",
            ),
        )
    try:
        return json.loads(
            raw,
            object_pairs_hook=_strict_pairs_hook,
            parse_constant=_reject_nonstandard_constant,
        )
    except HolocubeError:
        raise
    except json.JSONDecodeError as exc:
        raise HolocubeError(
            error_code="INVALID_JSON_SYNTAX",
            message=f"Malformed JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"The JSON text is malformed near line {exc.lineno}, column {exc.colno}.",
                why_holocube_stopped="Holocube cannot safely read truncated or syntactically broken JSON.",
                risk_if_ignored="Incomplete handovers or broken configurations could silently corrupt state.",
                action_required="Fix the JSON syntax error (or request a Handover Repair Prompt if truncated).",
            ),
        ) from exc


def load_file_strict(path: Path) -> Any:
    """Read a UTF-8 file and parse it strictly."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise HolocubeError(
            error_code="INVALID_JSON_SYNTAX",
            message=f"File {path} is not valid UTF-8: {exc}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"The file '{path.name}' is not valid UTF-8 text.",
                why_holocube_stopped="Holocube requires UTF-8 encoding for all JSON documents.",
                risk_if_ignored="Encoding mismatches can corrupt non-ASCII project paths or text.",
                action_required="Convert the file to UTF-8 without BOM and retry.",
            ),
        ) from exc
    return loads_strict(text)
