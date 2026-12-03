"""Geometric stationing and closest-point correspondence on open cubic Bézier edges."""

import math
from bisect import bisect_left
from itertools import pairwise


def boundary_point(edge, t):
    if t == 0 or t == 1:
        return edge[0 if t == 0 else -1]
    # de Casteljau interpolation also preserves constant coordinates exactly.
    level = edge
    while len(level) > 1:
        level = [tuple(x + t * (y - x) for x, y in zip(a, b)) for a, b in pairwise(level)]
    return level[0]


def _stations(edge, n):
    """Invert accumulated arc length; integrate cubic speed in a small local bracket."""
    d = [tuple(3 * (y - x) for x, y in zip(a, b)) for a, b in pairwise(edge)]
    # Five-point Gauss-Legendre rule. A straight regular cubic has quadratic speed.
    rule = (
        (0, 0.5688888888888889),
        (-0.5384693101056831, 0.4786286704993665),
        (0.5384693101056831, 0.4786286704993665),
        (-0.906179845938664, 0.2369268850561891),
        (0.906179845938664, 0.2369268850561891),
    )

    def length(lo, hi):
        h = (hi - lo) / 2
        total = 0.0
        for node, weight in rule:
            t = lo + h * (1 + node)
            s = 1 - t
            total += weight * math.hypot(
                *(s * s * a + 2 * s * t * b + t * t * c for a, b, c in zip(*d))
            )
        return h * total

    breaks = [0.0]
    cumulative = [0.0]

    def integrate(lo, hi, whole, depth):
        mid = (lo + hi) / 2
        first, second = length(lo, mid), length(mid, hi)
        fine = first + second
        if depth < 14 and abs(whole - fine) > 1e-12 * fine:
            integrate(lo, mid, first, depth + 1)
            integrate(mid, hi, second, depth + 1)
        else:
            breaks.append(hi)
            cumulative.append(cumulative[-1] + fine)

    for i in range(8):
        lo, hi = i / 8, (i + 1) / 8
        integrate(lo, hi, length(lo, hi), 0)
    total = cumulative[-1]
    if not math.isfinite(total):
        raise ValueError("boundary arc length is outside finite mm range")
    if total == 0:
        return [i / (n - 1) for i in range(n)]
    stations = [0.0]
    for i in range(1, n - 1):
        target = total * (i / (n - 1))
        j = bisect_left(cumulative, target, lo=1)
        if cumulative[j] == target:
            stations.append(breaks[j])
            continue
        start, hi = breaks[j - 1 : j + 1]
        lo = start
        for _ in range(48):
            mid = (lo + hi) / 2
            if cumulative[j - 1] + length(start, mid) < target:
                lo = mid
            else:
                hi = mid
        stations.append((lo + hi) / 2)
    return [*stations, 1.0]


def _gradient_coefficients(edge, point):
    # Bernstein coefficients of (B(t)-point) · B'(t), up to a positive factor.
    # Binary coordinates share an exact integer grid. Keeping coefficient signs
    # exact avoids losing a short backtracking branch near a multiple root.
    ratios = [[x.as_integer_ratio() for x in p] for p in (*edge, point)]
    scale = max(den for row in ratios for _, den in row)
    grid = [tuple(num * (scale // den) for num, den in row) for row in ratios]
    delta = [tuple(y - x for x, y in zip(a, b)) for a, b in pairwise(grid[:4])]
    coeff = [0] * 6
    for i, p in enumerate(grid[:4]):
        offset = tuple(x - y for x, y in zip(p, grid[4]))
        for j, d in enumerate(delta):
            weight = math.comb(3, i) * math.comb(2, j) * (10 // math.comb(5, i + j))
            coeff[i + j] += weight * sum(x * y for x, y in zip(offset, d))
    return coeff


def _split(coeff):
    left, right = [], []
    for shift in range(5, -1, -1):
        left.append(coeff[0] << shift)
        right.append(coeff[-1] << shift)
        coeff = [a + b for a, b in pairwise(coeff)]
    return left, right[::-1]


def _minima(coeff):
    """Isolate all negative-to-positive stationary crossings, including endpoint minima."""
    roots = []

    def isolate(values, lo, hi, depth):
        signs = [v > 0 for v in values if v]
        changes = sum(a != b for a, b in pairwise(signs))
        if not changes or (changes == 1 and signs[0]):
            return
        mid = (lo + hi) / 2
        if depth == 52:
            roots.append((mid, changes > 1))
            return
        left, right = _split(values)
        if left[-1] == 0:
            before = next(v for v in reversed(left) if v)
            after = next(v for v in right if v)
            if before < 0 < after:
                roots.append((mid, False))
        isolate(left, lo, mid, depth + 1)
        isolate(right, mid, hi, depth + 1)

    if not any(coeff):
        return [(0.0, True)]
    if next(v for v in coeff if v) > 0:
        roots.append((0.0, False))
    if next(v for v in reversed(coeff) if v) < 0:
        roots.append((1.0, False))
    isolate(coeff, 0.0, 1.0, 0)
    return roots


def _project(point, edge, tolerance):
    candidates = sorted(
        (math.dist(point, boundary_point(edge, t)), t, uncertain)
        for t, uncertain in _minima(_gradient_coefficients(edge, point))
    )
    distance, t, uncertain = candidates[0]
    ambiguous = uncertain or (len(candidates) > 1 and candidates[1][0] <= tolerance)
    return t, distance, ambiguous


def pair_edges(edges, n, tolerance):
    """Audit both edges, return one independent partner parameter per source station."""
    a, b = edges
    end_errors = [max(math.dist(a[0], b[i]), math.dist(a[-1], b[3 - i])) for i in (0, 3)]
    direction = min(range(2), key=end_errors.__getitem__)
    issues = []
    if min(end_errors) > tolerance:
        issues.append("endpoint_gap_exceeds_tolerance")
    elif max(end_errors) <= tolerance and math.isclose(*end_errors, rel_tol=2e-14):
        issues.append("ambiguous_endpoint_direction")
    report = {
        "method": "bidirectional_closest_point",
        "direction": ("forward", "reverse")[direction],
        "endpoint_gap_mm": min(end_errors),
        "stations_per_edge": n,
        "issues": issues,
        "max_sample_gap_mm": 0.0,
    }
    pairs = []
    for side in (0, 1):
        source, other = edges[side], edges[1 - side]
        last = None
        for t in _stations(source, n):
            p = boundary_point(source, t)
            partner, gap, ambiguous = _project(p, other, tolerance)
            location = {"patch_index": side, "t_self": t, "t_other": partner}
            if "worst_gap" not in report or gap > report["max_sample_gap_mm"]:
                report.update(max_sample_gap_mm=gap, worst_gap=location)
            if gap > tolerance:
                if "gap_exceeds_tolerance" not in issues:
                    issues.append("gap_exceeds_tolerance")
            elif ambiguous:
                if "ambiguous_projection" not in issues:
                    issues.append("ambiguous_projection")
                    report["first_ambiguous"] = location
            else:
                ordered = 1 - partner if direction else partner
                if last is not None and ordered <= last and "non_monotone_pairing" not in issues:
                    issues.append("non_monotone_pairing")
                last = ordered
            if side == 0:
                pairs.append((t, partner, not ambiguous))
    if "ambiguous_endpoint_direction" in issues or "endpoint_gap_exceeds_tolerance" in issues:
        report["direction"] = None
    return pairs, report
