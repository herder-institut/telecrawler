from typing import Any
import base64
import json
import math

from collections.abc import Mapping
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Any

def to_json_safe(
    value: Any,
    active_ids: set[int] | None = None,
    )-> Any:
    """Convert a value recursively into JSON-compatible data.

    Telethon objects are converted through their ``to_dict()`` method.
    Unknown objects are represented by their type and textual representation.
    Circular references are detected and marked.
    """

    if active_ids is None:
        active_ids = set()

    if value is None or isinstance(value, (str, bool, int)):
        return value

    if isinstance(value, float):
        if math.isfinite(value):
            return value

        return {
            "__type__": "float",
            "value": str(value),
        }

    # Dates
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    # Enums
    if isinstance(value, Enum):
        return to_json_safe(value.value, active_ids)

    # Paths
    if isinstance(value, Path):
        return str(value)

    # Binarys
    if isinstance(value, bytes):
        return {
            "__type__": "bytes",
            "base64": base64.b64encode(value).decode("ascii"),
        }

    object_id = id(value)

    if object_id in active_ids:
        return {
            "__type__": type(value).__name__,
            "__circular_reference__": True,
        }

    active_ids.add(object_id)

    try:
        to_dict_method = getattr(value, "to_dict", None)

        if callable(to_dict_method):
            try:
                converted = to_dict_method()
                return to_json_safe(converted, active_ids)
            except Exception as exc:
                return {
                    "__type__": type(value).__name__,
                    "__conversion_error__": str(exc),
                    "repr": repr(value),
                }

        if isinstance(value, Mapping):
            return {
                str(key): to_json_safe(item, active_ids)
                for key, item in value.items()
            }

        if isinstance(value, (list, tuple, set, frozenset)):
            return [
                to_json_safe(item, active_ids)
                for item in value
            ]

        return {
            "__type__": type(value).__name__,
            "repr": repr(value),
        }

    finally:
        active_ids.discard(object_id)

def validate_json_data(value: Any, context: str = "data") -> None:
    """Validate that a value can be encoded as standards-compliant JSON."""

    try:
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise TypeError(
            f"{context} is not JSON serializable: {exc}"
        ) from exc


