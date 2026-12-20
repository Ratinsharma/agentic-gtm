"""A small JSON Schema subset checker for the run-trace document.

It implements the keywords the trace schema uses: type (including a list of
types), required, properties, additionalProperties, items, enum, const-free
oneOf, $ref into $defs, minLength, maxLength, minItems, maxItems, minimum,
and maximum. It is not a general validator.
"""

from __future__ import annotations

from typing import Any


class SchemaError(ValueError):
    """``instance`` does not satisfy ``schema``."""


def validate(instance: Any, schema: dict[str, Any]) -> None:
    defs = schema.get("$defs", {})
    if not isinstance(defs, dict):
        raise SchemaError("$defs must be an object")
    _validate(instance, schema, defs, "$")


def _validate(instance: Any, schema: dict[str, Any], defs: dict[str, Any], path: str) -> None:
    if "$ref" in schema:
        ref = schema["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            raise SchemaError(f"{path} has an unsupported $ref")
        name = ref.rsplit("/", 1)[-1]
        if name not in defs:
            raise SchemaError(f"{path} $ref {ref} is missing")
        target = defs[name]
        if not isinstance(target, dict):
            raise SchemaError(f"{path} $ref target is not an object")
        _validate(instance, target, defs, path)
        return

    if "oneOf" in schema:
        options = schema["oneOf"]
        if not isinstance(options, list) or not options:
            raise SchemaError(f"{path} oneOf must be a non-empty list")
        errors: list[str] = []
        for option in options:
            if not isinstance(option, dict):
                errors.append("option is not an object")
                continue
            try:
                _validate(instance, option, defs, path)
            except SchemaError as exc:
                errors.append(str(exc))
                continue
            return
        raise SchemaError(f"{path} matched no oneOf: {errors}")

    expected = schema.get("type")
    if expected is not None and not _type_ok(instance, expected):
        raise SchemaError(f"{path} has type {type(instance).__name__}, schema wants {expected}")

    if "enum" in schema and instance not in schema["enum"]:
        raise SchemaError(f"{path} value {instance!r} is not in the enum")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            raise SchemaError(f"{path} is shorter than minLength")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            raise SchemaError(f"{path} is longer than maxLength")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            raise SchemaError(f"{path} is below minimum")
        if "maximum" in schema and instance > schema["maximum"]:
            raise SchemaError(f"{path} is above maximum")

    if isinstance(instance, dict) and _object_schema(schema):
        _check_object(instance, schema, defs, path)

    if isinstance(instance, list) and _array_schema(schema):
        _check_array(instance, schema, defs, path)


def _object_schema(schema: dict[str, Any]) -> bool:
    return (
        schema.get("type") == "object"
        or "properties" in schema
        or "required" in schema
        or "additionalProperties" in schema
    )


def _array_schema(schema: dict[str, Any]) -> bool:
    return schema.get("type") == "array" or "items" in schema or "minItems" in schema


def _check_object(
    instance: dict[str, Any], schema: dict[str, Any], defs: dict[str, Any], path: str
) -> None:
    required = schema.get("required", [])
    if not isinstance(required, list):
        raise SchemaError(f"{path} required must be a list")
    for key in required:
        if key not in instance:
            raise SchemaError(f"{path}.{key} is required")
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise SchemaError(f"{path} properties must be an object")
    additional = schema.get("additionalProperties", True)
    for key, value in instance.items():
        if key in properties:
            prop_schema = properties[key]
            if not isinstance(prop_schema, dict):
                raise SchemaError(f"{path}.{key} schema is not an object")
            _validate(value, prop_schema, defs, f"{path}.{key}")
            continue
        if additional is False:
            raise SchemaError(f"{path}.{key} is not allowed")
        if isinstance(additional, dict):
            _validate(value, additional, defs, f"{path}.{key}")


def _check_array(
    instance: list[Any], schema: dict[str, Any], defs: dict[str, Any], path: str
) -> None:
    if "minItems" in schema and len(instance) < schema["minItems"]:
        raise SchemaError(f"{path} is shorter than minItems")
    if "maxItems" in schema and len(instance) > schema["maxItems"]:
        raise SchemaError(f"{path} is longer than maxItems")
    items = schema.get("items")
    if items is None:
        return
    if not isinstance(items, dict):
        raise SchemaError(f"{path} items schema is not an object")
    for index, value in enumerate(instance):
        _validate(value, items, defs, f"{path}[{index}]")


def _type_ok(instance: Any, expected: Any) -> bool:
    if isinstance(expected, list):
        return any(_type_ok(instance, item) for item in expected)
    if expected == "object":
        return isinstance(instance, dict)
    if expected == "array":
        return isinstance(instance, list)
    if expected == "string":
        return isinstance(instance, str)
    if expected == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if expected == "number":
        return (isinstance(instance, (int, float)) and not isinstance(instance, bool))
    if expected == "boolean":
        return isinstance(instance, bool)
    if expected == "null":
        return instance is None
    raise SchemaError(f"unsupported schema type {expected!r}")
