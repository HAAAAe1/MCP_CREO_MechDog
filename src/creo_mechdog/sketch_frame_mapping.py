"""Feedback 2026-12-04 7.5: map a cross-software sketch view onto MCP planes.

MCP's named sketch planes publish their own frame (verified live and in the
sketch receipts): ``XY`` has ``u=+X, v=+Y, normal=+Z``; ``XZ`` has
``u=+X, v=+Z, normal=-Y``; ``YZ`` has ``u=+Y, v=+Z, normal=+X``.

A cross-software text (for example the 0.58.0 monitor-stand TXT) describes
sketches on SolidWorks' Top/Front/Right planes in that tool's axes. The
0.58.0 run lost time on exactly this: its Top sketches have ``v_txt = -Z``
while MCP ``XZ`` has ``v = +Z``, so every profile needed ``v_mcp = -v_txt``
before it could be submitted, and a positive TXT extrusion along +Y is
negative on the MCP plane whose normal is -Y.

This module performs that conversion explicitly. Each view carries the plane,
the per-coordinate sign, the normal relation that decides the extrusion
direction and a ``verified`` flag: only ``top`` was exercised on Creo 10 in
the 0.58.0 run; ``front`` and ``right`` follow the source tool's axis
definition and are marked unverified rather than presented as measured.
"""

from __future__ import annotations

from typing import Any

Point2 = tuple[float, float]

#: The MCP named planes and the frame each one really publishes.
MCP_PLANES: dict[str, dict[str, Any]] = {
    "XY": {"u": ("x", 1), "v": ("y", 1), "normal": (0.0, 0.0, 1.0)},
    "XZ": {"u": ("x", 1), "v": ("z", 1), "normal": (0.0, -1.0, 0.0)},
    "YZ": {"u": ("y", 1), "v": ("z", 1), "normal": (1.0, 0.0, 0.0)},
}

#: One entry per cross-software view. ``u_sign``/``v_sign`` convert the source
#: sketch coordinate into the MCP one: ``u_mcp = u_sign * u_txt``,
#: ``v_mcp = v_sign * v_txt``. ``txt_normal`` is the source tool's positive
#: sketch normal, so a positive source extrusion is MCP-positive only when the
#: source and MCP normals point the same way.
VIEWS: dict[str, dict[str, Any]] = {
    "top": {
        "mcp_plane": "XZ",
        "u_sign": 1.0,
        "v_sign": -1.0,
        "txt_normal": (0.0, 1.0, 0.0),
        "verified": "Creo 10, 0.58.0 run (P13-P17 v_mcp = -v_txt)",
    },
    "front": {
        "mcp_plane": "XY",
        "u_sign": 1.0,
        "v_sign": 1.0,
        "txt_normal": (0.0, 0.0, 1.0),
        "verified": None,
    },
    "right": {
        "mcp_plane": "YZ",
        "u_sign": -1.0,
        "v_sign": 1.0,
        "txt_normal": (1.0, 0.0, 0.0),
        "verified": None,
    },
}


def view_names() -> tuple[str, ...]:
    return tuple(VIEWS)


def describe(view: str) -> dict[str, Any]:
    """The full conversion record for one view, including its verification state."""
    entry = _entry(view)
    plane = MCP_PLANES[entry["mcp_plane"]]
    agrees = _normals_agree(plane, entry)
    return {
        "view": view,
        "mcp_plane": entry["mcp_plane"],
        "u_axis": _axis_vector(plane["u"]),
        "v_axis": _axis_vector(plane["v"]),
        "normal": list(plane["normal"]),
        "txt_normal": list(entry["txt_normal"]),
        "point_mapping": {
            "u_mcp": _mapping_text(plane["u"][0], entry["u_sign"]),
            "v_mcp": _mapping_text(plane["v"][0], entry["v_sign"]),
        },
        "extrude": {
            "positive_txt_is_mcp": "positive" if agrees else "negative",
            "rule": "MCP positive grows along the MCP plane normal; when the source "
            "positive normal points the opposite way, a positive source extrusion is "
            "direction='negative'",
        },
        "verified": entry["verified"],
        "note": (
            "Only 'top' was exercised live in the 0.58.0 run; 'front' and 'right' "
            "follow the documented source axes and are not live-verified."
            if entry["verified"] is None
            else None
        ),
    }


def map_point(view: str, point: list[float] | tuple[float, float]) -> list[float]:
    """Map one source ``[u_txt, v_txt]`` sketched point into MCP u/v."""
    entry = _entry(view)
    if (
        not isinstance(point, (list, tuple))
        or len(point) != 2
        or any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in point)
    ):
        raise ValueError("point must be a [u, v] pair of finite numbers")
    return [float(point[0]) * entry["u_sign"], float(point[1]) * entry["v_sign"]]


def extrude_direction(view: str, positive_txt: bool = True) -> str:
    """MCP ``direction`` for a source extrusion along its positive sketch normal."""
    if not isinstance(positive_txt, bool):
        raise ValueError("positive_txt must be a boolean")
    entry = _entry(view)
    agrees = _normals_agree(MCP_PLANES[entry["mcp_plane"]], entry)
    return "positive" if agrees == positive_txt else "negative"


def _entry(view: str) -> dict[str, Any]:
    if not isinstance(view, str):
        raise ValueError("view must be a string")
    key = view.strip().lower()
    if key not in VIEWS:
        raise ValueError(f"Unknown sketch view {view!r}; supported views are {', '.join(VIEWS)}")
    return VIEWS[key]


def _axis_vector(axis: tuple[str, int]) -> list[float]:
    indexes = {"x": 0, "y": 1, "z": 2}
    vector = [0.0, 0.0, 0.0]
    vector[indexes[axis[0]]] = float(axis[1])
    return vector


def _mapping_text(axis: str, sign: float) -> str:
    return f"{'+' if sign > 0 else '-'}{axis}_txt"


def _normals_agree(plane: dict[str, Any], entry: dict[str, Any]) -> bool:
    return sum(a * b for a, b in zip(plane["normal"], entry["txt_normal"])) > 0


def main(argv: list[str] | None = None) -> int:
    """CLI: ``python -m creo_mechdog.sketch_frame_mapping [view]``."""
    import json
    import sys

    arguments = sys.argv[1:] if argv is None else argv
    views = [arguments[0]] if arguments else list(VIEWS)
    for view in views:
        print(json.dumps(describe(view), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
