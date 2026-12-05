"""BUG-241: submission-time co-circular normalization for sketch arcs.

``snap_endpoints`` closes endpoint *pairs*; it never puts two arcs that are
meant to describe one circle onto that circle. A text-driven profile rounds
every coordinate to a few decimals, so two arcs of the same circle can arrive
with centres and radii that differ by a fraction of a micrometre, and the
solver then reports a deviation nobody can explain from the request.

This module unifies such a cluster onto one circle *before* submission and
publishes the real move:

* two arcs join a cluster only when their centres and radii agree inside the
  caller's bound **and** their endpoints are adjacent inside the same bound, so
  two unrelated arcs on similar circles are never touched;
* the circle that minimizes the largest endpoint move is chosen among the
  members' own circles - no fitted circle is invented;
* every rewritten arc keeps its direction, and a cluster is refused when the
  projection would collapse the arc, flip its sweep or change its length by
  more than twice the bound;
* nothing moves unless the caller asked for snapping; ``plan`` is the report
  the eligibility receipt carries.
"""

from __future__ import annotations

import copy
import math
from typing import Any

Point = tuple[float, float]

#: Why a cluster of near-co-circular arcs was left alone.
REFUSAL_MOVE_EXCEEDED = "cocircular_move_exceeded"
REFUSAL_DEGENERATE = "cocircular_degenerate_after_projection"
REFUSAL_SWEEP_CHANGED = "cocircular_sweep_change_exceeded"

SAMPLE_LIMIT = 20
#: The arc length may change by at most this multiple of the bound: each
#: endpoint moves by less than the bound, so twice the bound is the largest
#: length change a legitimate projection can produce.
SWEEP_CHANGE_FACTOR = 2.0


def arc_geometry(entity: dict[str, Any]) -> dict[str, Any] | None:
    """Actual centre, radius, angles and endpoints of one arc entity.

    Both the normalized payload (``start_angle``/``end_angle``) and the raw
    endpoint form (``start``/``end`` around ``center``) are accepted, so the
    plan can be computed on what the caller wrote as well as on what will be
    submitted.
    """
    if not isinstance(entity, dict) or entity.get("type") != "arc":
        return None
    try:
        center = (float(entity["center"][0]), float(entity["center"][1]))
        radius = float(entity["radius"])
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    direction = entity.get("dir", 1)
    if type(direction) is not int or direction not in (-1, 1):
        return None
    start_deg = entity.get("start_angle")
    end_deg = entity.get("end_angle")
    if start_deg is None or end_deg is None:
        raw_start, raw_end = entity.get("start"), entity.get("end")
        if raw_start is None or raw_end is None:
            if entity.get("sweep_deg") is None or start_deg is None:
                return None
            end_deg = float(start_deg) + float(entity["sweep_deg"])
        else:
            try:
                start_deg = _angle_deg((float(raw_start[0]), float(raw_start[1])), center)
                end_deg = _angle_deg((float(raw_end[0]), float(raw_end[1])), center)
            except (IndexError, TypeError, ValueError):
                return None
    try:
        start_deg = float(start_deg)
        end_deg = float(end_deg)
    except (TypeError, ValueError):
        return None
    if not (
        math.isfinite(radius)
        and radius > 0.0
        and math.isfinite(start_deg)
        and math.isfinite(end_deg)
        and all(math.isfinite(value) for value in center)
    ):
        return None
    start = (
        center[0] + radius * math.cos(math.radians(start_deg)),
        center[1] + radius * math.sin(math.radians(start_deg)),
    )
    end = (
        center[0] + radius * math.cos(math.radians(end_deg)),
        center[1] + radius * math.sin(math.radians(end_deg)),
    )
    return {
        "name": str(entity.get("name")),
        "center": center,
        "radius": radius,
        "start_deg": start_deg,
        "end_deg": end_deg,
        "dir": direction,
        "start": start,
        "end": end,
        "sweep_deg": sweep_degrees(start_deg, end_deg, direction),
    }


def sweep_degrees(start_deg: float, end_deg: float, direction: int) -> float:
    """Signed sweep in degrees: positive counterclockwise, negative clockwise."""
    magnitude = (end_deg - start_deg) % 360.0 if direction > 0 else (start_deg - end_deg) % 360.0
    return direction * magnitude


def _project(point: Point, center: Point, radius: float) -> Point:
    dx = point[0] - center[0]
    dy = point[1] - center[1]
    distance = math.hypot(dx, dy)
    if distance <= 1e-12:
        raise ValueError("point coincides with the circle centre")
    return (center[0] + radius * dx / distance, center[1] + radius * dy / distance)


def _angle_deg(point: Point, center: Point) -> float:
    return math.degrees(math.atan2(point[1] - center[1], point[0] - center[0])) % 360.0


def _projection(arc: dict[str, Any], center: Point, radius: float) -> dict[str, Any] | None:
    """Where one arc would land on a candidate circle, or None when unusable."""
    try:
        start = _project(arc["start"], center, radius)
        end = _project(arc["end"], center, radius)
    except ValueError:
        return None
    if math.dist(start, end) <= 1e-9:
        return None
    start_deg = _angle_deg(start, center)
    end_deg = _angle_deg(end, center)
    new_sweep = sweep_degrees(start_deg, end_deg, arc["dir"])
    if abs(new_sweep) <= 1e-9 or abs(new_sweep) >= 360.0 - 1e-9:
        return None
    length_change = radius * abs(math.radians(new_sweep) - math.radians(arc["sweep_deg"]))
    return {
        "start": start,
        "end": end,
        "start_deg": start_deg,
        "end_deg": end_deg,
        "sweep_deg": new_sweep,
        "start_move_mm": math.dist(arc["start"], start),
        "end_move_mm": math.dist(arc["end"], end),
        "center_move_mm": math.dist(arc["center"], center),
        "radius_move_mm": abs(arc["radius"] - radius),
        "length_change_mm": length_change,
    }


def _clusters(arcs: list[dict[str, Any]], bound: float) -> list[list[int]]:
    """Group arcs that describe one circle and touch each other."""
    parent = list(range(len(arcs)))

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: int, right: int) -> None:
        left_root, right_root = find(left), find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for first in range(len(arcs)):
        for second in range(first + 1, len(arcs)):
            left, right = arcs[first], arcs[second]
            if math.dist(left["center"], right["center"]) > bound:
                continue
            if abs(left["radius"] - right["radius"]) > bound:
                continue
            closest = min(
                math.dist(a, b)
                for a in (left["start"], left["end"])
                for b in (right["start"], right["end"])
            )
            if closest > bound:
                continue
            union(first, second)
    groups: dict[int, list[int]] = {}
    for index in range(len(arcs)):
        groups.setdefault(find(index), []).append(index)
    return [sorted(members) for members in groups.values() if len(members) > 1]


def _cluster_plan(arcs: list[dict[str, Any]], members: list[int], bound: float) -> dict[str, Any]:
    """The cheapest unifying circle for one cluster, or the refusal reason."""
    best: dict[str, Any] | None = None
    largest_seen = 0.0
    for candidate in members:
        center = arcs[candidate]["center"]
        radius = arcs[candidate]["radius"]
        projections: list[dict[str, Any]] = []
        for member in members:
            projection = _projection(arcs[member], center, radius)
            if projection is None:
                projections = []
                break
            projections.append(projection)
        if not projections:
            continue
        largest = max(
            max(projection["start_move_mm"], projection["end_move_mm"])
            for projection in projections
        )
        largest_seen = max(largest_seen, largest)
        if best is None or largest < best["max_move_mm"]:
            best = {
                "source": arcs[candidate]["name"],
                "center": [center[0], center[1]],
                "radius": radius,
                "max_move_mm": largest,
                "projections": projections,
            }
    names = [arcs[member]["name"] for member in members]
    if best is None:
        return {"members": names, "applied": False, "reason": REFUSAL_DEGENERATE}
    if best["max_move_mm"] > bound:
        return {
            "members": names,
            "applied": False,
            "reason": REFUSAL_MOVE_EXCEEDED,
            "max_move_mm": best["max_move_mm"],
        }
    if any(
        projection["length_change_mm"] > SWEEP_CHANGE_FACTOR * bound
        for projection in best["projections"]
    ):
        return {
            "members": names,
            "applied": False,
            "reason": REFUSAL_SWEEP_CHANGED,
            "max_move_mm": best["max_move_mm"],
        }
    return {
        "members": names,
        "applied": True,
        "reason": None,
        "source": best["source"],
        "center": best["center"],
        "radius": best["radius"],
        "max_move_mm": best["max_move_mm"],
        "member_indexes": members,
        "projections": best["projections"],
    }


def plan(entities: list[dict[str, Any]], bound: float) -> dict[str, Any]:
    """Report what co-circular unification would do; never moves geometry."""
    if not math.isfinite(bound) or bound <= 0.0:
        raise ValueError("co-circular bound must be a finite number greater than 0")
    arcs = [geometry for geometry in map(arc_geometry, entities) if geometry is not None]
    clusters = [_cluster_plan(arcs, members, bound) for members in _clusters(arcs, bound)]
    applicable = [cluster for cluster in clusters if cluster["applied"]]
    moves = [cluster["max_move_mm"] for cluster in applicable]
    return {
        "bound_mm": bound,
        "arc_count": len(arcs),
        "applied": False,
        "cluster_count": len(clusters),
        "applicable_clusters": len(applicable),
        "refused_clusters": len(clusters) - len(applicable),
        "max_move_mm": max(moves) if moves else 0.0,
        "clusters": [
            {
                "members": cluster["members"],
                "applicable": cluster["applied"],
                "reason": cluster["reason"],
                "source": cluster.get("source"),
                "max_move_mm": cluster.get("max_move_mm"),
            }
            for cluster in clusters[:SAMPLE_LIMIT]
        ],
    }


def apply(
    entities: list[dict[str, Any]], bound: float
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Rewrite every applicable cluster onto one circle inside ``bound``."""
    if not math.isfinite(bound) or bound <= 0.0:
        raise ValueError("co-circular bound must be a finite number greater than 0")
    arcs = [geometry for geometry in map(arc_geometry, entities) if geometry is not None]
    result = copy.deepcopy(entities)
    by_name = {
        str(entity.get("name")): entity
        for entity in result
        if isinstance(entity, dict) and entity.get("type") == "arc"
    }
    applied: list[dict[str, Any]] = []
    refused: list[dict[str, Any]] = []
    for members in _clusters(arcs, bound):
        cluster = _cluster_plan(arcs, members, bound)
        if not cluster["applied"]:
            refused.append(
                {
                    "members": cluster["members"],
                    "reason": cluster["reason"],
                    "max_move_mm": cluster.get("max_move_mm"),
                }
            )
            continue
        per_arc: list[dict[str, Any]] = []
        for member, projection in zip(cluster["member_indexes"], cluster["projections"]):
            name = arcs[member]["name"]
            entity = by_name.get(name)
            if entity is None:
                refused.append(
                    {
                        "members": cluster["members"],
                        "reason": REFUSAL_DEGENERATE,
                        "max_move_mm": None,
                    }
                )
                per_arc = []
                break
            _write(entity, cluster["center"], cluster["radius"], projection, arcs[member]["dir"])
            per_arc.append(
                {
                    "entity": name,
                    "center_move_mm": projection["center_move_mm"],
                    "radius_move_mm": projection["radius_move_mm"],
                    "endpoint_move_mm": max(projection["start_move_mm"], projection["end_move_mm"]),
                    "length_change_mm": projection["length_change_mm"],
                }
            )
        if per_arc:
            applied.append(
                {
                    "members": cluster["members"],
                    "source": cluster["source"],
                    "center": cluster["center"],
                    "radius": cluster["radius"],
                    "max_move_mm": cluster["max_move_mm"],
                    "arcs": per_arc,
                }
            )
    moves = [cluster["max_move_mm"] for cluster in applied]
    receipt = {
        "bound_mm": bound,
        "applied": bool(applied),
        "applied_cluster_count": len(applied),
        "refused_cluster_count": len(refused),
        "max_move_mm": max(moves) if moves else 0.0,
        "clusters": applied[:SAMPLE_LIMIT],
        "refused": refused[:SAMPLE_LIMIT],
    }
    return result, receipt


def _write(
    entity: dict[str, Any],
    center: list[float],
    radius: float,
    projection: dict[str, Any],
    direction: int,
) -> None:
    """Move one arc entity onto the shared circle, keeping its direction."""
    entity["center"] = [float(center[0]), float(center[1])]
    entity["radius"] = float(radius)
    entity["start_angle"] = projection["start_deg"]
    entity["dir"] = direction
    if entity.get("end_angle") is None and entity.get("sweep_deg") is not None:
        entity["sweep_deg"] = projection["sweep_deg"]
    else:
        entity["end_angle"] = projection["end_deg"]
