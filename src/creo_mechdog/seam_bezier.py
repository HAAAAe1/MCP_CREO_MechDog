"""Model-space differential data on explicit boundaries of non-rational bicubic Bézier patches."""

import math

from creo_mechdog.seam_g2 import _limits, _measure, cross, dot, unit, vector


def _bernstein(t):
    s = 1 - t
    return (
        (s**3, 3 * t * s * s, 3 * t * t * s, t**3),
        (-3 * s * s, 3 * s * s - 6 * t * s, 6 * t * s - 3 * t * t, 3 * t * t),
        (6 * s, 6 * t - 12 * s, 6 * s - 12 * t, 6 * t),
    )


def _patch(data):
    if not isinstance(data, dict) or data.get("boundary") not in ("u0", "u1", "v0", "v1"):
        raise ValueError("each patch needs boundary u0, u1, v0 or v1")
    grid = data.get("control_points_mm")
    if (
        not isinstance(grid, list)
        or len(grid) != 4
        or any(not isinstance(row, list) or len(row) != 4 for row in grid)
    ):
        raise ValueError("control_points_mm must be a 4 by 4 array of model-space XYZ points")
    rev = data.get("reverse", False)
    if type(rev) is not bool:
        raise ValueError("reverse must be a boolean")
    points = [[vector(p) for p in row] for row in grid]
    # Derivatives annihilate translations. Subtract the origin before summing.
    origin = points[0][0]
    offsets = [[tuple(x - y for x, y in zip(p, origin)) for p in row] for row in points]
    return offsets, origin, data["boundary"], rev


def _evaluate(patch, t):
    grid, origin, boundary, reverse = patch
    fixed_u = boundary.startswith("u")
    fixed = float(boundary[1])
    moving = 1 - t if reverse else t
    u, v = (fixed, moving) if fixed_u else (moving, fixed)
    bu, bv = _bernstein(u), _bernstein(v)

    def derivative(i, j):
        return tuple(
            math.fsum(bu[i][m] * bv[j][n] * grid[m][n][k] for m in range(4) for n in range(4))
            for k in range(3)
        )

    point = vector(tuple(x + y for x, y in zip(origin, derivative(0, 0))))
    jet = {
        name: derivative(i, j)
        for name, i, j in (("du", 1, 0), ("dv", 0, 1), ("duu", 2, 0), ("duv", 1, 1), ("dvv", 0, 2))
    }
    try:
        along = unit(jet["dv" if fixed_u else "du"])
        across = unit(jet["du" if fixed_u else "dv"])
        lateral = cross(cross(along, across), along)
        if math.hypot(*lateral) < 1e-10:
            raise ValueError("singular boundary")
        inward = tuple((1 - 2 * fixed) * x for x in unit(lateral))
    except ValueError:
        inward = None
    return point, jet, inward


def assess_patches(data, tol):
    patches = data["patches"]
    if not isinstance(patches, list) or len(patches) != 2:
        raise ValueError("expected exactly two bicubic patches")
    left, right = map(_patch, patches)
    n = data.get("stations", 33)
    if type(n) is not int or not 5 <= n <= 129:
        raise ValueError("stations must be an integer between 5 and 129")
    gap_tol, angle_tol = data.get("tolerance_mm", 0.01), data.get("angle_tolerance_deg", 0.5)
    _limits(gap_tol, angle_tol, tol)
    rows = []
    g1 = "passed"
    for index in range(n):
        t = index / (n - 1)
        p, a, inside_a = _evaluate(left, t)
        q, b, inside_b = _evaluate(right, t)
        angle = None
        if inside_a is None or inside_b is None:
            if g1 == "passed":
                g1 = "incomplete"
        else:
            angle = math.degrees(
                math.atan2(math.hypot(*cross(inside_a, inside_b)), -dot(inside_a, inside_b))
            )
        rows.append(
            {
                "t_self": t,
                "point_self_mm": p,
                "point_other_mm": q,
                "paired": True,
                "angle_deg": angle,
                "jet_self": a,
                "jet_other": b,
            }
        )
    result = _measure(rows, g1, gap_tol, angle_tol, tol, n)
    result["scope"] = "supplied_bicubic_boundary_correspondence"
    return result
