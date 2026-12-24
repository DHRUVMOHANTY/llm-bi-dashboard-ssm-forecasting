"""
Effective-schema resolver (Phase 21, slice 3).

``resolve_effective(base, kind, ops)`` deep-copies the pristine generated schema and
replays the override stack to produce the schema that ships. Pure and deterministic —
no queries, no LLM — so the same (base, ops) always yields the same artifact, and the
generated base is never touched.
"""

from __future__ import annotations

import copy
from typing import Any

from .models import OpKind, OverrideOp


def resolve_effective(base: dict[str, Any], kind: str, ops: list[OverrideOp]) -> dict[str, Any]:
    schema = copy.deepcopy(base)
    for op in ops:
        if op.kind is OpKind.SET_TEXT and op.path is not None:
            schema[op.path] = op.value
        elif op.kind is OpKind.REMOVE_WIDGET and op.target_id:
            schema["widgets"] = [w for w in schema.get("widgets", []) if w.get("id") != op.target_id]
            schema["layouts"] = [l for l in schema.get("layouts", []) if l.get("widgetId") != op.target_id]
        elif op.kind is OpKind.ADD_WIDGET and op.element:
            schema.setdefault("widgets", []).append(op.element)
            ys = [int(l.get("y", 0)) + int(l.get("h", 0)) for l in schema.get("layouts", [])]
            schema.setdefault("layouts", []).append({
                "widgetId": op.element["id"], "x": 0, "y": max(ys) if ys else 0,
                "w": 12, "h": 5, "minW": 4, "minH": 3,
            })
        elif op.kind is OpKind.REMOVE_SLIDE and op.target_id:
            schema["slides"] = [s for s in schema.get("slides", []) if s.get("id") != op.target_id]
            schema["slideCount"] = len(schema["slides"])
    return schema
