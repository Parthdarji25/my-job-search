"""Turns a Pydantic model into the JSON Schema that providers accept, and reads answers back."""

import json
from functools import lru_cache
from typing import Any

from pydantic import BaseModel

# Providers refuse or ignore these. Pydantic still checks them on the answer.
DROPPED = {
    "title", "default", "examples", "pattern", "format", "minLength", "maxLength", "minimum", "maximum",
    "exclusiveMinimum", "exclusiveMaximum", "multipleOf", "minItems", "maxItems", "uniqueItems",
}  # fmt: skip


@lru_cache(maxsize=64)
def json_shape(model: type[BaseModel]) -> dict[str, Any]:
    """The strict form: every field required, nothing extra allowed. Optional fields must be written as `X | None`."""
    shape: dict[str, Any] = _strict(model.model_json_schema())
    return shape


def _strict(node: Any) -> Any:
    if isinstance(node, list):
        return [_strict(item) for item in node]
    if not isinstance(node, dict):
        return node
    if "const" in node:
        return {"type": "string", "enum": [node["const"]]}
    if len(node.get("allOf", [])) == 1:
        return _strict({**node["allOf"][0], **{key: value for key, value in node.items() if key != "allOf"}})
    found: dict[str, Any] = {}
    for key, value in node.items():
        if key in {"properties", "$defs"}:
            # These keys hold names, so a field called "title" must stay.
            found[key] = {name: _strict(child) for name, child in value.items()}
        elif key not in DROPPED:
            found[key] = _strict(value)
    if node.get("type") == "object":
        if "properties" not in node:
            raise TypeError("answers need named fields, not a free dictionary")
        found["required"] = list(node["properties"])
        found["additionalProperties"] = False
    return found


def read_json(text: str) -> str:
    """The JSON object inside an answer. Models without a JSON mode like to add a code fence or a sentence."""
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


def shape_size(shape: dict[str, Any]) -> str:
    """The schema as text, to count its tokens."""
    return json.dumps(shape, separators=(",", ":"), ensure_ascii=False)
