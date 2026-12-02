"""Deterministic expansion of high-level sketch primitives (FEAT-106).

``rounded_rectangle`` and ``slot`` expand into exact closed sequences of native
``line`` and ``arc`` entities so every downstream validator, diagnostic,
coordinate solver, and Creo native worker consumes standard entities with zero
topology ambiguity.
"""

from __future__ import annotations

import math
from typing import Any


def expand_rounded_rectangle(entity: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand a rounded_rectangle dict into 8 CCW alternating line/arc entities."""
    name = entity["name"]
    x0, y0 = float(entity["min"][0]), float(entity["min"][1])
    x1, y1 = float(entity["max"][0]), float(entity["max"][1])
    r = float(entity["corner_radius"])
    construction = bool(entity.get("construction", False))

    def _line(idx: int, start: list[float], end: list[float]) -> dict[str, Any]:
        return {
            "type": "line",
            "name": f"{name}_{idx}",
            "start": start,
            "end": end,
            "construction": construction,
        }

    def _arc(idx: int, cx: float, cy: float, start_deg: float, end_deg: float) -> dict[str, Any]:
        return {
            "type": "arc",
            "name": f"{name}_{idx}",
            "center": [cx, cy],
            "radius": r,
            "start_angle": start_deg,
            "end_angle": end_deg,
            "dir": 1,
            "construction": construction,
        }

    return [
        _line(0, [x0 + r, y0], [x1 - r, y0]),
        _arc(1, x1 - r, y0 + r, 270.0, 360.0),
        _line(2, [x1, y0 + r], [x1, y1 - r]),
        _arc(3, x1 - r, y1 - r, 0.0, 90.0),
        _line(4, [x1 - r, y1], [x0 + r, y1]),
        _arc(5, x0 + r, y1 - r, 90.0, 180.0),
        _line(6, [x0, y1 - r], [x0, y0 + r]),
        _arc(7, x0 + r, y0 + r, 180.0, 270.0),
    ]


def expand_slot(entity: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand a capsule/obround slot dict into 4 CCW line/arc entities."""
    name = entity["name"]
    sx, sy = float(entity["start"][0]), float(entity["start"][1])
    ex, ey = float(entity["end"][0]), float(entity["end"][1])
    r = float(entity["radius"])
    construction = bool(entity.get("construction", False))

    dx = ex - sx
    dy = ey - sy
    length = math.hypot(dx, dy)
    if length <= 1e-9:
        raise ValueError("Slot start and end centers must be distinct")
    nx = -dy / length
    ny = dx / length
    theta = math.degrees(math.atan2(dy, dx))

    p0 = [sx - r * nx, sy - r * ny]
    p1 = [ex - r * nx, ey - r * ny]
    p2 = [ex + r * nx, ey + r * ny]
    p3 = [sx + r * nx, sy + r * ny]

    a1_start = (theta - 90.0) % 360.0
    a1_end = (theta + 90.0) % 360.0
    a2_start = (theta + 90.0) % 360.0
    a2_end = (theta + 270.0) % 360.0

    return [
        {
            "type": "line",
            "name": f"{name}_0",
            "start": p0,
            "end": p1,
            "construction": construction,
        },
        {
            "type": "arc",
            "name": f"{name}_1",
            "center": [ex, ey],
            "radius": r,
            "start_angle": a1_start,
            "end_angle": a1_end,
            "dir": 1,
            "construction": construction,
        },
        {
            "type": "line",
            "name": f"{name}_2",
            "start": p2,
            "end": p3,
            "construction": construction,
        },
        {
            "type": "arc",
            "name": f"{name}_3",
            "center": [sx, sy],
            "radius": r,
            "start_angle": a2_start,
            "end_angle": a2_end,
            "dir": 1,
            "construction": construction,
        },
    ]


def expand_entity_list(entities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expand any rounded_rectangle or slot entities in-place into lines and arcs."""
    out: list[dict[str, Any]] = []
    for entity in entities:
        kind = entity.get("type")
        if kind == "rounded_rectangle":
            out.extend(expand_rounded_rectangle(entity))
        elif kind == "slot":
            out.extend(expand_slot(entity))
        else:
            out.append(entity)
    return out


def expand_plan_sketch_primitives(operations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Expand high-level sketch primitives across all sketch/sweep operations."""
    expanded_ops: list[dict[str, Any]] = []
    for op in operations:
        kind = op.get("op")
        if kind in ("sketch", "update_sketch_geometry") and isinstance(op.get("entities"), list):
            if any(
                isinstance(e, dict) and e.get("type") in ("rounded_rectangle", "slot")
                for e in op["entities"]
            ):
                op = {**op, "entities": expand_entity_list(op["entities"])}
        elif kind == "sweep" and isinstance(op.get("profile"), list):
            if any(
                isinstance(e, dict) and e.get("type") in ("rounded_rectangle", "slot")
                for e in op["profile"]
            ):
                op = {**op, "profile": expand_entity_list(op["profile"])}
        expanded_ops.append(op)
    return expanded_ops
