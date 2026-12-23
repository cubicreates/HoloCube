"""Pure Python stdlib JSON Schema (Draft 2020-12 subset) validator — fail-closed on unknown keywords."""

from __future__ import annotations

import re
from typing import Any

from .errors import CeoBrief, EXIT_VALIDATION_FAILED, HolocubeError

SUPPORTED_KEYWORDS = frozenset(
    {
        "$schema",
        "$id",
        "title",
        "description",
        "$defs",
        "$ref",
        "type",
        "const",
        "enum",
        "required",
        "properties",
        "additionalProperties",
        "minProperties",
        "maxProperties",
        "items",
        "minItems",
        "maxItems",
        "uniqueItems",
        "minLength",
        "maxLength",
        "pattern",
        "minimum",
        "maximum",
        "allOf",
        "anyOf",
        "oneOf",
        "not",
        "if",
        "then",
        "else",
    }
)


def _json_type_matches(value: Any, expected: str) -> bool:
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return (isinstance(value, (int, float)) and not isinstance(value, bool))
    if expected == "string":
        return isinstance(value, str)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    raise ValueError(f"Unsupported JSON Schema type {expected!r}")


def _resolve_ref(ref: str, root_schema: dict[str, Any]) -> dict[str, Any]:
    if not ref.startswith("#/"):
        raise HolocubeError(
            error_code="UNSUPPORTED_SCHEMA_REF",
            message=f"Only local JSON pointer $ref is supported, got {ref!r}.",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened="A schema referenced an external pointer.",
                why_holocube_stopped="M0 schema validation supports only self-contained local references.",
                risk_if_ignored="External references could fail offline.",
                action_required="Use local #/$defs/... references inside canonical schemas.",
            ),
        )
    node: Any = root_schema
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            raise HolocubeError(
                error_code="INVALID_SCHEMA_REF",
                message=f"Broken schema $ref pointer {ref!r}.",
                exit_code=EXIT_VALIDATION_FAILED,
                ceo_brief=CeoBrief(
                    what_happened=f"Schema reference {ref} could not be resolved.",
                    why_holocube_stopped="A broken schema cannot validate data safely.",
                    risk_if_ignored="Invalid inputs might pass unchecked.",
                    action_required="Fix the $ref target in the schema file.",
                ),
            )
        node = node[part]
    return node


def _check_supported_keywords(schema: Any) -> None:
    if isinstance(schema, bool):
        return
    if not isinstance(schema, dict):
        raise ValueError("Schema node must be an object or boolean.")
    unknown = set(schema.keys()) - SUPPORTED_KEYWORDS
    if unknown:
        raise HolocubeError(
            error_code="UNSUPPORTED_SCHEMA_KEYWORD",
            message=f"Schema contains unsupported keyword(s): {sorted(unknown)}",
            exit_code=EXIT_VALIDATION_FAILED,
            ceo_brief=CeoBrief(
                what_happened=f"A schema used unsupported validation rules: {', '.join(sorted(unknown))}.",
                why_holocube_stopped="Holocube refuses to silently ignore schema rules it cannot enforce.",
                risk_if_ignored="Silently skipping rules creates false confidence.",
                action_required="Restrict the schema to supported Draft 2020-12 keywords or extend the validator.",
            ),
        )


def _validate_node(value: Any, schema: Any, root_schema: dict[str, Any], path: str) -> list[str]:
    _check_supported_keywords(schema)
    if isinstance(schema, bool):
        return [] if schema else [f"{path}: rejected by false schema"]

    errors: list[str] = []

    if "$ref" in schema:
        target = _resolve_ref(schema["$ref"], root_schema)
        errors.extend(_validate_node(value, target, root_schema, path))

    if "const" in schema:
        const_val = schema["const"]
        if type(value) is not type(const_val) or value != const_val:
            errors.append(f"{path}: expected const {const_val!r}, got {value!r}")

    if "enum" in schema:
        matched = any(type(value) is type(item) and value == item for item in schema["enum"])
        if not matched:
            errors.append(f"{path}: value {value!r} not in enum {schema['enum']!r}")

    if "type" in schema:
        t = schema["type"]
        types = t if isinstance(t, list) else [t]
        if not any(_json_type_matches(value, candidate) for candidate in types):
            errors.append(f"{path}: expected type {t!r}, got {type(value).__name__}")
            return errors

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            errors.append(f"{path}: string length {len(value)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errors.append(f"{path}: string length {len(value)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and re.search(schema["pattern"], value) is None:
            errors.append(f"{path}: string {value!r} does not match pattern {schema['pattern']!r}")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: value {value} < minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: value {value} > maximum {schema['maximum']}")

    if isinstance(value, list):
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: array length {len(value)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errors.append(f"{path}: array length {len(value)} > maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            seen_reprs: list[Any] = []
            for item in value:
                if any(type(item) is type(prev) and item == prev for prev in seen_reprs):
                    errors.append(f"{path}: array items must be unique")
                    break
                seen_reprs.append(item)
        if "items" in schema:
            for idx, item in enumerate(value):
                errors.extend(_validate_node(item, schema["items"], root_schema, f"{path}[{idx}]"))

    if isinstance(value, dict):
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            errors.append(f"{path}: object property count {len(value)} < minProperties {schema['minProperties']}")
        if "maxProperties" in schema and len(value) > schema["maxProperties"]:
            errors.append(f"{path}: object property count {len(value)} > maxProperties {schema['maxProperties']}")
        for req_key in schema.get("required", []):
            if req_key not in value:
                errors.append(f"{path}: missing required property {req_key!r}")
        props = schema.get("properties", {})
        addl = schema.get("additionalProperties", True)
        for key, prop_val in value.items():
            if key in props:
                errors.extend(_validate_node(prop_val, props[key], root_schema, f"{path}.{key}"))
            elif addl is False:
                errors.append(f"{path}: unexpected additional property {key!r}")
            elif isinstance(addl, dict):
                errors.extend(_validate_node(prop_val, addl, root_schema, f"{path}.{key}"))

    for sub_schema in schema.get("allOf", []):
        errors.extend(_validate_node(value, sub_schema, root_schema, path))

    if "anyOf" in schema:
        if not any(len(_validate_node(value, sub, root_schema, path)) == 0 for sub in schema["anyOf"]):
            errors.append(f"{path}: failed all branches of anyOf")

    if "oneOf" in schema:
        branch_errors = [_validate_node(value, sub, root_schema, path) for sub in schema["oneOf"]]
        matches = sum(1 for errs in branch_errors if not errs)
        if matches != 1:
            errors.append(f"{path}: expected exactly 1 oneOf branch match, got {matches}")

    if "not" in schema:
        if len(_validate_node(value, schema["not"], root_schema, path)) == 0:
            errors.append(f"{path}: matched forbidden 'not' schema")

    if "if" in schema:
        cond_ok = len(_validate_node(value, schema["if"], root_schema, path)) == 0
        if cond_ok and "then" in schema:
            errors.extend(_validate_node(value, schema["then"], root_schema, path))
        elif not cond_ok and "else" in schema:
            errors.extend(_validate_node(value, schema["else"], root_schema, path))

    return errors


def validate_against_schema(value: Any, schema: dict[str, Any], schema_name: str = "") -> list[str]:
    """Validate value against schema, plus semantic cross-field invariants."""
    errors = _validate_node(value, schema, schema, "$")
    if not errors and schema_name == "handover-envelope" and isinstance(value, dict):
        if value.get("envelope_kind") == "inbound_handover":
            part = value.get("part", 0)
            total = value.get("total_parts", 0)
            if isinstance(part, int) and isinstance(total, int) and part > total:
                errors.append(f"$: part ({part}) cannot exceed total_parts ({total})")
    return errors
