"""BUG-045/FEAT-012/BUG-133: one admissions rule for caller-supplied rotation matrices.

Row-vector local-to-parent poses are accepted only when the 3x3 block is
orthonormal and has determinant +1 within the **published** ``1e-7`` tolerance.
The numbers are computed here (and mirrored by ``native/assembly_pose.h``) so a
rejection can quote the caller's own matrix, its orthogonality residual and its
determinant instead of only naming a tolerance.

The 2026-11-21 live perturbation sweep on Creo 10.0.0.0 / release 42 pinned the
kernel boundary: residuals 4.5e-10, 7.7e-9 and 4.76e-8 placed; 2.24e-7, 4.89e-7
and 1.13e-6 were rejected by both ``ProAsmcompAssemble`` and
``ProAsmcompPositionSet`` with code -2. ``1e-7`` therefore sits between the
largest accepted and the smallest rejected matrix. Passing a larger explicit
``rotation_tolerance`` used to admit poses the kernel cannot place; it is now
refused so the failure happens before a job exists.

``NEAR_ORTHONORMAL_TOLERANCE`` only classifies an accepted matrix as ``strict``
or ``near_orthonormal``. A near-orthonormal pose is sent verbatim — never
repaired, Gram-Schmidt'd or transposed — and its class is echoed in the failure
context so a kernel placement rejection stays actionable.
"""

from __future__ import annotations

import math
from typing import Any

#: The published admission tolerance, set by the measured kernel boundary. Both
#: layers use this exact value.
ADMISSION_TOLERANCE = 1e-7

#: BUG-133: ceiling for a caller-supplied ``rotation_tolerance``. It equals the
#: published default because the kernel rejected every tested residual above it;
#: a larger value would admit a pose Creo cannot place. ``native/assembly_pose.h``
#: mirrors this as ``assembly_max_admission_tolerance``.
MAX_ADMISSION_TOLERANCE = 1e-7

#: Classification only: at or below this residual the matrix is ``strict``.
NEAR_ORTHONORMAL_TOLERANCE = 1e-9

#: FEAT-115: maximum orthogonality/determinant residual accepted by explicit
#: ``rotation_input="orthonormalize"``. Matrices worse than this are refused so
#: malformed or left-handed inputs are never silently rewritten.
MAX_ORTHONORMALIZE_RESIDUAL = 1e-3

PRECISION_CLASSES = ("strict", "near_orthonormal", "invalid")

PRECISION_ADVICE = (
    "The pose passed admission within {tolerance} but is not strictly orthonormal "
    "(max |R*R^T-I| = {residual:.3g}). It was sent verbatim, not repaired. Creo 10 "
    "rejected every measured residual above 1e-7, so this pose is at the edge of "
    "what the kernel places; if it fails, rebuild the matrix from exact orthonormal "
    "values (for example rotation angles in degrees)."
)


def tolerance_text(tolerance: float) -> str:
    """Format a tolerance the way both layers quote it."""
    return "1e-7" if tolerance == ADMISSION_TOLERANCE else f"{tolerance:g}"


def validate_tolerance(tolerance: float | None) -> float:
    """Return the effective admission tolerance, refusing anything out of contract."""
    if tolerance is None:
        return ADMISSION_TOLERANCE
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)):
        raise ValueError("rotation_tolerance must be a positive finite number")
    value = float(tolerance)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError("rotation_tolerance must be a positive finite number")
    if value > MAX_ADMISSION_TOLERANCE:
        raise ValueError(
            f"rotation_tolerance must be at most "
            f"{tolerance_text(MAX_ADMISSION_TOLERANCE)}; Creo 10 rejected every measured "
            "residual above this bound (code -2 at ProAsmcompAssemble and "
            "ProAsmcompPositionSet), so a larger value would admit a pose the kernel cannot place"
        )
    return value


def orthogonality_residual(rotation: list[list[float]]) -> float:
    residual = 0.0
    try:
        for left in range(3):
            for right in range(3):
                dot = sum(rotation[left][k] * rotation[right][k] for k in range(3))
                residual = max(residual, abs(float(dot) - (1.0 if left == right else 0.0)))
    except (OverflowError, TypeError, ValueError):
        return math.inf
    return residual


def determinant(rotation: list[list[float]]) -> float:
    try:
        a, b, c = rotation
        return (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        )
    except (OverflowError, TypeError, ValueError):
        return math.nan


def admission_status(
    rotation: list[list[float]], tolerance: float = ADMISSION_TOLERANCE
) -> dict[str, Any]:
    """Return the admission numbers and the caller-facing classification."""
    residual = orthogonality_residual(rotation)
    try:
        det = float(determinant(rotation))
    except (OverflowError, TypeError, ValueError):
        det = math.nan
    accepted = (
        math.isfinite(residual)
        and math.isfinite(det)
        and residual <= tolerance
        and abs(det - 1.0) <= tolerance
    )
    if not accepted:
        precision = "invalid"
    elif residual <= NEAR_ORTHONORMAL_TOLERANCE:
        precision = "strict"
    else:
        precision = "near_orthonormal"
    return {
        "accepted": accepted,
        "orthogonality_residual": residual,
        "determinant": det,
        "determinant_error": abs(det - 1.0) if math.isfinite(det) else None,
        "tolerance": tolerance,
        "precision": precision,
        "advice": PRECISION_ADVICE.format(tolerance=tolerance_text(tolerance), residual=residual)
        if precision == "near_orthonormal"
        else None,
    }


def orthonormalize_rotation_matrix(
    rotation: list[list[float]],
) -> tuple[list[list[float]], dict[str, Any]]:
    """FEAT-115: explicit Gram-Schmidt orthonormalization for rounded pose tables.

    Only matrices already close to a right-handed rotation (orthogonality
    residual <= 1e-3 and |det - 1| <= 1e-3) are accepted; anything worse is
    refused so singular, scaled, or left-handed inputs are never silently
    repaired.
    """
    if (
        not isinstance(rotation, list)
        or len(rotation) != 3
        or not all(isinstance(row, list) and len(row) == 3 for row in rotation)
    ):
        raise ValueError("rotation_matrix must be a 3x3 list of finite numbers")
    rows: list[list[float]] = []
    for row in rotation:
        vals: list[float] = []
        for x in row:
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
                raise ValueError("rotation_matrix entries must be finite numbers")
            vals.append(float(x))
        rows.append(vals)

    orig_res = orthogonality_residual(rows)
    orig_det = float(determinant(rows))
    if (
        not math.isfinite(orig_res)
        or not math.isfinite(orig_det)
        or orig_res > MAX_ORTHONORMALIZE_RESIDUAL
        or abs(orig_det - 1.0) > MAX_ORTHONORMALIZE_RESIDUAL
    ):
        raise ValueError(
            "rotation_input='orthonormalize' only repairs near-orthonormal right-handed "
            f"matrices within {MAX_ORTHONORMALIZE_RESIDUAL:g} "
            f"(got orthogonality residual {orig_res:.3g}, determinant {orig_det:.9g})"
        )

    def _dot(a: list[float], b: list[float]) -> float:
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def _norm(a: list[float]) -> float:
        return math.sqrt(_dot(a, a))

    r0, r1, r2 = rows
    n0 = _norm(r0)
    if n0 <= 1e-12:
        raise ValueError("rotation_matrix row 0 is degenerate")
    e0 = [c / n0 for c in r0]

    proj = _dot(r1, e0)
    u1 = [r1[k] - proj * e0[k] for k in range(3)]
    n1 = _norm(u1)
    if n1 <= 1e-12:
        raise ValueError("rotation_matrix rows 0 and 1 are collinear")
    e1 = [c / n1 for c in u1]

    e2 = [
        e0[1] * e1[2] - e0[2] * e1[1],
        e0[2] * e1[0] - e0[0] * e1[2],
        e0[0] * e1[1] - e0[1] * e1[0],
    ]
    n2 = _norm(e2)
    e2 = [c / n2 for c in e2]
    ortho = [e0, e1, e2]

    max_scale_error = 0.0
    max_angle_deg = 0.0
    for orig_r, new_e in zip(rows, ortho, strict=True):
        nr = _norm(orig_r)
        max_scale_error = max(max_scale_error, abs(nr - 1.0))
        cos_a = max(-1.0, min(1.0, _dot(orig_r, new_e) / nr)) if nr > 1e-12 else 1.0
        max_angle_deg = max(max_angle_deg, math.degrees(math.acos(cos_a)))

    final_res = orthogonality_residual(ortho)
    receipt = {
        "applied": True,
        "original_residual": orig_res,
        "final_residual": final_res,
        "max_angle_deg": max_angle_deg,
        "max_scale_error": max_scale_error,
    }
    return ortho, receipt
