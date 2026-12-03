"""Measure intersections of supplied model-space polylines, preserving their request order."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import chain, pairwise

Point = tuple[float, float, float]
Polyline = Sequence[Point]
GridPoint = tuple[int, int, int]
MAX_SEGMENT_PAIRS = 65_536


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _subtract(a, b):
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]


def _cross(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


@dataclass(frozen=True)
class _Segment:
    start: GridPoint
    delta: GridPoint
    squared_length: int
    offset_mm: float
    length_mm: float


def _grid_number(value, scale):
    numerator, denominator = value.as_integer_ratio()
    return numerator * (scale // denominator)


def _length_mm(vector, denominator):
    try:
        length = math.hypot(*(x / denominator for x in vector))
    except OverflowError as exc:
        raise ValueError("mesh distance is outside the finite mm range") from exc
    if not math.isfinite(length):
        raise ValueError("mesh distance is outside the finite mm range")
    return length


def _segments(points, scale):
    segments = []
    length = 0.0
    if points is None or len(points) < 2 or points[0] == points[-1]:
        return segments
    for start, end in pairwise(points):
        start_grid = tuple(_grid_number(x, scale) for x in start)
        end_grid = tuple(_grid_number(x, scale) for x in end)
        delta = _subtract(end_grid, start_grid)
        squared_length = _dot(delta, delta)
        if squared_length == 0:
            continue
        step = _length_mm(delta, scale)
        segments.append(_Segment(start_grid, delta, squared_length, length, step))
        length += step
    if not math.isfinite(length):
        raise ValueError("polyline length is outside the finite mm range")
    return segments


def _clamp(numerator, denominator):
    if numerator <= 0:
        return 0, 1
    if numerator >= denominator:
        return 1, 1
    return numerator, denominator


def _closest(section, guide):
    """Ericson's constrained segment minimum, as in native/loft_precheck.h.

    Binary float coordinates share an exact power-of-two grid. Integer numerators
    distinguish zero from a positive skew gap even when both output points round
    to the same XYZ. Keeping rational parameters also preserves shared vertices.
    """
    offset = _subtract(section.start, guide.start)
    a, c = section.squared_length, guide.squared_length
    b = _dot(section.delta, guide.delta)
    d, e = _dot(section.delta, offset), _dot(guide.delta, offset)
    determinant = a * c - b * b
    sn, sd = _clamp(b * e - c * d, determinant) if determinant else (0, 1)
    projected = b * sn + e * sd
    tn, td = _clamp(projected, c * sd)
    if projected < 0 or projected > c * sd:
        sn, sd = _clamp(b * tn - d, a)
    denominator = sd * td
    gap = tuple(
        offset[k] * denominator + section.delta[k] * sn * td - guide.delta[k] * tn * sd
        for k in range(3)
    )
    return (sn, sd), (tn, td), gap, denominator, determinant == 0


def _station(segment_index, parameter):
    # A vertex has the same even key in both adjoining segments. Interior keys
    # are odd; two nonparallel straight segments can meet only once.
    n, d = parameter
    if n == 0:
        return 2 * segment_index
    return 2 * segment_index + (2 if n == d else 1)


def _grazes_vertex(segments, station, other_delta):
    vertex = station // 2
    if station % 2 or vertex == 0 or vertex == len(segments):
        return False
    # At a kink, both arms on the same side of the other segment only touch it.
    incoming = _cross(segments[vertex - 1].delta, other_delta)
    outgoing = _cross(segments[vertex].delta, other_delta)
    return _dot(incoming, outgoing) <= 0


def _overlaps(section, guide):
    """For collinear segments, compare the projected intervals on the section."""
    start = _dot(_subtract(guide.start, section.start), section.delta)
    end = start + _dot(guide.delta, section.delta)
    return max(0, min(start, end)) < min(section.squared_length, max(start, end))


def _vertex_issue(section, st, guide, gt, segment, other):
    sv, gv = st // 2, gt // 2
    if not (st % 2 or gt % 2) and 0 < sv < len(section) and 0 < gv < len(guide):
        # An incoming segment points towards the vertex. Its outward ray points back.
        a = tuple(-x for x in section[sv - 1].delta)
        b = section[sv].delta
        c = tuple(-x for x in guide[gv - 1].delta)
        d = guide[gv].delta
        normal = _cross(a, b)
        if any(normal) and any(_cross(c, d)):
            if _dot(normal, c) or _dot(normal, d):
                return "noncoplanar_vertex_contact"
            axis = max(range(3), key=lambda i: abs(normal[i]))

            def in_section_sector(ray):
                # The sector from a to b about their cross product is less than 180 degrees.
                return (
                    _cross(a, ray)[axis] * normal[axis] > 0
                    and _cross(ray, b)[axis] * normal[axis] > 0
                )

            if any(not any(_cross(x, y)) and _dot(x, y) > 0 for x in (a, b) for y in (c, d)):
                return "collinear_contact"
            return None if in_section_sector(c) != in_section_sector(d) else "vertex_tangency"
    if _grazes_vertex(section, st, other.delta) or _grazes_vertex(guide, gt, segment.delta):
        return "vertex_tangency"
    return None


def _point(segment, parameter, scale):
    n, d = parameter
    return [
        (start * d + delta * n) / (d * scale) for start, delta in zip(segment.start, segment.delta)
    ]


def _parameter(segments, index, parameter):
    n, d = parameter
    segment = segments[index]
    length = segments[-1].offset_mm + segments[-1].length_mm
    return (segment.offset_mm + segment.length_mm * (n / d)) / length


def _vertex_near_segment(vertex, segment, squared_tolerance):
    offset = _subtract(vertex, segment.start)
    numerator, denominator = squared_tolerance
    projection = _dot(offset, segment.delta)
    if projection >= segment.squared_length:
        offset = _subtract(offset, segment.delta)
    elif projection > 0:
        return (
            _dot(offset, offset) * segment.squared_length - projection**2
        ) * denominator <= numerator * segment.squared_length
    return _dot(offset, offset) * denominator <= numerator


def _has_separate_near_contact(near, exact, section, guide, squared_tolerance):
    # Parameter pairs within tolerance form a convex region in each segment pair.
    # Two regions connect only when their common parameter boundary is also near.
    pending = list(exact)
    remaining = near - exact
    while pending and remaining:
        s, g = pending.pop()
        for i, j in ((s - 1, g), (s + 1, g), (s, g - 1), (s, g + 1)):
            if (i, j) not in remaining:
                continue
            if i != s:
                vertex, opposite = section[max(i, s)].start, guide[g]
            else:
                vertex, opposite = guide[max(j, g)].start, section[s]
            if _vertex_near_segment(vertex, opposite, squared_tolerance):
                remaining.remove((i, j))
                pending.append((i, j))
    return bool(remaining)


def _empty_pair(section_index, guide_index):
    return {
        "section_index": section_index,
        "guide_index": guide_index,
        "kind": "unavailable",
        "crossings": None,
        "minimum_distance_mm": None,
        "section_point_mm": None,
        "guide_point_mm": None,
        "section_t": None,
        "guide_t": None,
    }


def _measure_pair(section, guide, squared_tolerance, scale, result):
    near = set()
    exact = set()
    crossings = set()
    ambiguity = None
    best_n, best_d = None, 1
    tolerance_n, tolerance_d = squared_tolerance
    for s, segment in enumerate(section):
        for g, other in enumerate(guide):
            sp, gp, gap, denominator, parallel = _closest(segment, other)
            squared_gap = _dot(gap, gap)
            if best_n is None or squared_gap * best_d**2 < best_n * denominator**2:
                best_n, best_d = squared_gap, denominator
                nearest = (s, g, sp, gp, gap)
            if squared_gap * tolerance_d > tolerance_n * denominator**2:
                continue
            near.add((s, g))
            if squared_gap:
                continue
            st, gt = _station(s, sp), _station(g, gp)
            exact.add((s, g))
            if parallel and _overlaps(segment, other):
                ambiguity = "collinear_contact"
            else:
                issue = _vertex_issue(section, st, guide, gt, segment, other)
                if issue:
                    ambiguity = ambiguity or issue
                else:
                    crossings.add((st, gt))
    s, g, sp, gp, gap = nearest
    result.update(
        minimum_distance_mm=_length_mm(gap, best_d * scale),
        section_point_mm=_point(section[s], sp, scale),
        guide_point_mm=_point(guide[g], gp, scale),
        section_t=_parameter(section, s, sp),
        guide_t=_parameter(guide, g, gp),
    )
    if not ambiguity and _has_separate_near_contact(near, exact, section, guide, squared_tolerance):
        ambiguity = "within_tolerance_only"
    count = len(crossings)
    if ambiguity and count >= 2:
        result.update(kind="multi_crossing", crossings_at_least=count, reason=ambiguity)
    elif ambiguity:
        result.update(kind="ambiguous", reason=ambiguity)
    else:
        result.update(kind=("missed", "single", "multi_crossing")[min(count, 2)], crossings=count)


def _guide_order(guide_index, pairs):
    order = {"guide_index": guide_index, "direction": "unavailable", "section_order": []}
    if not pairs or any(p["kind"] != "single" for p in pairs):
        return order
    positions = [p["guide_t"] for p in pairs]
    sequence = sorted(range(len(positions)), key=positions.__getitem__)
    if len(set(positions)) != len(positions):
        order["direction"] = "unknown"
        return order
    order["section_order"] = sequence
    if len(positions) == 1:
        order["direction"] = "single"
    elif sequence == list(range(len(positions))):
        order["direction"] = "forward"
    elif sequence == list(reversed(range(len(positions)))):
        order["direction"] = "reverse"
    else:
        order["direction"] = "mixed"
    return order


def measure_loft_mesh(
    sections: Sequence[Polyline | None], guides: Sequence[Polyline | None], tolerance_mm: float
) -> dict:
    """Classify supplied open polylines; None preserves an unmeasured request position.

    Parameters in the report are normalized polyline arc lengths. Every pair is
    measured or marked unavailable, including when the global segment budget is exceeded.
    """
    if (
        type(tolerance_mm) not in (float, int)
        or not math.isfinite(tolerance_mm)
        or tolerance_mm <= 0
    ):
        raise ValueError("tolerance_mm must be finite and strictly positive")
    if len(sections) > 32 or len(guides) > 8:
        raise ValueError("mesh accepts at most 32 sections and 8 guides")
    counts = [
        sum(max(0, len(line) - 1) for line in lines if line is not None)
        for lines in (sections, guides)
    ]
    work = counts[0] * counts[1]
    pairs = [_empty_pair(s, g) for g in range(len(guides)) for s in range(len(sections))]
    report = {
        "status": "incomplete",
        "pairs": pairs,
        "orders": [],
        "budget": {"segment_pairs": work, "limit": MAX_SEGMENT_PAIRS},
    }
    if not guides:
        report["reason"] = "no_guides"
    elif work > MAX_SEGMENT_PAIRS:
        report["reason"] = "segment_pair_budget_exceeded"
    if work and work <= MAX_SEGMENT_PAIRS:
        # Every finite float is dyadic; the largest denominator is a multiple of all others.
        scale = 1
        for curve in chain(sections, guides):
            for point in curve or ():
                if len(point) != 3 or any(
                    type(x) not in (float, int) or not math.isfinite(x) for x in point
                ):
                    raise ValueError("polyline points require three finite coordinates in mm")
                scale = max(scale, *(x.as_integer_ratio()[1] for x in point))
        section_segments = [_segments(curve, scale) for curve in sections]
        guide_segments = [_segments(curve, scale) for curve in guides]
        numerator, denominator = tolerance_mm.as_integer_ratio()
        common = min(denominator, scale)
        squared_tolerance = (numerator * (scale // common)) ** 2, (denominator // common) ** 2
        for pair in pairs:
            section = section_segments[pair["section_index"]]
            guide = guide_segments[pair["guide_index"]]
            if section and guide:
                _measure_pair(section, guide, squared_tolerance, scale, pair)
    orders = [
        _guide_order(g, pairs[g * len(sections) : (g + 1) * len(sections)])
        for g in range(len(guides))
    ]
    report["orders"] = orders
    if any(p["kind"] in ("missed", "multi_crossing") for p in pairs) or any(
        row["direction"] == "mixed" for row in orders
    ):
        report["status"] = "failed"
    elif pairs and all(row["direction"] in ("single", "forward", "reverse") for row in orders):
        report["status"] = "passed"
    return report
