"""Schemas for general feature operations. Each operation is validated before queuing."""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Annotated, Any, Literal, Union

from pydantic import (
    BeforeValidator,
    Field,
    StrictBool,
    TypeAdapter,
    ValidationError,
    field_validator,
    model_validator,
)

from creo_mechdog import arc_reseat, assembly_constraints, f08_contract, geometry_selectors
from creo_mechdog import region_selection as _region_selection
from creo_mechdog import schema_base as _schema_base
from creo_mechdog import sheetmetal as _sheetmetal
from creo_mechdog.flange_profile import FlangeProfile
from creo_mechdog.geometry_deviation import validate_tolerance_mm
from creo_mechdog.hole_standards import resolve_standard_hole, tip_cone_height_mm
from creo_mechdog.profile_diagnostics import (
    CLOSURE_TOLERANCE_MM,
    arc_input_audit,
    validate_solid_profile,
)
from creo_mechdog.references import (
    PatternAxis,
    RevolveAxis,
    validate_datum_plane_axis,
    validate_datum_plane_reference_kind,
    validate_planar_reference,
    validate_sketch_plane_frame,
)
from creo_mechdog.rotation_admission import (
    ADMISSION_TOLERANCE,
    admission_status,
    tolerance_text,
    validate_tolerance,
)
from creo_mechdog.schema_base import Dimension, Label, Point2, Point3, Positive, StrictModel
from creo_mechdog.sheetmetal import first_wall_section_problem
from creo_mechdog.sheetmetal_candidates import SheetmetalCornerReliefOp, SheetmetalQuiltFormOp
from creo_mechdog.surface_ops import (
    CurveFromPointsOp,
    CurveFromSurfaceUvOp,
    CurveTwoProjectionsOp,
    EdgeNearestOp,
    ProjectCurveOp,
    QuiltMergeOp,
    SurfaceBoundaryFillOp,
    SurfaceCurvatureOp,
    SurfaceGroupMeasureOp,
    SurfaceLoftOp,
    SurfaceQualityInspectOp,
    SurfaceRoundOp,
    SurfaceTrimOp,
    quilt_reference_problem,
)
from creo_mechdog.validation_errors import operation_validation_error

# Compatibility: the label pattern stays reachable from this module.
_LABEL_PATTERN = _schema_base._LABEL_PATTERN


def _rotation_matrix_shape(value: Any) -> Any:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("rotation_matrix must be a nested 3x3 array")
    for row in value:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("rotation_matrix must be a nested 3x3 array")
        if any(type(v) not in (int, float) or not -math.inf < v < math.inf for v in row):
            raise ValueError("rotation_matrix requires finite real numbers")
    return value


def _rotation_matrix(value: Any, tolerance: float = ADMISSION_TOLERANCE) -> Any:
    _rotation_matrix_shape(value)
    status = admission_status(value, tolerance)
    residual = status["orthogonality_residual"]
    within = tolerance_text(tolerance)
    if not math.isfinite(residual) or residual > tolerance:
        raise ValueError(
            f"rotation_matrix must be orthogonal within {within} "
            f"(max |R*R^T-I| = {residual:.9g}); the input is echoed and never repaired, "
            "so supply exact orthonormal values, or pass rotation_input='orthonormalize' "
            "to Gram-Schmidt orthonormalize a rounded right-handed matrix (residual <= 1e-3). "
            "Creo 10 rejected every measured residual above 1e-7, so a larger "
            "rotation_tolerance cannot admit this pose"
        )
    determinant = status["determinant"]
    if abs(determinant - 1) > tolerance:
        raise ValueError(
            f"rotation_matrix determinant must be +1 within {within} "
            f"(det = {determinant:.9g}); the input is echoed and never repaired, "
            "so supply a right-handed orthonormal basis"
        )
    return value


RotationMatrix = Annotated[
    list[Point3], Field(min_length=3, max_length=3), BeforeValidator(_rotation_matrix_shape)
]


#: BUG-045/FEAT-012: the one published mapping. Every pose field below states
#: it verbatim so the execute_plan schema (both assembly branches) cannot drift
#: from the native row-vector implementation.
ROTATION_CONVENTION = "row_vectors_local_to_parent"
ROTATION_FORMULA = "p_parent = p_local * rotation_matrix + translation"


class AssemblyPose(StrictModel):
    translation: Point3 = Field(
        default=[0, 0, 0],
        description=(
            "Translation in the parent frame's units (mm), added after the rotation: "
            f"{ROTATION_FORMULA}."
        ),
    )
    rotation: Point3 | None = Field(
        default=None,
        description=(
            "Euler angles in degrees, applied X then Y then Z and expanded to the same "
            "row-vector matrix; mutually exclusive with rotation_matrix. "
            f"Mapping: {ROTATION_FORMULA}."
        ),
    )
    rotation_matrix: RotationMatrix | None = Field(
        default=None,
        description=(
            f"Row-vector local-to-parent rotation: {ROTATION_FORMULA} "
            "(p_local is a row vector; the matrix is not a column-vector transpose). "
            "It is a 3x3 matrix whose rows are the local X/Y/Z axes in the parent frame, "
            "must be orthogonal (R*R^T = I) with determinant +1 within rotation_tolerance "
            "(default 1e-7), and is mutually exclusive with rotation (Euler). The values are "
            "applied exactly as given: never transposed, orthonormalized or repaired. "
            "A pose table rounded to a few decimals usually fails the 1e-7 gate, so "
            "orthonormalize on the client first (FEAT-112): x = normalize(X); "
            "y = normalize(Y - (Y.x)*x); z = cross(x, y); rows = [x, y, z]."
        ),
    )
    rotation_convention: Literal["row", "column"] | None = Field(
        default=None,
        description=(
            "Convention of rotation_matrix: 'row' (default) means "
            f"{ROTATION_FORMULA}; 'column' means p_parent(column) = R * p_local(column) + T "
            "and the matrix is transposed exactly once by the native entry. It only applies to "
            "an explicit rotation_matrix (Euler input is always row-vector). The request keeps "
            "the caller's array and convention; the admitted transform stays row-vector."
        ),
    )
    rotation_tolerance: Positive | None = Field(
        default=None,
        description=(
            "Optional admission tolerance for rotation_matrix orthogonality and determinant "
            "(default 1e-7, at most 1e-7). A tighter value is honoured without repairing the "
            "input; the echoed values remain exactly the caller's input. The ceiling equals the "
            "measured Creo 10 boundary, so a larger value would admit a pose the kernel rejects "
            "with code -2 and is refused. The native helper applies the same effective value."
        ),
    )
    rotation_input: Literal["as_given", "orthonormalize"] | None = Field(
        default=None,
        description=(
            "FEAT-115: how rotation_matrix is admitted. 'as_given' (default) applies the "
            "matrix verbatim and enforces the 1e-7 kernel gate without repair. "
            "'orthonormalize' explicitly Gram-Schmidt orthonormalizes a near-orthonormal "
            "right-handed pose table (orthogonality residual and |det-1| <= 1e-3) before "
            "the 1e-7 gate and records {applied, original_residual, final_residual, "
            "max_angle_deg, max_scale_error} in orthonormalized."
        ),
    )
    orthonormalized: dict[str, Any] | None = Field(
        default=None,
        description="Receipt populated when rotation_input='orthonormalize' repaired a rounded matrix.",
    )

    @model_validator(mode="before")
    @classmethod
    def matrix_tolerance_valid(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        tolerance = validate_tolerance(data.get("rotation_tolerance"))
        convention = data.get("rotation_convention")
        rotation_input = data.get("rotation_input")
        if rotation_input not in (None, "as_given", "orthonormalize"):
            raise ValueError("rotation_input must be 'as_given' or 'orthonormalize'")
        if data.get("rotation_matrix") is None:
            if data.get("rotation_tolerance") is not None:
                raise ValueError(
                    "rotation_tolerance only applies to an explicit rotation_matrix; the Euler "
                    "expansion is always admitted at the published 1e-7"
                )
            if convention is not None:
                raise ValueError(
                    "rotation_convention only applies to an explicit rotation_matrix; the Euler "
                    "expansion is always row-vector"
                )
            if rotation_input is not None:
                raise ValueError(
                    "rotation_input only applies to an explicit rotation_matrix; the Euler "
                    "expansion is always orthonormal"
                )
            return data
        # FEAT-012/T2: the gate always measures the canonical row matrix. A column
        # input is transposed for validation only; the request itself is unchanged.
        matrix = data["rotation_matrix"]
        if convention is None or convention == "row":
            canonical = matrix
        elif convention == "column":
            if (
                isinstance(matrix, list)
                and len(matrix) == 3
                and all(isinstance(row, list) and len(row) == 3 for row in matrix)
            ):
                canonical = [list(column) for column in zip(*matrix, strict=True)]
            else:
                canonical = matrix
        else:
            raise ValueError("rotation_convention must be row or column")
        if rotation_input == "orthonormalize":
            from creo_mechdog.rotation_admission import orthonormalize_rotation_matrix

            data = dict(data)
            ortho, receipt = orthonormalize_rotation_matrix(canonical)
            canonical = ortho
            if convention == "column":
                data["rotation_matrix"] = [list(column) for column in zip(*ortho, strict=True)]
            else:
                data["rotation_matrix"] = ortho
            if not isinstance(data.get("orthonormalized"), dict):
                data["orthonormalized"] = receipt
        try:
            _rotation_matrix(canonical, tolerance)
        except ValueError as error:
            if convention == "column":
                raise ValueError(
                    f"{error} (measured as the canonical row form of a column-vector input)"
                ) from None
            raise
        return data

    @model_validator(mode="after")
    def orientation_valid(self):
        if self.rotation_matrix is not None:
            if self.rotation is not None:
                raise ValueError("rotation and rotation_matrix are mutually exclusive")
        elif self.rotation is None:
            self.rotation = [0, 0, 0]
        return self


def _normalize_sketch_ref(value: Any) -> Any:
    # Some public clients stringify the integer branch of str|int anyOf
    # (BUG-073); digit-only strings cannot be feature labels (labels start
    # with a letter), so normalize them to feature IDs like LoftOp does.
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        value = int(value)
    if type(value) is int and not 0 <= value <= 2147483647:
        raise ValueError("Sketch feature IDs must be nonnegative 32-bit integers")
    return value


SketchRef = Annotated[str | int, BeforeValidator(_normalize_sketch_ref)]


class Line(StrictModel):
    type: Literal["line", "centerline"]
    name: Label
    start: Point2
    end: Point2
    construction: bool = False

    @model_validator(mode="after")
    def nonzero(self):
        if math.dist(self.start, self.end) < 1e-8:
            raise ValueError("Line endpoints coincide")
        return self


class Circle(StrictModel):
    type: Literal["circle"]
    name: Label
    center: Point2
    radius: Dimension
    construction: bool = False


def _strict_arc_dir(value: Any) -> int:
    # FEAT-034/T02: dir is one strict integer field. True/False, 1.0, "1" and
    # null are not directions; the validated value is the only contract.
    if type(value) is not int or value not in (-1, 1):
        raise ValueError(
            "Arc dir must be the strict integer +1 (counterclockwise) or -1 (clockwise)"
        )
    return value


def _circumcircle(
    p0: list[float], p1: list[float], p2: list[float]
) -> tuple[tuple[float, float], float]:
    """Centre and radius of the unique circle through three 2D points.

    BUG-241: the three-point form is the robust input for an arc whose centre
    and angles the caller does not want to hand-compute. Collinear points do
    not determine a circle and are refused here instead of producing an
    arbitrary centre.
    """
    ax, ay = float(p0[0]), float(p0[1])
    bx, by = float(p1[0]), float(p1[1])
    cx, cy = float(p2[0]), float(p2[1])
    d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if not math.isfinite(d) or abs(d) <= 1e-12:
        raise ValueError(
            "Arc three_points are collinear (or nearly collinear) and do not determine a "
            "circle; supply center/radius with start/end, or move the on-arc point"
        )
    a_sq = ax * ax + ay * ay
    b_sq = bx * bx + by * by
    c_sq = cx * cx + cy * cy
    ux = (a_sq * (by - cy) + b_sq * (cy - ay) + c_sq * (ay - by)) / d
    uy = (a_sq * (cx - bx) + b_sq * (ax - cx) + c_sq * (bx - ax)) / d
    radius = math.dist((ux, uy), (ax, ay))
    if not math.isfinite(ux) or not math.isfinite(uy) or not math.isfinite(radius):
        raise ValueError(
            "Arc three_points do not determine a usable circle; supply center/radius with "
            "start/end instead"
        )
    return (ux, uy), radius


class Arc(Circle):
    type: Literal["arc"]
    # BUG-241: optional only because three_points derives it; every other form
    # still requires it and the validator fills it before serialization.
    center: Point2 | None = None
    radius: Dimension | None = None
    start_angle: float | None = None
    end_angle: float | None = None
    # BUG-177: optional signed sweep in degrees (-360 < sweep_deg < 360, non-zero)
    # as an alternative to end_angle so major arcs (>180 deg) are unambiguous.
    # Normalized to end_angle + dir and excluded from native serialization.
    sweep_deg: Annotated[float | None, Field(default=None, exclude=True)] = None
    # FEAT-105: optional 2D endpoints [u, v] around center; normalized to
    # radius/start_angle/end_angle and excluded from native serialization so
    # callers do not have to hand-compute 10-digit angles to satisfy 1e-4 mm closure.
    start: Annotated[Point2 | None, Field(default=None, exclude=True)] = None
    end: Annotated[Point2 | None, Field(default=None, exclude=True)] = None
    # BUG-241: [start, on_arc, end] in sketch coordinates. The circle through the
    # three points is exact and the on-arc point decides minor versus major arc,
    # so no angle arithmetic and no separate direction flag are needed. Normalized
    # to center/radius/start_angle/end_angle/dir and excluded from native
    # serialization; the derived values are never rounded or repaired.
    three_points: Annotated[list[Point2] | None, Field(default=None, exclude=True)] = None
    # FEAT-034/T02: +1 sweeps counterclockwise from start_angle to end_angle in
    # the sketch-local frame (the legacy start/end meaning); -1 sweeps
    # clockwise. The default keeps every legacy request's geometry unchanged.
    dir: Annotated[int, BeforeValidator(_strict_arc_dir)] = 1
    # BUG-246 (MCP-3): when three_points is nearly collinear (R > 1e4 * chord or
    # sagitta < 1e-3 mm), fallback_to_line=True converts the arc into a line
    # between start and end instead of emitting a near-degenerate giant circle.
    fallback_to_line: Annotated[StrictBool, Field(default=False, exclude=True)] = False

    @model_validator(mode="before")
    @classmethod
    def _hint_arc_field_names(cls, data: Any) -> Any:
        # BUG-235: give direct field-name suggestions for common arc typos
        # instead of opaque "Extra inputs are not permitted".
        if not isinstance(data, dict):
            return data
        aliases = {
            "start_deg": "start_angle (degrees)",
            "end_deg": "end_angle (degrees)",
            "direction": "dir (1 for ccw, -1 for cw)",
            "clockwise": "dir (-1 for cw, 1 for ccw)",
            "ccw": "dir (1 for ccw, -1 for cw)",
            "through": "three_points ([start, on_arc, end])",
            "mid_point": "three_points ([start, on_arc, end])",
        }
        hints = [f"'{k}' -> use {aliases[k]}" for k in sorted(data) if k in aliases]
        if hints:
            raise ValueError(
                "Unknown arc field(s): "
                + "; ".join(hints)
                + ". Valid arc fields: type, name, center, radius, start_angle, end_angle, "
                "sweep_deg, start, end, three_points, dir, construction"
            )
        return data

    @model_validator(mode="after")
    def span(self):
        if self.three_points is not None:
            if (
                self.start is not None
                or self.end is not None
                or self.start_angle is not None
                or self.end_angle is not None
                or self.sweep_deg is not None
            ):
                raise ValueError(
                    "Provide either three_points or start/end/start_angle/end_angle/sweep_deg "
                    "for an arc, not both"
                )
            points = list(self.three_points)
            if len(points) != 3:
                raise ValueError(
                    "Arc three_points must be exactly [start, on_arc, end] (three points)"
                )
            start_point, on_arc_point, end_point = points
            for label, first, second in (
                ("start/on_arc", start_point, on_arc_point),
                ("on_arc/end", on_arc_point, end_point),
                ("start/end", start_point, end_point),
            ):
                if math.dist(first, second) <= 1e-8:
                    raise ValueError(f"Arc three_points {label} points coincide")
            (center_x, center_y), radius = _circumcircle(start_point, on_arc_point, end_point)
            if radius > 1_000_000:
                raise ValueError(
                    f"Arc three_points are collinear or nearly collinear (implied radius "
                    f"{radius:.6g} mm exceeds the 1000000 mm limit); supply center/radius with "
                    "start/end, or move the on-arc point"
                )
            if self.center is not None:
                offset = math.dist(self.center, (center_x, center_y))
                if offset > 0.05:
                    raise ValueError(
                        "Arc center conflicts with the circle through three_points "
                        f"(offset {offset:.6g} mm > 0.05 mm)"
                    )
            if self.radius is not None and abs(self.radius - radius) > 0.05:
                raise ValueError(
                    "Arc radius conflicts with the circle through three_points "
                    f"(difference {abs(self.radius - radius):.6g} mm > 0.05 mm)"
                )
            start_angle = math.degrees(
                math.atan2(start_point[1] - center_y, start_point[0] - center_x)
            )
            on_arc_angle = math.degrees(
                math.atan2(on_arc_point[1] - center_y, on_arc_point[0] - center_x)
            )
            end_angle = math.degrees(math.atan2(end_point[1] - center_y, end_point[0] - center_x))
            # The on-arc point decides the direction: it lies on the
            # counterclockwise run from start to end only when its own
            # counterclockwise offset is smaller than the start-to-end sweep.
            derived_dir = (
                1 if (on_arc_angle - start_angle) % 360 < (end_angle - start_angle) % 360 else -1
            )
            if "dir" in self.model_fields_set and self.dir != derived_dir:
                raise ValueError(
                    "Arc dir conflicts with the on-arc point of three_points; omit dir or move "
                    "the on-arc point onto the intended arc"
                )
            self.center = [center_x + 0.0, center_y + 0.0]
            self.radius = radius
            self.start_angle = start_angle
            self.end_angle = end_angle
            self.dir = derived_dir
        elif self.start is not None or self.end is not None:
            if self.center is None:
                raise ValueError("Arc requires center when start/end are provided")
            if self.start is None or self.end is None:
                raise ValueError("Provide both start and end for an endpoint-defined arc")
            if (
                self.start_angle is not None
                or self.end_angle is not None
                or self.sweep_deg is not None
            ):
                raise ValueError(
                    "Provide either start/end or start_angle/end_angle/sweep_deg for an arc, not both"
                )
            r_start = math.dist(self.center, self.start)
            r_end = math.dist(self.center, self.end)
            if r_start <= 1e-8 or r_end <= 1e-8:
                raise ValueError("Arc start and end points must be distinct from center")
            if math.dist(self.start, self.end) <= 1e-8:
                raise ValueError(
                    "Arc start and end points coincide; use circle for a complete circle"
                )
            if abs(r_start - r_end) > 0.05:
                raise ValueError(
                    f"Arc start and end points must lie on the same circle around center "
                    f"(radius mismatch {abs(r_start - r_end):.6g} mm > 0.05 mm)"
                )
            if self.radius is not None:
                if abs(self.radius - r_start) > 0.05 or abs(self.radius - r_end) > 0.05:
                    raise ValueError(
                        "Arc radius conflicts with distance from center to start/end (> 0.05 mm)"
                    )
            else:
                if r_start > 1_000_000:
                    raise ValueError("Arc radius must be <= 1000000 mm")
                self.radius = r_start
            self.start_angle = math.degrees(
                math.atan2(self.start[1] - self.center[1], self.start[0] - self.center[0])
            )
            self.end_angle = math.degrees(
                math.atan2(self.end[1] - self.center[1], self.end[0] - self.center[0])
            )
        else:
            if self.center is None:
                raise ValueError(
                    "Arc requires center with start_angle/end_angle/sweep_deg "
                    "(or three_points / start+end forms)"
                )
            if self.radius is None:
                raise ValueError("Arc requires radius when start/end are not provided")
            if self.start_angle is None:
                raise ValueError("Arc requires start_angle when start/end are not provided")
            if not math.isfinite(self.start_angle):
                raise ValueError("Arc angles must be finite degrees")
            if self.sweep_deg is not None:
                if self.end_angle is not None:
                    raise ValueError("Provide either end_angle or sweep_deg for an arc, not both")
                if isinstance(self.sweep_deg, bool) or not math.isfinite(self.sweep_deg):
                    raise ValueError("Arc sweep_deg must be a finite number of degrees")
                if abs(self.sweep_deg) < 1e-10 or abs(self.sweep_deg) >= 360.0 - 1e-10:
                    raise ValueError(
                        "Arc sweep_deg must satisfy 0 < |sweep_deg| < 360 degrees; "
                        "use circle for a complete circle"
                    )
                implied_dir = 1 if self.sweep_deg > 0 else -1
                if "dir" in self.model_fields_set and self.dir != implied_dir:
                    raise ValueError(
                        "Arc dir conflicts with the sign of sweep_deg; omit dir or match the sign"
                    )
                self.dir = implied_dir
                self.end_angle = self.start_angle + self.sweep_deg
            elif self.end_angle is None:
                raise ValueError("Arc requires end_angle or sweep_deg")
        if not math.isfinite(self.end_angle):
            raise ValueError("Arc angles must be finite degrees")
        sweep = (
            (self.end_angle - self.start_angle) % 360
            if self.dir > 0
            else (self.start_angle - self.end_angle) % 360
        )
        if sweep < 1e-10:
            raise ValueError(
                "Arc sweep must be strictly between 0 and 360 degrees; "
                "use circle for a complete circle"
            )
        return self


def arc_endpoint_normalization(
    entities: list[Any], skip_names: set[str] | None = None
) -> dict[str, Any] | None:
    """BUG-241: how far arc normalization moved a requested endpoint.

    An arc submitted with ``center``/``radius`` plus ``start``/``end`` keeps the
    caller's direction but lands on the declared circle, so a text coordinate
    rounded to three decimals can sit a fraction of a micrometre off the arc
    that is actually built. That move used to be silent; this record publishes
    the requested point, the point that will be built and the distance between
    them for every such endpoint, so the caller (and the endpoint policy) can
    see the real maximum move instead of inferring it.

    ``skip_names`` excludes arcs the caller re-seated with
    ``arc_reseat='fit_endpoints'``: their endpoints are fixed by construction,
    so only the centre/radius correction (published as ``arc_reseat``) moved.
    """
    entries: list[dict[str, Any]] = []
    for entity in entities:
        if getattr(entity, "type", None) != "arc":
            continue
        if skip_names and getattr(entity, "name", None) in skip_names:
            continue
        requested_start = getattr(entity, "start", None)
        requested_end = getattr(entity, "end", None)
        three_pts = getattr(entity, "three_points", None)
        from_three_points = False
        if requested_start is None and requested_end is None and three_pts is not None:
            requested_start = three_pts[0]
            requested_end = three_pts[2]
            from_three_points = True
        if requested_start is None and requested_end is None:
            continue
        center = getattr(entity, "center", None)
        radius = getattr(entity, "radius", None)
        start_angle = getattr(entity, "start_angle", None)
        end_angle = getattr(entity, "end_angle", None)
        if center is None or radius is None or start_angle is None or end_angle is None:
            continue
        entry: dict[str, Any] = {"entity": entity.name}
        for key, requested, angle in (
            ("start", requested_start, start_angle),
            ("end", requested_end, end_angle),
        ):
            if requested is None:
                continue
            actual = (
                float(center[0]) + float(radius) * math.cos(math.radians(angle)),
                float(center[1]) + float(radius) * math.sin(math.radians(angle)),
            )
            entry[f"requested_{key}"] = [float(requested[0]), float(requested[1])]
            entry[f"actual_{key}"] = [actual[0], actual[1]]
            entry[f"{key}_move_mm"] = math.dist((float(requested[0]), float(requested[1])), actual)
        if (
            from_three_points
            and max(entry.get("start_move_mm", 0.0), entry.get("end_move_mm", 0.0)) <= 1e-12
        ):
            continue
        entries.append(entry)
    if not entries:
        return None
    moves = [
        entry[key] for entry in entries for key in ("start_move_mm", "end_move_mm") if key in entry
    ]
    return {"entities": entries, "max_move_mm": max(moves), "endpoint_count": len(moves)}


#: BUG-246 (MCP-3): near-collinear three_points arc thresholds.
ARC_DEGENERATE_RADIUS_CHORD_RATIO = 1e4
ARC_DEGENERATE_SAGITTA_MM = 1e-3


def arc_degenerate_audit(entities: list[Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """BUG-246 (MCP-3): detect near-collinear three_points arcs and optional line fallbacks."""
    warnings: list[dict[str, Any]] = []
    fallbacks: list[dict[str, Any]] = []
    for entity in entities:
        if getattr(entity, "type", None) != "arc":
            continue
        three_pts = getattr(entity, "three_points", None)
        radius = getattr(entity, "radius", None)
        if three_pts is None or radius is None:
            continue
        start_pt, on_arc_pt, end_pt = three_pts[0], three_pts[1], three_pts[2]
        chord = math.dist(start_pt, end_pt)
        if chord <= 1e-12:
            continue
        # Perpendicular distance from on_arc_pt to the line through start_pt..end_pt
        dx = float(end_pt[0]) - float(start_pt[0])
        dy = float(end_pt[1]) - float(start_pt[1])
        sagitta = (
            abs(
                dy * (float(on_arc_pt[0]) - float(start_pt[0]))
                - dx * (float(on_arc_pt[1]) - float(start_pt[1]))
            )
            / chord
        )
        ratio = float(radius) / chord
        if ratio > ARC_DEGENERATE_RADIUS_CHORD_RATIO or sagitta < ARC_DEGENERATE_SAGITTA_MM:
            entry = {
                "entity": entity.name,
                "radius_mm": float(radius),
                "chord_mm": chord,
                "sagitta_mm": sagitta,
                "radius_over_chord": ratio,
                "suggested": "line",
                "start": [float(start_pt[0]), float(start_pt[1])],
                "end": [float(end_pt[0]), float(end_pt[1])],
            }
            if getattr(entity, "fallback_to_line", False):
                entry["action"] = "converted_to_line"
                fallbacks.append(entry)
            else:
                entry["hint"] = (
                    "Near-collinear three_points arc is sensitive to 1e-3 mm rounding and may "
                    "shift solved endpoints; set fallback_to_line=true or use type='line'."
                )
                warnings.append(entry)
    return warnings, fallbacks


def arc_direction_receipt(entities: list[Any]) -> list[dict[str, Any]]:
    """BUG-246 (MCP-8): report how each arc's sweep direction was decided."""
    records: list[dict[str, Any]] = []
    for entity in entities:
        if getattr(entity, "type", None) != "arc":
            continue
        sa = getattr(entity, "start_angle", None)
        ea = getattr(entity, "end_angle", None)
        d = getattr(entity, "dir", 1)
        if sa is None or ea is None:
            continue
        raw = (ea - sa) % 360.0 if d == 1 else (sa - ea) % 360.0
        sweep_deg = raw if raw > 0.0 else 360.0
        fields_set = getattr(entity, "model_fields_set", set())
        if getattr(entity, "three_points", None) is not None:
            source = "auto"
        elif "dir" in fields_set or getattr(entity, "sweep_deg", None) is not None:
            source = "explicit"
        else:
            source = "default"
        records.append(
            {
                "entity": entity.name,
                "dir": int(d),
                "sweep_deg": round(float(sweep_deg), 6),
                "source": source,
            }
        )
    return records


class Polyline(StrictModel):
    type: Literal["polyline", "spline"]
    name: Label
    points: Annotated[list[Point2], Field(min_length=2, max_length=200)]
    closed: bool = False
    construction: bool = False

    @model_validator(mode="after")
    def distinct_points(self):
        if any(math.dist(a, b) < 1e-8 for a, b in zip(self.points, self.points[1:])):
            raise ValueError("Consecutive polyline/spline points must be distinct")
        if self.closed and len(self.points) < 3:
            raise ValueError("Closed profiles need at least three points")
        if (
            self.type == "polyline"
            and self.closed
            and math.dist(self.points[0], self.points[-1]) < 1e-8
        ):
            raise ValueError("With closed=true omit the duplicated final point")
        return self


def clamped_knots(control_points: int, degree: int) -> list[float]:
    """Clamped uniform knot vector for one open B-spline.

    A clamped B-spline interpolates its first and last control point, which is
    what a text-driven profile needs; the interior knots are evenly spaced.
    """
    inner = control_points - degree - 1
    return (
        [0.0] * (degree + 1)
        + [index / (inner + 1) for index in range(1, inner + 1)]
        + [1.0] * (degree + 1)
    )


class BSpline(StrictModel):
    """Exact NURBS curve entity (FEAT-066, 0.21.0 feedback §8-4).

    ``spline`` only carries interpolant points, so the kernel fits a curve and
    the TXT NURBS (degree + control points + knots + weights) cannot be
    reproduced 1:1. This entity maps directly to the Toolkit
    ``Pro2dBSplinedef`` (``PRO_2D_B_SPLINE``), which takes ``degree``,
    ``params``/``num_knots``, ``c_pnts``/``num_c_points`` and ``weights``.

    Coordinates are sketch-local millimetres, like every other entity. The
    knot vector is clamped (first/last ``degree + 1`` values equal) and is
    passed unchanged to Creo when supplied; ``closed`` is intentionally absent
    because a periodic B-spline needs a periodic knot vector that this release
    does not model.
    """

    type: Literal["b_spline"]
    name: Label
    degree: Annotated[int, Field(ge=1, le=10)] = 3
    control_points: Annotated[list[Point2], Field(min_length=2, max_length=200)]
    knots: list[float] | None = None
    weights: list[float] | None = None
    approximation_segments: Annotated[int, Field(strict=True, ge=2, le=199)] | None = None
    construction: bool = False

    @field_validator("degree", mode="before")
    @classmethod
    def degree_is_a_real_integer(cls, value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError("b_spline degree must be an integer between 1 and 10")
        return value

    @model_validator(mode="after")
    def valid_nurbs_data(self):
        count = len(self.control_points)
        if self.degree >= count:
            raise ValueError(
                f"b_spline degree {self.degree} needs at least {self.degree + 1} control points"
            )
        if any(
            math.dist(a, b) < 1e-8 for a, b in zip(self.control_points, self.control_points[1:])
        ):
            raise ValueError("Consecutive b_spline control points must be distinct")
        if self.knots is None:
            self.knots = clamped_knots(count, self.degree)
        else:
            expected = count + self.degree + 1
            if len(self.knots) != expected:
                raise ValueError(
                    f"b_spline needs {expected} knots for {count} control points at degree "
                    f"{self.degree} (len(control_points) + degree + 1), got {len(self.knots)}"
                )
            if any(not math.isfinite(value) for value in self.knots):
                raise ValueError("b_spline knots must be finite")
            if any(a > b for a, b in zip(self.knots, self.knots[1:])):
                raise ValueError("b_spline knots must be nondecreasing")
            head = self.knots[: self.degree + 1]
            tail = self.knots[-(self.degree + 1) :]
            if len(set(head)) != 1 or len(set(tail)) != 1:
                raise ValueError(
                    "b_spline knots must be clamped: the first and last degree+1 values each repeat"
                )
        if self.approximation_segments is not None and (
            self.knots[0] >= self.knots[-1]
            or any(
                a == b
                for a, b in zip(self.knots, self.knots[self.degree :])
                if self.knots[0] < a < self.knots[-1]
            )
        ):
            raise ValueError("B-spline approximation requires a continuous, nonempty knot range")
        if self.weights is not None:
            if len(self.weights) != count:
                raise ValueError(
                    f"b_spline weights need one value per control point ({count}), got "
                    f"{len(self.weights)}"
                )
            if any(not math.isfinite(value) or value <= 0 for value in self.weights):
                raise ValueError("b_spline weights must be finite and greater than zero")
        return self


class Rectangle(StrictModel):
    type: Literal["rectangle"]
    name: Label
    min: Point2
    max: Point2
    construction: bool = False

    @model_validator(mode="before")
    @classmethod
    def reject_corner_aliases(cls, data: Any) -> Any:
        if isinstance(data, dict) and ("corner1" in data or "corner2" in data):
            raise ValueError(
                "Rectangle uses 'min' and 'max' [u, v] corners, not 'corner1'/'corner2'"
            )
        return data

    @model_validator(mode="after")
    def corners(self):
        if self.max[0] <= self.min[0] or self.max[1] <= self.min[1]:
            raise ValueError("Rectangle max must exceed min")
        return self


class Ellipse(StrictModel):
    type: Literal["ellipse"]
    name: Label
    center: Point2
    x_radius: Dimension
    y_radius: Dimension
    construction: bool = False


class RoundedRectangle(StrictModel):
    """Axis-aligned rectangle with four equal circular corner fillets (FEAT-106).

    Expands deterministically into 8 CCW alternating line/arc entities
    (``<name>_0``..``<name>_7``) before submission.
    """

    type: Literal["rounded_rectangle"]
    name: Label
    min: Point2
    max: Point2
    corner_radius: Dimension
    construction: bool = False

    @model_validator(mode="after")
    def valid_bounds(self):
        w = self.max[0] - self.min[0]
        h = self.max[1] - self.min[1]
        if w <= 0 or h <= 0:
            raise ValueError("RoundedRectangle max must exceed min")
        if self.corner_radius * 2.0 >= min(w, h) - 1e-6:
            raise ValueError(
                "RoundedRectangle corner_radius must be strictly less than half the shorter side; "
                "use type='slot' for a full-radius capsule/obround"
            )
        return self


class Slot(StrictModel):
    """Capsule / obround slot defined by two semicircle centers and radius (FEAT-106).

    Expands deterministically into 4 CCW alternating line/arc entities
    (``<name>_0``..``<name>_3``) before submission.
    """

    type: Literal["slot"]
    name: Label
    start: Point2
    end: Point2
    radius: Dimension
    construction: bool = False

    @model_validator(mode="after")
    def distinct_centers(self):
        if math.hypot(self.end[0] - self.start[0], self.end[1] - self.start[1]) <= 1e-6:
            raise ValueError("Slot start and end centers must be distinct")
        return self


Entity = Annotated[
    Union[Line, Circle, Arc, Polyline, BSpline, Rectangle, Ellipse, RoundedRectangle, Slot],
    Field(discriminator="type"),
]

_ENTITY_ADAPTER = TypeAdapter(Entity)


def normalized_entities(entities: Any) -> list[dict[str, Any]] | None:
    """Sketch entities in the form the native payload will carry, or None.

    ``submit`` runs several adapters (contour union, region extrudes, mirror
    expansion) before ``validate_operations``. Those adapters analyse geometry
    from the caller's raw dicts, but the robust arc input forms -- BUG-241's
    ``three_points`` and the endpoint form with only ``start``/``end`` -- carry
    no derived centre/radius/angles until the model validates them. This helper
    validates a *copy* through the public ``Entity`` union so an adapter sees
    exactly the geometry the native payload will use, without replacing the
    caller's request. A payload the schema refuses returns None; the adapter
    must then leave the plan to ``validate_operations`` for the normal error.
    """
    if not isinstance(entities, list) or not all(isinstance(entry, dict) for entry in entities):
        return None
    try:
        return [
            _ENTITY_ADAPTER.validate_python(entity).model_dump(exclude_none=True)
            for entity in entities
        ]
    except ValidationError:
        return None


class EntityRef(StrictModel):
    entity: str
    point: Literal["whole", "start", "end", "center"] = "whole"


class SketchDimension(StrictModel):
    name: Label
    type: Literal[
        "length",
        "radius",
        "diameter",
        "distance",
        "horizontal",
        "vertical",
        "line_distance",
        "angle",
        "arc_angle",
        "ellipse_x_radius",
        "ellipse_y_radius",
    ]
    refs: Annotated[list[EntityRef], Field(min_length=1, max_length=3)]
    value: Dimension
    position: Point2 = [0, 0]


class SketchConstraint(StrictModel):
    type: Literal[
        "coincident",
        "horizontal",
        "vertical",
        "point_on",
        "tangent",
        "perpendicular",
        "equal_radius",
        "parallel",
        "equal_length",
        "collinear",
    ]
    refs: Annotated[list[EntityRef], Field(min_length=1, max_length=2)]


#: BUG-222: the weld policy and its bound are coupled. Both tool schemas carry
#: the same text so a client learns the dependency from tools/list instead of
#: from a refused plan (the create and the update entry share one definition).
ENDPOINT_POLICY_DESCRIPTION = (
    "Endpoint gap policy of this profile: 'report' (default) only records the pairing "
    "evidence; 'reject' refuses a profile whose endpoints could be welded; 'weld' lets the "
    "native side close sub-tolerance gaps and REQUIRES max_endpoint_move_mm in the same "
    "operation (the plan is refused before any job exists otherwise). snap_endpoints=true "
    "is the Python-side alternative that rewrites the endpoint pairs before dispatch."
)
MAX_ENDPOINT_MOVE_DESCRIPTION = (
    "Upper bound in mm for the per-endpoint move of a welded or snapped pair (the native "
    "side moves each welded endpoint by half the gap). Required with endpoint_policy='weld'; "
    "with snap_endpoints=true it bounds the rewrite and defaults to closure_tolerance_mm "
    "when omitted. Typical 0.01-0.05 mm for arc/line profiles whose endpoints were rounded "
    "to a few decimals."
)


#: BUG-242/#4: an explicit, bounded correction for arcs whose shared endpoints
#: do not lie on their declared circle.
ARC_RESEAT_DESCRIPTION = (
    "Optional endpoint-fixed re-seat of arcs supplied as center + start + end. "
    "'off' (default) never moves geometry. 'fit_endpoints' keeps the requested endpoints "
    "fixed and moves each centre onto its chord's perpendicular bisector (the solution "
    "nearest the requested centre, same side on a tie), then derives the radius from that "
    "centre; the operation record publishes every centre shift and radius change with its "
    "direction. Requires max_arc_reseat_mm and refuses the plan before a job exists when "
    "any arc needs a larger centre shift or radius change. Use three_points instead when a "
    "reliable on-arc point is known."
)
MAX_ARC_RESEAT_DESCRIPTION = (
    "Upper bound in mm for one arc's re-seat: both the centre shift and the radius change "
    "must stay at or below it. Required with arc_reseat='fit_endpoints'. Typical 0.001-0.01 "
    "mm for text exports whose shared endpoints differ from each arc's own circle by a few "
    "micrometres; a larger bound admits a larger shape change."
)
#: BUG-242/#3: coordinate dimensioning needs a drivable reference for every
#: defining point. Creo's standard point references expose no internal
#: interpolation-point index, so an interpolating spline cannot be held point
#: by point; autodim can, with the explicit fidelity bound doing the checking.
SKETCH_DIMENSIONING_DESCRIPTION = (
    "'auto' picks coordinate dimensions for the supported profiles and autodim otherwise. "
    "'coordinates' drives line/centerline/rectangle/rounded_rectangle/slot/polyline/circle/"
    "arc/ellipse and exact b_spline (control points, degree, optional clamped knots). "
    "Interpolating 'spline' is not coordinate-dimensionable: Creo's standard point "
    "references have no internal interpolation-point index, so the input points cannot all "
    "be held. Submit an interpolating spline with dimensioning='autodim' (or 'auto') and an "
    "explicit geometry_tolerance_mm such as 0.001; the solved curve is still measured against "
    "the input points at every verify stage and an over-tolerance solve is refused. Do not "
    "re-submit the same points as b_spline: those become control points and the curve changes."
)


#: BUG-241: receipts the service itself attaches to a sketch operation. An
#: echoed plan (or a re-submitted normalized operation) carries them back, and
#: re-validation must drop them instead of refusing an unknown field: the raw
#: requested endpoints they describe are already gone from the dumped payload.
INTERNAL_SKETCH_RECEIPT_KEYS = (
    "arc_endpoint_normalization",
    "arc_input_audit",
    "arc_reseat_receipt",
    "arc_degenerate",
    "arc_degenerate_fallback",
    "arc_direction_resolved",
    "cocircular_receipt",
    "snap_endpoint_receipt",
    "endpoint_weld_eligibility",
)


class _SketchWeldInput(StrictModel):
    # BUG-242/#4: endpoint-fixed arc re-seating, shared by the create and the
    # in-place update entry so a request means the same thing on both paths.
    arc_reseat: Literal["off", "fit_endpoints"] = Field(
        default="off", description=ARC_RESEAT_DESCRIPTION
    )
    max_arc_reseat_mm: Annotated[float, Field(gt=0)] | None = Field(
        default=None, description=MAX_ARC_RESEAT_DESCRIPTION
    )

    @field_validator("max_arc_reseat_mm", mode="before")
    @classmethod
    def _arc_reseat_bound_is_finite_positive(cls, value):
        return validate_tolerance_mm(value)

    @model_validator(mode="after")
    def _arc_reseat_needs_bound(self):
        if self.arc_reseat == "fit_endpoints" and self.max_arc_reseat_mm is None:
            raise ValueError(
                "arc_reseat='fit_endpoints' requires max_arc_reseat_mm: the bound is checked "
                "before construction and a re-seat never moves beyond it"
            )
        return self

    @model_validator(mode="before")
    @classmethod
    def reject_internal_weld_pairs(cls, value):
        if not isinstance(value, dict):
            return value
        if "weld_pairs" in value:
            if value["weld_pairs"] != []:
                raise ValueError(
                    "weld_pairs is generated internally. Use endpoint_policy='weld' or "
                    "snap_endpoints=true with max_endpoint_move_mm."
                )
            # Older clients can echo the previously published empty default.
            value = {key: item for key, item in value.items() if key != "weld_pairs"}
        if any(key in value for key in INTERNAL_SKETCH_RECEIPT_KEYS):
            value = {
                key: item for key, item in value.items() if key not in INTERNAL_SKETCH_RECEIPT_KEYS
            }
        return value


class SketchOp(_SketchWeldInput):
    op: Literal["sketch"]
    label: Label
    plane: Literal["XY", "XZ", "YZ"] | dict[str, Any] = Field(
        default="XY",
        description=(
            "Named principal plane or a dict with a verified support reference "
            "(reference/origin/u_axis/v_axis/flip). For a planar surface/datum support "
            "(e.g. {'reference':{'kind':'surface','id':N}}), default u_axis projects [1,0,0] "
            "onto the plane when |normal.x|<0.9 else [0,1,0], and v_axis = normalize(normal x u_axis). "
            "Supplying both u_axis and v_axis pins the exact frame (normal = u_axis x v_axis); "
            "origin must lie on the support plane; flip reverses the support normal."
        ),
    )
    offset: float = Field(
        default=0,
        description=(
            "plane_coordinate: a global model coordinate on the plane's own axis "
            "(XY -> Z, YZ -> X, XZ -> Y), not a displacement along the plane normal. "
            "Extrude/revolve direction is relative to that normal instead."
        ),
    )
    entities: Annotated[list[Entity], Field(min_length=1, max_length=500)]
    # FEAT-039/W01: the endpoint weld policy. The create and the update
    # entry share one definition, so the same request means the same thing
    # on both paths. "report" only reports the pairing evidence, "reject"
    # refuses a profile whose endpoints could be welded, and "weld" prepares
    # pairs for the native worker.
    endpoint_policy: Literal["report", "reject", "weld"] = Field(
        default="report", description=ENDPOINT_POLICY_DESCRIPTION
    )
    max_endpoint_move_mm: Annotated[float, Field(gt=0)] | None = Field(
        default=None, description=MAX_ENDPOINT_MOVE_DESCRIPTION
    )

    @field_validator("max_endpoint_move_mm", mode="before")
    @classmethod
    def _endpoint_move_is_finite_positive(cls, value):
        return validate_tolerance_mm(value)

    # DEV-077/R01: rewrite accepted endpoint pairs to one shared point before
    # submission (rectangles/polylines and two arcs are refused). The receipt
    # publishes entity A/B, gap and shift for every snapped pair.
    snap_endpoints: bool = False

    dimensions: list[SketchDimension] = []
    constraints: list[SketchConstraint] = []
    dimensioning: Literal["auto", "autodim", "coordinates"] = Field(
        default="auto", description=SKETCH_DIMENSIONING_DESCRIPTION
    )
    # DEV-077/R01: the analytic contour preflight scale. Omitted keeps the
    # published 1e-4 mm diagnostic; an explicit value is the only one used for
    # closure, near-tolerance and open-end reporting. It never changes the
    # native solver's own epsilon.
    closure_tolerance_mm: Annotated[float, Field(gt=0)] | None = None

    @field_validator("closure_tolerance_mm", mode="before")
    @classmethod
    def _closure_tolerance_is_finite_positive(cls, value):
        return _closure_tolerance(value)

    # FEAT-010/BUG-049: optional post-solve fidelity gate. Omitted keeps the
    # mode defaults (coordinates 1e-5 mm rejection, autodim 1e-3 mm warning);
    # an explicit value forces the threshold. bool/NaN/Inf/0/negative rejected.
    geometry_tolerance_mm: Annotated[float, Field(gt=0)] | None = None

    @field_validator("geometry_tolerance_mm", mode="before")
    @classmethod
    def _tolerance_is_finite_positive(cls, value):
        # pydantic lax mode would coerce bool to float; the contract rejects it.
        return validate_tolerance_mm(value)

    @model_validator(mode="after")
    def entities_unique(self):
        if self.dimensioning == "coordinates":
            if self.dimensions or self.constraints:
                raise ValueError(
                    "Coordinate dimensioning cannot be combined with supplied dimensions/constraints"
                )
            supported = {
                "line",
                "centerline",
                "rectangle",
                "rounded_rectangle",
                "slot",
                "polyline",
                "circle",
                "arc",
                "ellipse",
            }
            unsupported = [
                entity
                for entity in self.entities
                if entity.type not in supported and not isinstance(entity, BSpline)
            ]
            if unsupported:
                named = ", ".join(f"{entity.name} ({entity.type})" for entity in unsupported)
                spline = next(
                    (entity.name for entity in unsupported if entity.type == "spline"), None
                )
                hint = ""
                if spline is not None:
                    hint = (
                        f" It cannot hold interpolating spline {spline}: Creo's standard point "
                        "references expose no internal interpolation-point index. Use "
                        "dimensioning='autodim' with an explicit geometry_tolerance_mm such as "
                        "0.001 instead; every input point is still measured and an over-tolerance "
                        "solve is refused. Do not reuse those points as b_spline control points "
                        "(that changes the curve)."
                    )
                raise ValueError(
                    "Coordinate dimensioning supports line/centerline/rectangle/"
                    "rounded_rectangle/slot/polyline/circle/arc/ellipse and exact b_spline; it "
                    f"does not support: {named}." + hint
                )
        names = [e.name for e in self.entities]
        if len(names) != len(set(names)):
            raise ValueError("Sketch entity names must be unique")
        if sum(e.type == "centerline" for e in self.entities) > 1:
            raise ValueError("One revolve centerline is supported per sketch")
        expanded = []
        for entity in self.entities:
            if entity.type == "rectangle":
                expanded += [entity.name + "_" + str(i) for i in range(4)]
            elif entity.type == "rounded_rectangle":
                expanded += [entity.name + "_" + str(i) for i in range(8)]
            elif entity.type == "slot":
                expanded += [entity.name + "_" + str(i) for i in range(4)]
            elif entity.type == "polyline":
                expanded += [
                    entity.name + "_" + str(i)
                    for i in range(len(entity.points) - 1 + int(entity.closed))
                ]
            elif isinstance(entity, BSpline) and entity.approximation_segments is not None:
                expanded += [
                    entity.name + "_" + str(i) for i in range(entity.approximation_segments)
                ]
            else:
                expanded.append(entity.name)
        if len(expanded) != len(set(expanded)):
            raise ValueError("Expanded sketch entity names collide")
        for item in [*self.dimensions, *self.constraints]:
            for ref in item.refs:
                if ref.entity not in expanded:
                    raise ValueError(f"Unknown sketch entity reference: {ref.entity}")
        if len({d.name for d in self.dimensions}) != len(self.dimensions):
            raise ValueError("Dimension names must be unique")
        return self


class AirfoilProfile(StrictModel):
    chord: Positive
    thickness_ratio: Annotated[float, Field(ge=0.01, le=0.4)] = 0.12
    twist_deg: Annotated[float, Field(ge=-180, le=180)] = 0
    origin: Point2 = [0, 0]
    pivot_fraction: Annotated[float, Field(ge=0, le=1)] = 0.25
    points_per_side: Annotated[int, Field(ge=9, le=100)] = 41


class AirfoilValues(StrictModel):
    chord: Positive | None = None
    thickness_ratio: Annotated[float, Field(ge=0.01, le=0.4)] | None = None
    twist_deg: Annotated[float, Field(ge=-180, le=180)] | None = None
    origin: Point2 | None = None
    pivot_fraction: Annotated[float, Field(ge=0, le=1)] | None = None


class AirfoilStation(AirfoilProfile):
    offset: float


class AirfoilSketchOp(StrictModel):
    op: Literal["airfoil_sketch"]
    label: Label
    plane: Literal["XY", "XZ", "YZ"] | dict[str, Any] = "XY"
    offset: float = 0
    profile: AirfoilProfile


class AirfoilUpdateOp(StrictModel):
    op: Literal["update_airfoil"]
    sketch: Label
    values: AirfoilValues

    @model_validator(mode="after")
    def nonempty(self):
        if not self.values.model_dump(exclude_none=True):
            raise ValueError("At least one airfoil parameter must be supplied")
        return self


def _closure_tolerance(value: Any) -> Any:
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(float(value))
        or float(value) <= 0
    ):
        raise ValueError("closure_tolerance_mm must be a finite positive number of millimeters")
    return float(value)


class SketchGeometryOp(_SketchWeldInput):
    op: Literal["update_sketch_geometry"]
    sketch: Label
    entities: Annotated[list[Entity], Field(min_length=1, max_length=500)]
    # FEAT-039/W01: the endpoint weld policy. The create and the update
    # entry share one definition, so the same request means the same thing
    # on both paths. "report" only reports the pairing evidence, "reject"
    # refuses a profile whose endpoints could be welded, and "weld" prepares
    # pairs for the native worker.
    endpoint_policy: Literal["report", "reject", "weld"] = Field(
        default="report", description=ENDPOINT_POLICY_DESCRIPTION
    )
    max_endpoint_move_mm: Annotated[float, Field(gt=0)] | None = Field(
        default=None, description=MAX_ENDPOINT_MOVE_DESCRIPTION
    )

    @field_validator("max_endpoint_move_mm", mode="before")
    @classmethod
    def _endpoint_move_is_finite_positive(cls, value):
        return validate_tolerance_mm(value)

    # Same rewrite contract as SketchOp; both entries share one definition.
    snap_endpoints: bool = False

    dimensioning: Literal["auto", "autodim", "coordinates"] = Field(
        default="auto", description=SKETCH_DIMENSIONING_DESCRIPTION
    )
    # Same analytic contour scale as SketchOp; both entries share one meaning.
    closure_tolerance_mm: Annotated[float, Field(gt=0)] | None = None

    @field_validator("closure_tolerance_mm", mode="before")
    @classmethod
    def _closure_tolerance_is_finite_positive(cls, value):
        return _closure_tolerance(value)

    # Same fidelity contract as SketchOp; both entries share one definition.
    geometry_tolerance_mm: Annotated[float, Field(gt=0)] | None = None

    @field_validator("geometry_tolerance_mm", mode="before")
    @classmethod
    def _tolerance_is_finite_positive(cls, value):
        return validate_tolerance_mm(value)

    @model_validator(mode="after")
    def supported_entities(self):
        if any(
            e.type
            not in {
                "line",
                "centerline",
                "polyline",
                "rectangle",
                "circle",
                "arc",
                "ellipse",
                "spline",
            }
            for e in self.entities
        ):
            raise ValueError(
                "In-place editing supports line, centerline, polyline, rectangle, circle, arc, "
                "ellipse and spline; b_spline is creation-only (recreate the sketch to change "
                "its degree, knots or weights)"
            )
        SketchOp(
            op="sketch", label="replacement", entities=self.entities, dimensioning=self.dimensioning
        )
        return self


class FeatureGroupOp(StrictModel):
    op: Literal["feature_group"]
    label: Label
    features: Annotated[list[str | int], Field(min_length=1, max_length=200)]
    include_between: bool = False
    include_support_planes: bool = True


class ReorderOp(StrictModel):
    op: Literal["reorder_features"]
    features: Annotated[list[str | int], Field(min_length=1, max_length=200)]
    before: str | int | None = None
    after: str | int | None = None

    @model_validator(mode="after")
    def one_position(self):
        if (self.before is None) == (self.after is None):
            raise ValueError("Supply exactly one of before or after")
        return self


class AxisPatternOp(StrictModel):
    op: Literal["axis_pattern"]
    label: Label
    leader: str | int
    axis: PatternAxis
    count: Annotated[int, Field(ge=2, le=360)] = 2
    increment_deg: Annotated[float, Field(gt=-360, le=360)] = 180
    regen_method: Literal["general", "varying", "identical"] = Field(
        default="general",
        description=(
            "Creo pattern regeneration method (BUG-211/BUG-230): 'general' (default) "
            "boolean-merges intersecting instances with the model; 'varying' allows size "
            "variation but instances may not intersect; 'identical' skips geometry "
            "intersection and produces non-manifold overlapping shells (~count*volume) "
            "if instances intersect each other — always use 'general' when instances overlap."
        ),
    )

    @model_validator(mode="after")
    def nonzero_angle(self):
        if abs(self.increment_deg) < 1e-8:
            raise ValueError("Pattern angular increment must be nonzero")
        return self


NON_SOLID_PATTERN_LEADER_OPS = frozenset(
    {
        "sketch",
        "airfoil_sketch",
        "datum_plane",
        "datum_axis",
        "datum_csys",
        "datum_points",
    }
)


def validate_linear_pattern_leaders(
    operations: list[dict[str, Any]],
    aliases: dict[str, Any] | None = None,
) -> None:
    """BUG-169: reject linear_pattern leaders known to be sketches or datums before any job.

    Patterning a sketch or datum silently creates zero-volume instances in Creo.
    Same-plan labels are checked in order alongside existing model ``aliases``;
    numeric feature IDs and anything not resolved here are checked natively via
    ``ProFeatureTypeGet`` and ``ProFeatureGeomitemVisit``.
    """
    known_ops: dict[str, str] = {}
    if isinstance(aliases, dict):
        for name, meta in aliases.items():
            if isinstance(name, str) and isinstance(meta, dict) and isinstance(meta.get("op"), str):
                known_ops[name.lower()] = meta["op"]
    for index, operation in enumerate(operations):
        kind = operation.get("op")
        if kind == "linear_pattern":
            leader = operation.get("leader")
            if isinstance(leader, str):
                leader_op = known_ops.get(leader.lower())
                if leader_op in NON_SOLID_PATTERN_LEADER_OPS:
                    raise ValueError(
                        f"operations[{index}].leader: LINEAR_PATTERN_NON_SOLID_LEADER: "
                        f"linear_pattern leader {leader!r} resolves to a {leader_op!r} feature, "
                        "which has no solid geometry; reference the solid feature (such as "
                        "extrude, hole, sweep, or feature_group) instead of its predecessor "
                        "sketch or datum"
                    )
        label = operation.get("label")
        if isinstance(label, str) and isinstance(kind, str):
            known_ops[label.lower()] = kind


class LinearPatternOp(StrictModel):
    """DEV-089 T6b: native direction pattern (translation, spacing, instances).

    ``direction`` is a unit vector in model coordinates; ``spacing`` is the
    centre-to-centre distance in mm and ``count`` includes the leader. ``flip``
    only reverses the direction. The native side binds the vector to a real
    model direction reference (a straight edge first, then a planar face) and
    publishes which reference it used.
    """

    op: Literal["linear_pattern"]
    label: Label
    leader: str | int
    direction: Point3
    spacing: Annotated[float, Field(gt=0, le=100000)]
    count: Annotated[int, Field(ge=2, le=360)] = 2
    flip: StrictBool = False

    @field_validator("spacing", mode="before")
    @classmethod
    def real_spacing(cls, value: Any) -> Any:
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ValueError("linear_pattern spacing must be a numeric mm length")
        return value

    @field_validator("direction", mode="before")
    @classmethod
    def unit_direction(cls, value: Any) -> Any:
        if not isinstance(value, list) or len(value) != 3:
            raise ValueError("linear_pattern direction must be an [x,y,z] vector")
        for component in value:
            if isinstance(component, bool) or not isinstance(component, (int, float)):
                raise ValueError("linear_pattern direction components must be numbers")
            if not math.isfinite(component):
                raise ValueError("linear_pattern direction components must be finite")
        length = math.sqrt(sum(component * component for component in value))
        if abs(length - 1.0) > 1e-6:
            raise ValueError(
                "linear_pattern direction must be a unit vector in model coordinates "
                f"(received length {length:.12g})"
            )
        return [float(component) for component in value]


def equivalent_rotation_deg(value: float) -> float:
    """Map an angle into (-180, 180] so a rejected request can name the usable value."""
    angle = math.fmod(value, 360.0)
    if angle <= -180.0:
        angle += 360.0
    elif angle > 180.0:
        angle -= 360.0
    return angle


def _check_rotation(rotation: list[float]) -> None:
    """BUG-111: the kernel is usable inside (-180, 180]; refuse anything else early.

    The old +/-360 bound let 225 deg through to a bare ``-1``. The message names
    the equivalent angle instead of silently rewriting the request.
    """
    for axis, value in enumerate(rotation):
        if abs(value) > 180:
            raise ValueError(
                f"rotation[{axis}]={value:g} deg is outside the supported range of "
                f"-180..180 deg; use the equivalent {equivalent_rotation_deg(value):g} deg"
            )


class GeometryTransformOp(StrictModel):
    op: Literal["geometry_transform"]
    label: Label
    references: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=100)]
    translation: Point3 = [0, 0, 0]
    rotation: Point3 = [0, 0, 0]
    coordinate_system: dict[str, Any] = {"kind": "default_csys"}
    keep_original: bool = False

    @model_validator(mode="after")
    def valid_transform(self):
        if all(abs(v) < 1e-9 for v in self.translation + self.rotation):
            raise ValueError("At least one translation/rotation must be nonzero")
        kinds = {r.get("kind") for r in self.references}
        if "body" in kinds and kinds != {"body"}:
            raise ValueError("Body and quilt/datum transformations cannot be mixed")
        if not kinds <= {
            "body",
            "quilt",
            "quilt_feature",
            "curve",
            "axis",
            "point",
            "csys",
            "datum_feature",
            "datum_axis_feature",
            "datum_csys_feature",
            "datum_point_feature",
        }:
            raise ValueError("Transform accepts whole bodies or supported quilts/datums/curves")
        if self.coordinate_system.get("kind") not in {"default_csys", "csys", "datum_csys_feature"}:
            raise ValueError("Transformation frame must be a coordinate system")
        if any(abs(v) > 100000 for v in self.translation):
            raise ValueError("Translation is outside the supported range")
        _check_rotation(self.rotation)
        return self


class TransformUpdateOp(StrictModel):
    op: Literal["set_geometry_transform"]
    feature: Label
    translation: Point3
    rotation: Point3

    @model_validator(mode="after")
    def bounded_values(self):
        if any(abs(v) > 100000 for v in self.translation):
            raise ValueError("Translation is outside the supported range")
        _check_rotation(self.rotation)
        return self


class ExtrudeScope(StrictModel):
    """B4/F08: optional cut scope. Shape only; ``f08_contract`` owns the rules."""

    kind: Literal["bodies"]
    body_ids: Annotated[list[int], Field(min_length=1, max_length=100)]


class SketchRegionSelector(StrictModel):
    """P1/FEAT-069 + FEAT-083 + FEAT-092: one closed region of an earlier sketch.

    Selects one closed loop by ``signature_yz_mm`` (boundary endpoint pairs), by
    ``interior_point_yz_mm`` (a 2D ``[y, z]`` point inside the desired loop,
    evaluated against exact sampled lines, arcs and B-splines), by both
    together (using the interior point to disambiguate loops sharing endpoints),
    or by ``closed_chain`` (an ordered sequence of ``{"geo": i, "reversed": bool}``,
    ``{"spline": j, "reversed": bool}``, or ``{"entity": name, "reversed": bool}``
    items referencing the source sketch entities directly).
    ``frame`` is the sketch's local-to-world basis (``origin + u*xdir + v*ydir``);
    it may be omitted for a named YZ plane or when ``closed_chain`` is used.
    """

    signature_yz_mm: str | None = None
    interior_point_yz_mm: list[float] | None = None
    closed_chain: Annotated[list[dict[str, Any]], Field(min_length=2, max_length=64)] | None = None
    frame: dict[str, Any] | None = None
    tolerance_mm: Annotated[float, Field(gt=0, le=10)] | None = None

    @field_validator("closed_chain", mode="before")
    @classmethod
    def closed_chain_valid(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, (list, tuple)):
            raise ValueError("region.closed_chain must be a list of segment selectors")
        normalized: list[dict[str, Any]] = []
        for idx, item in enumerate(value):
            if not isinstance(item, dict):
                raise ValueError(f"region.closed_chain[{idx}] must be an object")
            allowed = {"geo", "spline", "entity", "reversed"}
            extra = set(item) - allowed
            if extra:
                raise ValueError(f"region.closed_chain[{idx}] has unknown fields: {sorted(extra)}")
            keys = [k for k in ("geo", "spline", "entity") if k in item and item[k] is not None]
            if len(keys) != 1:
                raise ValueError(
                    f"region.closed_chain[{idx}] requires exactly one of 'geo', 'spline', or 'entity'"
                )
            key = keys[0]
            raw_ref = item[key]
            if key in ("geo", "spline"):
                if isinstance(raw_ref, bool) or not isinstance(raw_ref, int) or raw_ref < 0:
                    raise ValueError(
                        f"region.closed_chain[{idx}].{key} must be a nonnegative integer"
                    )
            else:
                if not isinstance(raw_ref, str) or not raw_ref.strip():
                    raise ValueError(
                        f"region.closed_chain[{idx}].entity must be a non-empty string"
                    )
            rev = item.get("reversed", False)
            if type(rev) is not bool:
                raise ValueError(f"region.closed_chain[{idx}].reversed must be true or false")
            normalized.append({key: raw_ref, "reversed": rev})
        return normalized

    @field_validator("signature_yz_mm")
    @classmethod
    def signature_parses(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, str):
            raise ValueError("region.signature_yz_mm must be a string")
        try:
            _region_selection.parse_region_signature(value)
        except ValueError as error:
            raise ValueError(f"region.signature_yz_mm is not usable: {error}") from None
        return value

    @field_validator("interior_point_yz_mm", mode="before")
    @classmethod
    def interior_point_valid(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            raise ValueError("region.interior_point_yz_mm must be [y, z]")
        parsed: list[float] = []
        for idx, item in enumerate(value):
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise ValueError(f"region.interior_point_yz_mm[{idx}] must be a finite number")
            num = float(item)
            if not math.isfinite(num):
                raise ValueError(f"region.interior_point_yz_mm[{idx}] must be finite")
            parsed.append(num)
        return parsed

    @model_validator(mode="after")
    def require_selector_mode(self):
        if self.closed_chain is not None:
            if self.signature_yz_mm is not None or self.interior_point_yz_mm is not None:
                raise ValueError(
                    "region.closed_chain cannot be combined with signature_yz_mm or "
                    "interior_point_yz_mm"
                )
            return self
        if self.signature_yz_mm is None and self.interior_point_yz_mm is None:
            raise ValueError(
                "region requires at least one of signature_yz_mm, interior_point_yz_mm, or "
                "closed_chain"
            )
        return self


class ExtrudeOp(StrictModel):
    op: Literal["extrude"]
    label: Label
    sketch: SketchRef
    #: FEAT-069/P1: select one closed region of an earlier sketch instead of
    #: consuming the whole sketch. Expanded into a derived sketch before the
    #: plan reaches the worker; ``sketch`` must then be the source label string.
    region: SketchRegionSelector | None = None
    #: BUG-221: depth_type/direction/depth carry their coupling in the schema
    #: so a client learns "through_all is cut-only" and "symmetric depth is the
    #: total length" from tools/list instead of from a refused plan.
    depth: Positive = Field(
        default=1,
        description=(
            "Blind extrusion length in mm along direction (ignored by through_all). With "
            "direction='symmetric' this is the TOTAL length: depth/2 on each side of the "
            "sketch plane."
        ),
    )
    #: FEAT-093: optional blind depth in mm along the opposite of ``direction``
    #: (PRO_EXT_DEPTH_FROM_BLIND) for two-sided asymmetric extrusions.
    depth2: Positive | None = Field(
        default=None,
        description=(
            "Optional blind length in mm along the opposite of direction for a two-sided "
            "asymmetric blind extrusion; blind only and not with direction='symmetric' "
            "(use depth as the total length there)."
        ),
    )
    mode: Literal["add", "cut", "surface"] = Field(
        default="add",
        description=(
            "add joins the extrusion to the model, cut removes it, surface creates a quilt. "
            "depth_type='through_all' is supported for cut only."
        ),
    )
    direction: Literal["positive", "negative", "symmetric"] = Field(
        default="positive",
        description=(
            "positive/negative extrude along/opposite the sketch-plane normal (see SketchOp "
            "offset: on XZ 'positive' moves toward smaller Y); symmetric extrudes depth/2 to "
            "each side, so depth is the total length. A through_all cut with symmetric pierces "
            "both directions."
        ),
    )
    #: BUG-240 / gap 5.8: higher-level direction semantics. The native executor
    #: measures the material extent along the sketch normal before creating the
    #: cut and flips the sign so the cut travels into the existing material, so
    #: the caller no longer has to derive the face normal by hand.
    into_material: bool = Field(
        default=False,
        description=(
            "cut only: measure the existing solid's extent along the sketch normal and cut into "
            "the material, overriding direction. The measured interval and the applied sign are "
            "published in the operation result as cut_direction. Refused when the solid cannot be "
            "measured, and it is the recipe for 'sketch on a face, cut into the part'."
        ),
    )
    both_sides: bool = Field(
        default=False,
        description=(
            "Alias for direction='symmetric': depth is the total length, depth/2 on each side. "
            "When both_sides=true you may omit direction; combining it with an explicit "
            "positive/negative direction is refused. It is the natural-language 'both sides' "
            "recipe and does not depend on the material side."
        ),
    )
    depth_type: Literal["blind", "through_all"] = Field(
        default="blind",
        description=(
            "blind uses depth (and optional depth2); through_all is supported for cuts only "
            "(mode='cut') and ignores depth. An add or surface extrusion with through_all is "
            "refused before any job exists: use blind with the known total length, or "
            "direction='symmetric' with depth equal to the total length for a both-sides boss."
        ),
    )
    new_body: bool = False
    thin: float | None = Field(default=None, gt=0)
    scope: ExtrudeScope | None = None
    #: FEAT-107 / BUG-226: native extrude draft/taper angle in degrees (PRO_E_EXT_COMP_DRFT_ANG).
    draft_angle: Annotated[float, Field(gt=-85, lt=85)] | None = Field(
        default=None,
        description=(
            "Native extrude draft/taper angle in degrees (blind solid add/cut only, neutral plane = "
            "sketch plane). Positive angles flare OUTWARD; negative angles taper INWARD. Each wall "
            "offsets by delta = effective_depth * tan(|draft_angle|) (effective_depth = depth/2 for "
            "direction='symmetric'), so full width/diameter changes by 2*delta and half-width/radius "
            "changes by delta. For an ellipse (semi-axes a, b), inward offset self-intersects once "
            "delta reaches the minimum radius of curvature min(a,b)^2 / max(a,b). A negative angle "
            "that collapses the section is rejected pre-submission with DRAFT_COLLAPSES_SECTION."
        ),
    )
    #: FEAT-106 / BUG-229: opt-in polyline approximation segment count for b_spline entities
    #: when mode='cut', expanded into a derived sketch before dispatch.
    b_spline_cut_approximation_segments: Annotated[int, Field(ge=2, le=199)] | None = Field(
        default=None,
        description=(
            "Opt-in polyline approximation segment count (2-199, typical 24-64) for b_spline "
            "entities when mode='cut'. Creo can report zero material removal on exact closed "
            "B-spline cuts; set this to expand B-splines into a sampled polyline derived sketch "
            "before dispatch without silently altering exact-spline default behavior."
        ),
    )
    #: FEAT-108: declarative plan-level symmetry mirror about a principal plane
    #: ('XY', 'XZ', or 'YZ'), expanded into a mirrored sketch + extrude pair.
    mirror_plane: Literal["XY", "XZ", "YZ"] | None = None

    @model_validator(mode="after")
    def through_cut(self):
        if self.both_sides:
            if self.into_material:
                raise ValueError(
                    "both_sides and into_material are different direction semantics: both_sides "
                    "cuts depth/2 to each side, into_material picks the side with material. Keep "
                    "one of them"
                )
            if "direction" in self.model_fields_set and self.direction != "symmetric":
                raise ValueError(
                    "both_sides=true already selects direction='symmetric'; omit direction "
                    "instead of passing a conflicting positive/negative value"
                )
            self.direction = "symmetric"
        if self.into_material:
            if self.mode != "cut":
                raise ValueError(
                    "into_material is supported for cuts only (mode='cut'); an add extrusion has "
                    "no existing material to cut into"
                )
            if self.direction == "symmetric":
                raise ValueError(
                    "into_material picks one material side; it cannot be combined with "
                    "direction='symmetric' (use both_sides=true for a two-sided cut)"
                )
        if self.depth_type == "through_all" and self.mode != "cut":
            # BUG-221: keep the historical prefix (tests and clients match it)
            # and add the rewrite the client needs.
            raise ValueError(
                "through_all is supported for cuts only (mode='cut'); for an add or surface "
                "extrusion use depth_type='blind' with the known total length, or "
                "direction='symmetric' with depth equal to the total length for a "
                "both-sides boss"
            )
        if self.draft_angle is not None:
            if self.mode == "surface":
                raise ValueError("draft_angle is supported for solid add/cut extrusions only")
            if self.depth_type == "through_all":
                raise ValueError("draft_angle requires depth_type='blind'")
            if self.thin is not None:
                raise ValueError("draft_angle cannot be combined with thin extrude")
        if self.b_spline_cut_approximation_segments is not None and self.mode != "cut":
            raise ValueError("b_spline_cut_approximation_segments is only valid when mode='cut'")
        if self.depth2 is not None:
            if self.depth_type != "blind":
                raise ValueError("depth2 requires depth_type='blind'")
            if self.direction == "symmetric":
                raise ValueError(
                    "depth2 cannot be combined with direction='symmetric'; use "
                    "direction='positive' or 'negative' with depth and depth2, or "
                    "direction='symmetric' with total depth alone"
                )
        if self.region is not None:
            if not isinstance(self.sketch, str):
                raise ValueError(
                    "region requires the source sketch to be named by its label string; "
                    "a numeric sketch id cannot be matched against an earlier plan sketch"
                )
            if self.mode == "surface":
                raise ValueError(
                    "region applies to a solid add/cut extrusion; a surface extrude has "
                    "no material to remove"
                )
        return self


REVOLVE_FULL_CIRCLE_CLAMP_DEG = 1e-3


class RevolveOp(StrictModel):
    op: Literal["revolve"]
    label: Label
    sketch: SketchRef
    angle: float | None = None
    angle_rad: Annotated[float | None, Field(default=None, exclude=True)] = None
    angle_clamped_from_deg: float | None = None
    mode: Literal["add", "cut", "surface"] = "add"
    direction: Literal["positive", "negative", "symmetric"] = "positive"
    axis: RevolveAxis | None = None
    new_body: bool = False
    thin: float | None = Field(default=None, gt=0)

    @field_validator("angle", "angle_rad", "angle_clamped_from_deg", mode="before")
    @classmethod
    def _reject_bool_angle(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("Revolve angle must be a finite positive number, not a boolean")
        return value

    @model_validator(mode="after")
    def _normalize_angle(self):
        if self.angle is not None and self.angle_rad is not None:
            raise ValueError(
                "Provide either angle (degrees) or angle_rad (radians) for revolve, not both"
            )
        if self.angle_rad is not None:
            if not math.isfinite(self.angle_rad) or self.angle_rad <= 0:
                raise ValueError("Revolve angle_rad must be a finite positive number of radians")
            deg = math.degrees(self.angle_rad)
        elif self.angle is not None:
            if not math.isfinite(self.angle) or self.angle <= 0:
                raise ValueError("Revolve angle must be a finite positive number of degrees")
            deg = float(self.angle)
        else:
            deg = 360.0
        if deg > 360.0:
            if deg <= 360.0 + REVOLVE_FULL_CIRCLE_CLAMP_DEG:
                self.angle_clamped_from_deg = deg
                deg = 360.0
            else:
                raise ValueError(
                    f"Revolve angle {deg:.6g} deg exceeds 360 deg "
                    f"(full-circle clamp tolerance is {REVOLVE_FULL_CIRCLE_CLAMP_DEG:g} deg)"
                )
        self.angle = deg
        return self


class Counterbore(StrictModel):
    diameter: Positive
    depth: Positive


class Countersink(StrictModel):
    diameter: Positive
    angle: Annotated[float, Field(gt=0, lt=180)]


class StandardHoleSpec(StrictModel):
    """FEAT-035 frozen shape: a table row plus a usable thread depth.

    ``fastener_id`` is the installed hole chart's own name for the row
    ("M6x1"). It is optional here because the resolver supplies it; a caller
    value is only accepted when it matches the frozen table row.
    """

    series: str
    size: str
    thread_depth: Annotated[float, Field(gt=0)]
    fastener_id: str | None = None
    nominal_diameter_mm: float | None = None
    tap_drill_mm: float | None = None
    thread_depth_limit_mm: float | None = None

    @field_validator("series", "size", "fastener_id", mode="before")
    @classmethod
    def table_name(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("standard hole series and size are table names, not booleans")
        if not isinstance(value, str) or not value.strip():
            raise ValueError("standard hole series and size must not be empty")
        text = value.strip()
        if text in {".", ".."} or "/" in text or "\\" in text or ":" in text:
            raise ValueError("standard hole series and size must be table names, not paths")
        return text

    @field_validator("thread_depth", mode="before")
    @classmethod
    def thread_depth_is_finite(cls, value: Any) -> Any:
        # A bool is an int in Python and Inf passes a plain gt=0 bound; both
        # would otherwise become a hole depth instead of a refused request.
        if isinstance(value, bool):
            raise ValueError("standard hole thread depth must be a number, not a boolean")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError("standard hole thread depth must be finite")
        return value


class HoleOp(StrictModel):
    op: Literal["hole"]
    label: Label
    placement: dict[str, Any]
    reference1: dict[str, Any]
    reference2: dict[str, Any]
    offset1: float = 0
    offset2: float = 0
    diameter: Positive | None = None
    depth: Positive | None = None
    flip: bool = False
    counterbore: Counterbore | None = None
    countersink: Countersink | None = None
    standard: StandardHoleSpec | None = None

    @model_validator(mode="after")
    def hole_options_valid(self):
        if self.counterbore is not None and self.countersink is not None:
            raise ValueError("counterbore and countersink are mutually exclusive")
        if self.standard is not None:
            if self.counterbore is not None or self.countersink is not None:
                raise ValueError(
                    "standard threaded holes cannot be combined with counterbore or countersink"
                )
            self._check_standard_hole()
            return self
        if self.diameter is None:
            raise ValueError("a hole without standard requires diameter")
        self._check_plain_hole(self.diameter)
        return self

    def _check_plain_hole(self, diameter: float) -> None:
        if self.counterbore is not None:
            if self.counterbore.diameter <= diameter:
                raise ValueError("counterbore diameter must exceed hole diameter")
            if self.depth is not None and self.counterbore.depth >= self.depth:
                raise ValueError("counterbore depth must be less than blind hole depth")
        if self.countersink is not None:
            if self.countersink.diameter <= diameter:
                raise ValueError("countersink diameter must exceed hole diameter")
            sink_depth = (self.countersink.diameter - diameter) / (
                2 * math.tan(math.radians(self.countersink.angle / 2))
            )
            if self.depth is not None and sink_depth >= self.depth:
                raise ValueError("countersink cone must be shallower than blind hole depth")

    def _check_standard_hole(self) -> None:
        assert self.standard is not None
        row = resolve_standard_hole(self.standard.series, self.standard.size)
        if "fastener_id" not in row:
            raise ValueError(
                f"standard hole {row['series']} {row['size']} has no hole-chart fastener id"
            )
        if self.standard.fastener_id not in (None, row["fastener_id"]):
            raise ValueError(
                f"standard hole {row['series']} {row['size']} fastener id is "
                f"{row['fastener_id']!r}, not {self.standard.fastener_id!r}"
            )
        if self.standard.tap_drill_mm is not None and (
            abs(self.standard.tap_drill_mm - row["tap_drill_diameter_mm"]) > 1e-9
        ):
            raise ValueError(
                f"standard hole {row['series']} {row['size']} tap drill is "
                f"{row['tap_drill_diameter_mm']} mm, not {self.standard.tap_drill_mm} mm"
            )
        if self.standard.nominal_diameter_mm is not None and (
            abs(self.standard.nominal_diameter_mm - row["nominal_diameter_mm"]) > 1e-9
        ):
            raise ValueError(
                f"standard hole {row['series']} {row['size']} nominal diameter is "
                f"{row['nominal_diameter_mm']} mm, not {self.standard.nominal_diameter_mm} mm"
            )
        if self.standard.thread_depth_limit_mm is not None and (
            abs(self.standard.thread_depth_limit_mm - row["thread_depth_limit_mm"]) > 1e-9
        ):
            raise ValueError(
                f"standard hole {row['series']} {row['size']} thread depth limit is "
                f"{row['thread_depth_limit_mm']} mm, not "
                f"{self.standard.thread_depth_limit_mm} mm"
            )
        if self.diameter is not None and (abs(self.diameter - row["nominal_diameter_mm"]) > 1e-9):
            raise ValueError(
                f"standard hole {row['series']} {row['size']} has a nominal diameter of "
                f"{row['nominal_diameter_mm']} mm, but diameter is {self.diameter} mm"
            )
        if self.standard.thread_depth > row["thread_depth_limit_mm"]:
            raise ValueError(
                f"thread depth {self.standard.thread_depth} mm exceeds the "
                f"{row['series']} {row['size']} table limit of "
                f"{row['thread_depth_limit_mm']} mm"
            )
        if self.depth is None:
            raise ValueError(
                "a standard threaded hole requires an explicit depth: the usable thread must "
                "stay strictly inside the drilled tip depth"
            )
        tip_depth = self.depth + tip_cone_height_mm(row["tap_drill_diameter_mm"])
        if self.standard.thread_depth >= tip_depth:
            raise ValueError(
                f"thread depth {self.standard.thread_depth} mm must be strictly inside the "
                f"{row['series']} {row['size']} tip depth {tip_depth:.4f} mm"
            )


class RoundOp(StrictModel):
    op: Literal["round"]
    label: Label
    size: Annotated[
        Positive | None,
        Field(
            default=None,
            description="Constant fillet radius or chamfer leg distance in mm; "
            "round also accepts the radius alias and chamfer the distance alias",
        ),
    ]
    radius: Annotated[
        Positive | None,
        Field(
            default=None,
            exclude=True,
            description="Alias for size when op=round (mm); rejected when size is also given",
        ),
    ]
    distance: Annotated[
        Positive | None,
        Field(
            default=None,
            exclude=True,
            description="Alias for size when op=chamfer (mm); rejected when size is also given",
        ),
    ]
    references: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=100)]
    curvature_continuous: Annotated[
        bool | None,
        Field(
            default=None,
            description="G2 probe (DEV-090): write PRO_ROUND_CURV_CONTINUOUS instead of "
            "PRO_ROUND_CONIC_DISABLE. The 2026-11-16 SDK help documents the value as "
            "'curvature continuous rounds' and does not require CONIC_VALUE/CONIC_DEP_OPT "
            "for it; it stays opt-in until the live probe records acceptance and geometry",
        ),
    ] = None
    expected_round_kind: Annotated[
        Literal["convex", "concave"] | None,
        Field(
            default=None,
            description="Optional assertion (FEAT-091): reject and roll back if measured "
            "round_kind differs",
        ),
    ] = None
    expected_material_delta_sign: Annotated[
        Literal["negative", "positive"] | None,
        Field(
            default=None,
            description="Optional assertion (FEAT-091): reject and roll back if measured "
            "material_delta_mm3 sign differs",
        ),
    ] = None
    reference_mode: Annotated[
        Literal["single_feature", "sequential"] | None,
        Field(
            default=None,
            description=(
                "Multi-reference execution mode (BUG-231): 'single_feature' (default) creates "
                "one round feature with all sets; 'sequential' creates one round feature per "
                "reference in order, avoiding cross-set interaction conflicts while keeping "
                "atomic rollback if any reference fails."
            ),
        ),
    ] = None

    @field_validator("curvature_continuous", mode="before")
    @classmethod
    def real_flag(cls, value: Any) -> Any:
        if value is not None and type(value) is not bool:
            raise ValueError("curvature_continuous must be true or false")
        return value

    @model_validator(mode="after")
    def resolve_size(self):
        # Standalone-tool compatibility: round accepts radius and chamfer accepts
        # distance as an alias for size. Aliases are excluded from serialization,
        # so the native request always carries a single size field.
        alias, other = "radius", "distance"
        if getattr(self, other) is not None:
            raise ValueError(f"op '{self.op}' does not accept '{other}'; use '{alias}' or 'size'")
        if self.size is not None and getattr(self, alias) is not None:
            raise ValueError(f"Provide either '{alias}' or 'size' for op '{self.op}', not both")
        if self.size is None:
            if getattr(self, alias) is None:
                raise ValueError(f"Provide 'size' or '{alias}' for op '{self.op}'")
            self.size = getattr(self, alias)
        if self.expected_round_kind is not None and self.expected_material_delta_sign is not None:
            want_sign = "negative" if self.expected_round_kind == "convex" else "positive"
            if self.expected_material_delta_sign != want_sign:
                raise ValueError(
                    f"expected_round_kind={self.expected_round_kind!r} conflicts with "
                    f"expected_material_delta_sign={self.expected_material_delta_sign!r}"
                )
        # DEV-089 T1: a reference may be a geometric anchor selector instead of
        # a rebuild-unstable id. Validate the frozen selector shape here so the
        # executor never receives a malformed filter.
        geometry_selectors.validate_reference_list(self.references, f"{self.op}.references")
        return self


class ChamferOp(StrictModel):
    """Equal-distance, distance-angle and explicitly referenced two-distance chamfers.

    ``equal_distance`` keeps the historical ``size``/``distance`` payload. In
    ``distance_angle`` the leg distance is measured on ``angle_reference`` (the
    face the angle is taken from) and ``angle_deg`` is the angle between the
    chamfer face and that reference face; the probe that fixes this reading is
    recorded in docs/work-items/DEV-089.md. ``d1_d2`` writes the two explicit
    Creo legs and the SDK-required ``reference_surface`` without inferring a
    face direction from edge or face-pair ordering.
    """

    op: Literal["chamfer"]
    label: Label
    size: Annotated[
        Positive | None,
        Field(
            default=None,
            description="Chamfer leg distance in mm; the distance alias is accepted too",
        ),
    ]
    distance: Annotated[
        Positive | None,
        Field(
            default=None,
            exclude=True,
            description="Alias for size when op=chamfer (mm); rejected when size is also given",
        ),
    ]
    radius: Annotated[
        Positive | None,
        Field(
            default=None,
            exclude=True,
            description="Rejected: a chamfer has no radius; use size or distance",
        ),
    ]
    references: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=100)]
    chamfer_type: Annotated[
        Literal["equal_distance", "distance_angle", "d1_d2"],
        Field(
            default="equal_distance",
            exclude=True,
            description="equal_distance keeps the historical size-only tree; "
            "distance_angle requires angle_deg and angle_reference; d1_d2 requires "
            "distance_1, distance_2 and reference_surface. "
            "Note: excluded from the final native payload (exclude=True) for backward "
            "compatibility; use dump_plan_operations() when round-tripping through "
            "validate_operations() so chamfer_type is preserved.",
        ),
    ]
    angle_deg: Annotated[
        float | None,
        Field(
            default=None,
            description="Angle between the chamfer face and angle_reference in degrees "
            "(distance_angle only)",
        ),
    ]
    angle_reference: Annotated[
        dict[str, Any] | None,
        Field(
            default=None,
            description="Surface the angle is measured from and the leg distance is taken on "
            "(distance_angle only); a face reference such as {kind:'surface',id:N} or a "
            "geometry_selector targeting a surface",
        ),
    ]
    distance_1: Annotated[
        Positive | None,
        Field(
            default=None,
            description="First explicit Creo D1/LEG1 distance in mm (d1_d2 only)",
        ),
    ]
    distance_2: Annotated[
        Positive | None,
        Field(
            default=None,
            description="Second explicit Creo D2/LEG2 distance in mm (d1_d2 only)",
        ),
    ]
    reference_surface: Annotated[
        dict[str, Any] | None,
        Field(
            default=None,
            description="Explicit PRO_E_RNDCH_REFERENCE_SURFACE required by the SDK for d1_d2. "
            "It is never inferred from edge or face-pair order. The installed SDK does not "
            "establish which adjacent face receives D1; swapping distance_1/distance_2 swaps "
            "the two Creo leg values, while the per-face direction remains to be verified on "
            "the target Creo",
        ),
    ]
    propagate: Annotated[
        Literal["single", "chain"] | None,
        Field(
            default=None,
            description="Edge collection propagation mode: 'single' (default, PRO_CURVCOLL_ADD_ONE_INSTR) "
            "selects only the listed edge(s), though Creo's default open-end chamfer transition can "
            "still extend the chamfer plane into a tangent/oblique neighbor face; 'chain' adds "
            "PRO_CURVCOLL_ADD_TANGENT_INSTR to follow the full tangent chain.",
        ),
    ]

    @field_validator("angle_deg", mode="before")
    @classmethod
    def real_angle(cls, value: Any) -> Any:
        if value is not None and (
            isinstance(value, bool) or type(value) not in (int, float) or not math.isfinite(value)
        ):
            raise ValueError("angle_deg must be a finite number of degrees")
        return value

    @model_validator(mode="after")
    def resolve_mode(self):
        if self.radius is not None:
            raise ValueError("op 'chamfer' does not accept 'radius'; use 'distance' or 'size'")
        if self.size is not None and self.distance is not None:
            raise ValueError("Provide either 'distance' or 'size' for op 'chamfer', not both")
        has_two_distance_fields = any(
            value is not None
            for value in (self.distance_1, self.distance_2, self.reference_surface)
        )
        if self.chamfer_type != "d1_d2":
            if has_two_distance_fields:
                raise ValueError(
                    "distance_1/distance_2/reference_surface require chamfer_type='d1_d2'"
                )
            if self.size is None:
                if self.distance is None:
                    raise ValueError("Provide 'size' or 'distance' for op 'chamfer'")
                self.size = self.distance
            geometry_selectors.validate_reference_list(self.references, f"{self.op}.references")
            if self.chamfer_type == "equal_distance":
                if self.angle_deg is not None or self.angle_reference is not None:
                    raise ValueError(
                        "angle_deg/angle_reference require chamfer_type='distance_angle'; an "
                        "equal-distance chamfer is defined by size alone"
                    )
            else:
                if self.angle_deg is None:
                    raise ValueError("chamfer_type='distance_angle' requires angle_deg")
                if not 0 < self.angle_deg < 180:
                    raise ValueError("angle_deg must be between 0 and 180 degrees")
                if self.angle_reference is None:
                    raise ValueError(
                        "chamfer_type='distance_angle' requires angle_reference: the face the "
                        "angle is measured from and the leg distance is taken on"
                    )
                if (
                    isinstance(self.angle_reference, dict)
                    and self.angle_reference.get("kind")
                    == geometry_selectors.GEOMETRY_SELECTOR_KIND
                ):
                    normalized = geometry_selectors.validate_geometry_selector(
                        self.angle_reference, "surface"
                    )
                    if normalized["target"] != "surface":
                        raise ValueError(
                            "chamfer angle_reference geometry_selector must target a surface"
                        )
                    if "coaxial" in normalized:
                        raise ValueError(
                            "chamfer angle_reference cannot use coaxial='any'; it must name one face"
                        )
                    self.angle_reference = normalized
            return self
        if self.size is not None or self.distance is not None:
            raise ValueError("chamfer_type='d1_d2' uses distance_1/distance_2, not size/distance")
        if self.angle_deg is not None or self.angle_reference is not None:
            raise ValueError("angle_deg/angle_reference require chamfer_type='distance_angle'")
        geometry_selectors.validate_reference_list(self.references, f"{self.op}.references")
        if self.distance_1 is None or self.distance_2 is None:
            raise ValueError("chamfer_type='d1_d2' requires distance_1 and distance_2")
        if self.reference_surface is None:
            raise ValueError(
                "chamfer_type='d1_d2' requires reference_surface: the SDK-required "
                "PRO_E_RNDCH_REFERENCE_SURFACE; it is not inferred from reference order"
            )
        if (
            isinstance(self.reference_surface, dict)
            and self.reference_surface.get("kind") == geometry_selectors.GEOMETRY_SELECTOR_KIND
        ):
            normalized = geometry_selectors.validate_geometry_selector(
                self.reference_surface, "surface"
            )
            if normalized["target"] != "surface":
                raise ValueError(
                    "chamfer reference_surface geometry_selector must target a surface"
                )
            if "coaxial" in normalized:
                raise ValueError(
                    "chamfer reference_surface cannot use coaxial='any'; it must name one face"
                )
            self.reference_surface = normalized
        return self


class PlaneOp(StrictModel):
    op: Literal["datum_plane"]
    label: Label
    reference: dict[str, Any]
    offset: float = 0
    angle: float | None = Field(default=None, ge=-360, le=360)
    axis: dict[str, Any] | None = None
    flip: bool = Field(
        default=False,
        strict=True,
        description=(
            "Reverse the created plane's normal without moving it. Applies to offset, "
            "angled and through_points forms; sketches attached later follow the "
            "published normal and v_axis."
        ),
    )

    @model_validator(mode="after")
    def datum_plane_contract(self):
        # BUG-094: a kindless reference reached the native executor as a JSON
        # missing-key error, and an angled plane silently dropped a nonzero offset.
        validate_datum_plane_reference_kind(self.reference, "reference")
        if self.reference.get("kind") == "through_points":
            # FEAT-053: three points fully determine the plane; the angle/axis
            # and offset modes are separate constraint forms and cannot mix in.
            if self.angle is not None:
                raise ValueError(
                    "datum_plane reference {kind:'through_points'} is fully determined by its "
                    "three points and cannot be combined with angle"
                )
            if self.axis is not None:
                raise ValueError(
                    "datum_plane reference {kind:'through_points'} is fully determined by its "
                    "three points and cannot be combined with axis"
                )
            if self.offset != 0:
                raise ValueError(
                    "datum_plane reference {kind:'through_points'} is fully determined by its "
                    "three points and cannot be combined with a nonzero offset"
                )
            return self
        if self.angle is not None:
            if self.offset != 0:
                raise ValueError(
                    "datum_plane cannot combine angle with a nonzero offset: the angled "
                    "constraint silently drops the offset. Submit two explicit datum_plane "
                    "operations - first the angled plane (angle with axis, offset 0), then "
                    "an offset plane measured from it"
                )
            # angle=0 is still the explicit angle mode, so the axis stays required.
            validate_datum_plane_axis(self.axis, "axis")
        return self


class AxisOp(StrictModel):
    op: Literal["datum_axis"]
    label: Label
    references: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=2)]


class ShellOp(StrictModel):
    op: Literal["shell"]
    label: Label
    thickness: Positive
    remove_surfaces: list[dict[str, Any]] = []
    outward: bool = False
    body_id: Annotated[
        int | None,
        Field(
            default=None,
            description=(
                "Optional exact solid body ID from creo_inspect_model bodies[] "
                "(including negative initial body IDs such as -5778). "
                "When omitted, shells Creo's current default body."
            ),
        ),
    ]

    @field_validator("body_id", mode="before")
    @classmethod
    def valid_body_id(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool) or type(value) is not int or value == 0:
            raise ValueError(
                "shell body_id must be a non-zero integer from creo_inspect_model bodies[]"
            )
        if not -2147483648 <= value <= 2147483647:
            raise ValueError("shell body_id must be a 32-bit integer")
        return value


class DimensionValue(StrictModel):
    # DEV-089 T4: a dimension is targeted by its current id, or by the owning
    # feature plus the Creo dimension symbol printed by creo_inspect_model. The
    # symbol form survives rebuilds that renumber dimension ids; it never means
    # another CAD system's "D2" role, and an ambiguous symbol is refused.
    id: int | None = None
    feature: str | int | None = None
    symbol: str | None = None
    value: float
    # FEAT-004 guards: pin what the plan observed so a shifted dimension is
    # refused instead of moved. All three are optional, so old payloads keep
    # their exact behaviour.
    expected_value: float | None = None
    expected_symbol: str | None = None
    expected_owner: str | int | None = None

    @field_validator("value", "expected_value", mode="before")
    @classmethod
    def numeric_value(cls, value: Any) -> Any:
        # bool is an int in Python; True would otherwise become 1.0 mm.
        if isinstance(value, bool):
            raise ValueError("dimension values are numbers of model units, not booleans")
        return value

    @field_validator("id", mode="before")
    @classmethod
    def id_is_a_current_reference(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool) or type(value) is not int or not 0 <= value <= 2147483647:
            raise ValueError(
                "dimension id must be the nonnegative 32-bit integer printed by creo_inspect_model"
            )
        return value

    @field_validator("feature", mode="before")
    @classmethod
    def feature_reference(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            raise ValueError("dimension feature is a feature label or id, not a boolean")
        if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
            value = int(value)
        if type(value) is int:
            if not 0 <= value <= 2147483647:
                raise ValueError("dimension feature ids must be nonnegative 32-bit integers")
            return value
        if isinstance(value, str) and re.fullmatch(_LABEL_PATTERN, value):
            return value
        raise ValueError(
            "dimension feature must be a feature label starting with a lowercase letter "
            "([a-z0-9_], at most 28 characters) or a nonnegative feature id"
        )

    @field_validator("symbol", mode="before")
    @classmethod
    def symbol_text(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("dimension symbol must be a non-empty string such as 'd12'")
        return value

    @model_validator(mode="after")
    def target_form(self):
        has_symbol_form = self.feature is not None or self.symbol is not None
        if self.id is not None and has_symbol_form:
            raise ValueError(
                "A dimension target is either {id,...} or {feature,symbol,...}; mixing them "
                "would leave two possible targets"
            )
        if self.id is None:
            if self.feature is None or self.symbol is None:
                raise ValueError(
                    "A dimension requires either id, or both feature and symbol; "
                    "the symbol is the Creo dimension symbol read from creo_inspect_model"
                )
        return self

    @field_validator("expected_owner", mode="before")
    @classmethod
    def owner_reference(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("expected_owner is a feature id or label, not a boolean")
        if isinstance(value, str) and not value.strip():
            raise ValueError("expected_owner must not be empty")
        return value


class DimensionsOp(StrictModel):
    op: Literal["set_dimensions"]
    values: Annotated[list[DimensionValue], Field(min_length=1, max_length=200)]


class SketchDimensionsOp(StrictModel):
    op: Literal["set_sketch_dimensions"]
    sketch: SketchRef
    values: dict[str, float]


class ParametersOp(StrictModel):
    op: Literal["set_parameters"]
    values: dict[str, float | str | bool | int]

    @model_validator(mode="after")
    def names(self):
        for name, value in self.values.items():
            if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,30}", name):
                raise ValueError(
                    "Parameter names must be 1–31 letters/digits/_ starting with a letter"
                )
            if isinstance(value, str) and len(value) > 80:
                raise ValueError("String parameters support at most 80 characters")
        return self


class RelationsOp(StrictModel):
    op: Literal["set_relations"]
    lines: list[str]

    @model_validator(mode="after")
    def expressions(self):
        allowed = {
            "abs",
            "ceil",
            "floor",
            "sin",
            "cos",
            "tan",
            "asin",
            "acos",
            "atan",
            "atan2",
            "sqrt",
            "exp",
            "ln",
            "log",
            "mod",
            "min",
            "max",
        }
        for line in self.lines:
            if not re.fullmatch(r"\s*[a-zA-Z][a-zA-Z0-9_]*\s*=\s*[a-zA-Z0-9_ .+*/()^,\-]+", line):
                raise ValueError("Relations currently support simple arithmetic assignments")
            for fn in re.findall(r"\b([a-zA-Z][a-zA-Z0-9_]*)\s*\(", line):
                if fn.lower() not in allowed:
                    raise ValueError(f"Unsupported relation function: {fn}")
        return self


class PatternOp(StrictModel):
    op: Literal["dimension_pattern"]
    label: Label
    feature: str | int
    dimension_id: int
    count: Annotated[int, Field(ge=2, le=100)]
    increment: float

    @model_validator(mode="after")
    def nonzero(self):
        if abs(self.increment) < 1e-9:
            raise ValueError("Pattern increment must be nonzero")
        return self


class MirrorOp(StrictModel):
    op: Literal["mirror"]
    label: Label
    plane: dict[str, Any]
    references: list[dict[str, Any]] = []
    keep_original: bool = True

    @model_validator(mode="after")
    def geometry_references(self):
        # BUG-143: PRO_E_MIRROR_REF_ITEMS (ProMirror.h) takes curves, axes,
        # quilts, datum planes, coordinate systems, points or the whole part;
        # PRO_FEATURE items are documented as unsupported since Wildfire 2.0 and
        # hung Creo's main thread twice on 2026-11-21 (10.0.0.0). A feature
        # reference is therefore refused here, before any worker starts.
        allowed = {
            "curve",
            "axis",
            "quilt",
            "quilt_feature",
            "feature",
            "csys",
            "point",
            "part",
            "datum_feature",
            "datum_axis_feature",
            "datum_plane",
        }
        if any(r.get("kind") not in allowed for r in self.references):
            raise ValueError(
                "Mirror accepts curves, axes, quilts, quilt_feature, feature, datum planes, "
                "coordinate systems, points or the whole part."
            )
        if any(r.get("kind") == "part" for r in self.references) and len(self.references) != 1:
            raise ValueError("Whole-part mirror cannot mix reference types")
        return self


# ProSweep.h pro_frame_normal: PRO_FRAME_PIVOT_DIR = 1<<9 ("normal to projection")
PRO_FRAME_PIVOT_DIR_VALUE = 1 << 9


class SweepFrameOptions(StrictModel):
    """Section frame controls (ProSweep.h PRO_E_FRAME_SETUP).

    frame_normal: "origin" (normal to trajectory) | "pivot" (normal to projection,
    requires frame_pivot_direction) | "constant_z" | int. frame_orient: "auto" |
    "constant" (required with "pivot") | "norm_surf" | int. Direction references use
    resolve() specs, e.g. {"kind": "datum_plane", "axis": "z"}.
    """

    frame_normal: int | str | None = None
    frame_orient: int | str | None = None
    frame_user_x: int | str | None = None
    frame_pivot_direction: dict[str, Any] | None = None
    frame_z_direction: dict[str, Any] | None = None
    frame_start_x_direction: dict[str, Any] | None = None

    @model_validator(mode="after")
    def pivot_needs_direction(self):
        normal = self.frame_normal
        if (normal == "pivot" or normal == PRO_FRAME_PIVOT_DIR_VALUE) and (
            self.frame_pivot_direction is None or self.frame_orient not in ("constant", 3)
        ):
            raise ValueError(
                'frame_normal="pivot" requires frame_pivot_direction and frame_orient="constant"'
            )
        return self


class SweepOp(SweepFrameOptions):
    """Constant-section sweep along a trajectory sketch/curve.

    Section coordinate frame (``PRO_FRAME_NORM_ORIGIN`` + ``PRO_FRAME_MIN`` +
    ``PRO_FRAME_DEFAULT_START_X``):
    - ``origin``: trajectory start point.
    - ``normal``: trajectory tangent at the start point.
    - ``u_axis``: projection of global X onto the normal plane (or Y when tangent // X).
    - ``v_axis``: ``normal x u_axis`` (right-handed).
    The exact runtime frame and vertex deviation check are returned in
    ``sweep_geometry``. The automatic frame rotation-minimizes along the path; pass
    ``frame_normal="pivot"`` + ``frame_orient="constant"`` with a pivot axis when the
    section must keep a fixed orientation relative to an axis (threads).
    """

    op: Literal["sweep"]
    label: Label
    trajectory: str | int | list[dict[str, Any]]
    profile: Annotated[list[Entity], Field(min_length=1, max_length=500)]
    dimensions: list[SketchDimension] = []
    constraints: list[SketchConstraint] = []
    mode: Literal["add", "cut", "surface"] = "add"
    new_body: bool = False
    thin: float | None = Field(default=None, gt=0)
    capped: bool = False

    @model_validator(mode="after")
    def profile_valid(self):
        SketchOp(
            label=self.label,
            op="sketch",
            entities=self.profile,
            dimensions=self.dimensions,
            constraints=self.constraints,
        )
        if isinstance(self.trajectory, list) and not self.trajectory:
            raise ValueError("Sweep trajectory cannot be empty")
        return self


class EquationCurveOp(StrictModel):
    op: Literal["datum_curve_equation"]
    label: Label
    equations: Annotated[str, Field(min_length=1, max_length=4000)]
    system: Literal["cylindrical", "cartesian", "spherical"] = "cylindrical"
    param_min: float = 0.0
    param_max: float = 1.0
    reference_csys: dict[str, Any] | None = None

    @model_validator(mode="after")
    def parameter_span(self):
        if not self.param_max > self.param_min:
            raise ValueError("param_max must exceed param_min")
        return self


class HelicalSweepOp(SweepFrameOptions):
    op: Literal["helical_sweep"]
    label: Label
    radius: Positive
    pitch: Positive
    length: Positive
    start_z: float = 0.0
    hand: Literal["right", "left"] = "right"
    mode: Literal["add", "cut"] = "cut"
    profile: Annotated[list[Entity], Field(min_length=1, max_length=500)]
    dimensions: list[SketchDimension] = []
    constraints: list[SketchConstraint] = []
    thin: float | None = Field(default=None, gt=0)
    system: Literal["cylindrical", "cartesian"] = "cylindrical"
    equations: Annotated[str, Field(min_length=1, max_length=4000)] | None = None
    reference_csys: dict[str, Any] | None = None

    @model_validator(mode="after")
    def profile_valid(self):
        SketchOp(
            label=self.label,
            op="sketch",
            entities=self.profile,
            dimensions=self.dimensions,
            constraints=self.constraints,
        )
        return self


class LoftOp(StrictModel):
    op: Literal["loft"]
    label: Label
    sections: Annotated[list[str | int], Field(min_length=2, max_length=20)]
    mode: Literal["add", "cut", "surface"] = "add"
    interpolation: Literal["straight", "smooth"] = "straight"
    new_body: bool = False

    @field_validator("sections", mode="before")
    @classmethod
    def normalize_section_ids(cls, values: Any) -> Any:
        # Some public clients stringify integer branches of anyOf. Numeric
        # strings cannot be valid feature labels (labels start with a letter).
        if isinstance(values, list):
            values = [
                int(value) if isinstance(value, str) and re.fullmatch(r"[0-9]+", value) else value
                for value in values
            ]
            if any(type(value) is int and not 0 <= value <= 2147483647 for value in values):
                raise ValueError("Loft section feature IDs must be nonnegative 32-bit integers")
            if any(isinstance(value, bool) for value in values):
                raise ValueError("Loft section feature IDs cannot be booleans")
        return values

    @model_validator(mode="after")
    def unique_sections(self):
        if len(self.sections) != len(set(self.sections)):
            raise ValueError("Loft sections must be distinct")
        return self


class DraftOp(StrictModel):
    op: Literal["draft"]
    label: Label
    surfaces: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=200)]
    neutral_plane: dict[str, Any]
    pull_direction: dict[str, Any] | None = None
    angle: Annotated[float, Field(gt=-85, lt=85)]
    flip: bool = False
    include_tangent: bool = False

    @model_validator(mode="after")
    def nonzero_angle(self):
        if abs(self.angle) < 1e-9:
            raise ValueError("Draft angle must be nonzero")
        return self


class SheetmetalWallOp(StrictModel):
    # DEV-051 T03 / BUG-032 contract: the first wall is one open straight line
    # of length L. `thickness` is the sheet thickness and becomes the in-plane
    # width of the thin section; `depth` is the extrusion distance along the
    # sketch normal. The native wall keeps volume = L x thickness x depth and
    # rejects sections it cannot drive (see creo_mechdog.sheetmetal).
    op: Literal["sheetmetal_wall"]
    label: Label
    sketch: SketchRef
    depth: Positive
    thickness: Positive
    direction: Literal["positive", "negative"] = "positive"


class SheetmetalPlanarWallOp(StrictModel):
    """FEAT-058: native rectangular unattached planar wall (the primary wall).

    Creo Toolkit builds the primary wall as the Fill feature carrying the
    sheetmetal branch (PRO_E_IS_UNATTACHED_WALL, PRO_E_BODY_USE=NEW,
    PRO_E_SMT_NEW_BODY_LINKED), not as a PRO_FEAT_WALL. It therefore needs a
    sheetmetal part, and the part must still be empty. `length` runs along the
    sketch u axis, `width` along v, and `thickness` is the sheet gauge along the
    signed sketch normal. The internal sketch is named `<label>_sk`.

    MCP-P10-04 (2026-12-05): `profile` builds the same first wall from a closed
    polygon in the sketch frame (u, v in mm) instead of a rectangle, so a plate
    with notches/tabs no longer needs a rectangular blank plus destructive cuts.
    The polygon is closed automatically; the final point must not repeat the
    first. `length`/`width` are then omitted. The receipt reports form='polygon'
    and the measured profile area.

    R10: `origin=[u0,v0]` moves the rectangle (or every profile point) to
    u0+u / v0+v in the sketch frame (mm) instead of starting at 0,0, so the first
    wall can be placed around a model origin. The named plane frame, its signed
    envelope and the growth direction do not change; a resize keeps the recorded
    origin. Polygon walls have no rectangle dimensions, so the in-place resize
    refuses them.
    """

    op: Literal["sheetmetal_planar_wall"]
    label: Label
    plane: Literal["XY", "XZ", "YZ"] | dict[str, Any] = "XY"
    length: Positive | None = Field(
        default=None,
        description="Rectangle length along the sketch u axis (mm); required unless profile is given",
    )
    width: Positive | None = Field(
        default=None,
        description="Rectangle width along the sketch v axis (mm); required unless profile is given",
    )
    profile: Annotated[list[list[float]], Field(min_length=3, max_length=200)] | None = Field(
        default=None,
        description=(
            "Closed polygon as [[u,v], ...] points in the sketch frame (mm), at least 3 and at "
            "most 200. The wall closes the polygon automatically; do not repeat the first point "
            "at the end. Mutually exclusive with length/width. Holes are not supported in this "
            "first version."
        ),
    )
    thickness: Positive
    direction: Literal["positive", "negative"] = "positive"
    origin: list[float] = Field(default_factory=lambda: [0.0, 0.0])

    @field_validator("profile", mode="before")
    @classmethod
    def profile_is_a_finite_closed_polygon(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, (list, tuple)) or not 3 <= len(value) <= 200:
            raise ValueError(
                "sheetmetal_planar_wall profile must be an array of 3 to 200 [u, v] points"
            )
        points: list[list[float]] = []
        for index, item in enumerate(value):
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise ValueError(f"sheetmetal_planar_wall profile[{index}] must be [u, v]")
            pair = []
            for component in item:
                if isinstance(component, bool) or not isinstance(component, (int, float)):
                    raise ValueError(
                        f"sheetmetal_planar_wall profile[{index}] components must be numbers"
                    )
                number = float(component)
                if not math.isfinite(number):
                    raise ValueError(
                        f"sheetmetal_planar_wall profile[{index}] components must be finite"
                    )
                if abs(number) > 1_000_000:
                    raise ValueError("sheetmetal_planar_wall profile is limited to +/-1000000 mm")
                pair.append(number)
            points.append(pair)
        for index, (a, b) in enumerate(zip(points, points[1:])):
            if math.dist(a, b) < 1e-8:
                raise ValueError(
                    f"sheetmetal_planar_wall profile points {index} and {index + 1} are identical"
                )
        if math.dist(points[0], points[-1]) < 1e-8:
            raise ValueError(
                "sheetmetal_planar_wall profile must omit the duplicated final point; "
                "the wall closes the polygon"
            )
        area = 0.0
        for index, (x1, y1) in enumerate(points):
            x2, y2 = points[(index + 1) % len(points)]
            area += x1 * y2 - x2 * y1
        if abs(area) / 2.0 <= 1e-9:
            raise ValueError(
                "sheetmetal_planar_wall profile encloses no area; supply a non-degenerate "
                "closed polygon"
            )
        return points

    @field_validator("origin", mode="before")
    @classmethod
    def origin_is_two_finite_mm(cls, value: Any) -> Any:
        # The origin is a sketch-local [u, v] pair in mm. A three-element point,
        # a bool (True is an int) or a NaN would reach the native frame as a
        # different request than the caller wrote.
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            raise ValueError("sheetmetal_planar_wall origin must be [u0, v0] in mm")
        components = []
        for item in value:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise ValueError("sheetmetal_planar_wall origin components must be numbers")
            number = float(item)
            if not math.isfinite(number):
                raise ValueError("sheetmetal_planar_wall origin components must be finite")
            if abs(number) > 1_000_000:
                raise ValueError("sheetmetal_planar_wall origin is limited to +/-1000000 mm")
            components.append(number)
        return components

    @model_validator(mode="after")
    def label_leaves_room_for_sketch(self):
        # The internal driving sketch is a real Creo feature, so the wall label
        # has to leave room for the suffix instead of colliding with the native
        # 28-character feature-name limit.
        if len(self.label) > 25:
            raise ValueError("sheetmetal_planar_wall label must be at most 25 characters")
        if self.profile is None:
            if self.length is None or self.width is None:
                raise ValueError(
                    "sheetmetal_planar_wall needs either length and width for a rectangle or "
                    "profile for a closed polygon"
                )
        elif self.length is not None or self.width is not None:
            raise ValueError(
                "sheetmetal_planar_wall accepts either profile or length/width, not both"
            )
        if not isinstance(self.plane, str) and any(abs(value) > 0 for value in self.origin):
            # A dictionary plane already carries its own world-coordinate origin;
            # combining it with a sketch-local [u0, v0] would be ambiguous.
            raise ValueError(
                "sheetmetal_planar_wall origin is a sketch-local offset on XY/XZ/YZ; "
                "a dictionary plane carries its own origin"
            )
        return self


class SheetmetalAttachedWallOp(StrictModel):
    """MCP-P10-03 direct fix: add a planar wall (pad/boss) into an existing body.

    Creo's Fill tree used for the first wall also documents the selected-body
    branch (ProFlatSrf.h Table 4): ``PRO_E_BODY_USE=PRO_BODY_USE_SELECTED`` plus
    ``PRO_E_BODY_SELECT`` adds the unattached wall's material to one existing
    body instead of creating a new body. This operation exposes exactly that
    branch, so a formed sheetmetal part can receive the P10 5.5 x 6.35 x 2
    backfill boss without a solid extrude or a second body.

    The wall uses the part's own sheet gauge: ``thickness`` is checked against
    the measured gauge and no ``SMT_THICKNESS`` change is written, because a
    second wall must not silently re-gauge the whole part. ``body_id`` selects
    the target from creo_inspect_model bodies[]; when omitted the part must
    carry exactly one sheetmetal material body. ``length`` runs along the sketch
    u axis, ``width`` along v and the gauge grows along the signed normal.
    """

    op: Literal["sheetmetal_attached_wall"]
    label: Label
    length: Positive | None = None
    width: Positive | None = None
    profile: list[list[float]] | None = Field(
        default=None,
        description=(
            "FEAT-125 (MCP-12): optional closed polygon [[u, v], ...] in sketch coordinates "
            "(3..200 vertices, without repeating the first vertex) for non-rectangular formed-state "
            "pads. Mutually exclusive with length/width."
        ),
    )
    thickness: Positive
    plane: Literal["XY", "XZ", "YZ"] | dict[str, Any] = "XY"
    direction: Literal["positive", "negative"] = "positive"
    origin: list[float] = Field(default_factory=lambda: [0.0, 0.0])
    body_id: Annotated[
        int | None,
        Field(
            default=None,
            description=(
                "Optional exact sheetmetal body ID from creo_inspect_model bodies[]. "
                "When omitted, exactly one sheetmetal body must carry material."
            ),
        ),
    ]

    @field_validator("profile", mode="before")
    @classmethod
    def profile_is_closed_polygon(cls, value: Any) -> Any:
        return SheetmetalPlanarWallOp.profile_is_a_finite_closed_polygon(value)

    @field_validator("origin", mode="before")
    @classmethod
    def origin_is_two_finite_mm(cls, value: Any) -> Any:
        return SheetmetalPlanarWallOp.origin_is_two_finite_mm(value)

    @field_validator("body_id", mode="before")
    @classmethod
    def valid_body_id(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool) or type(value) is not int or value == 0:
            raise ValueError(
                "sheetmetal_attached_wall body_id must be a non-zero integer from "
                "creo_inspect_model bodies[]"
            )
        if not -2147483648 <= value <= 2147483647:
            raise ValueError("sheetmetal_attached_wall body_id must be a 32-bit integer")
        return value

    @model_validator(mode="after")
    def label_leaves_room_for_sketch(self):
        if len(self.label) > 25:
            raise ValueError("sheetmetal_attached_wall label must be at most 25 characters")
        if self.profile is None:
            if self.length is None or self.width is None:
                raise ValueError(
                    "sheetmetal_attached_wall needs either length and width for a rectangle or "
                    "profile for a closed polygon"
                )
        elif self.length is not None or self.width is not None:
            raise ValueError(
                "sheetmetal_attached_wall accepts either profile or length/width, not both"
            )
        if not isinstance(self.plane, str) and any(abs(value) > 0 for value in self.origin):
            raise ValueError(
                "sheetmetal_attached_wall origin is a sketch-local offset on XY/XZ/YZ; "
                "a dictionary plane carries its own origin"
            )
        return self


class SheetmetalBaseFlangeOp(StrictModel):
    """DEV-089 T3: open-polyline base flange composed from two native features.

    The chain is built as a rectangular planar wall (`<label>`, first leg) plus
    a 90 degree flange on that wall's free end edge (`<label>_leg2`, second
    leg). It is deliberately not one base-flange feature: the job result lists
    `composed_features` and both features stay addressable by label.

    Default contract, measured on Creo 12.4.0.0 (2026-11-15):
    - the sheet is thickened one-sided along +normal (the wall spans
      0..thickness) and the flange grows on the opposite side of the plate;
    - `second_leg_mm` is the free leg measured from the plate's outer face, so
      the native flange height is `second_leg + thickness`;
    - the envelope is `first_leg x width x (second_leg + thickness)`, and the
      volume bound is `creo_mechdog.sheetmetal.base_flange_expected_volume`;
    - `width` runs along the sketch v axis: XY -> +Y, XZ -> +Z, YZ -> +Z. The
      job receipt's `width_direction_world` is the measured axis and
      `expected_width_direction_world` only asserts it; neither rotates the
      rectangle (BUG-129, docs/REFERENCE_SYNTAX.md);
    A dictionary plane can set the sketch frame and thus align width with model X.
    `direction` selects the initial wall gauge side of that frame. `flip_thickness`
    extends the flange gauge past the wall end, independently of the initial side.
    The composition uses exactly two perpendicular lines. The drawn
      coordinates contribute their lengths only; `origin` shifts the whole
      rectangle in the sketch frame like `sheetmetal_planar_wall`.
    """

    op: Literal["sheetmetal_base_flange"]
    label: Label
    plane: Literal["XY", "XZ", "YZ"] | dict[str, Any] = "XY"
    section: list[dict[str, Any]]
    width: Positive
    thickness: Positive
    direction: Literal["positive", "negative"] = "positive"
    flip_thickness: StrictBool = False
    radius: Positive = 1.0
    k_factor: Annotated[float, Field(gt=0, le=1)] = 0.5
    origin: list[float] = Field(default_factory=lambda: [0.0, 0.0])
    # BUG-129: an expectation, never a rotation control. The width direction is
    # still decided by the requested plane's native frame (the receipt reports
    # the measured world direction); this field only lets the caller say which
    # world direction the width must end up on and have the job refuse a mismatch.
    expected_width_direction_world: list[float] | None = None
    width_direction_tolerance_deg: Annotated[float, Field(gt=0, le=90)] = 0.5

    @field_validator("origin", mode="before")
    @classmethod
    def origin_is_two_finite_mm(cls, value: Any) -> Any:
        # Same [u0, v0] rule as the planar wall; one definition only.
        return SheetmetalPlanarWallOp.origin_is_two_finite_mm(value)

    @field_validator("width_direction_tolerance_deg", mode="before")
    @classmethod
    def tolerance_is_not_a_boolean(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("width_direction_tolerance_deg must be a number of degrees")
        return value

    @field_validator("expected_width_direction_world", mode="before")
    @classmethod
    def width_direction_is_a_unit_vector(cls, value: Any) -> Any:
        if value is None:
            return None
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            raise ValueError("expected_width_direction_world must be [x, y, z]")
        direction = []
        for index, item in enumerate(value):
            if isinstance(item, bool) or type(item) not in (int, float):
                raise ValueError(f"expected_width_direction_world[{index}] must be a finite number")
            number = float(item)
            if not math.isfinite(number):
                raise ValueError(f"expected_width_direction_world[{index}] must be finite")
            direction.append(number)
        length = math.sqrt(sum(component * component for component in direction))
        if abs(length - 1.0) > 1e-6:
            raise ValueError(
                "expected_width_direction_world must be a unit vector (length 1 within 1e-6); "
                f"got length {length!r}. This field is an assertion, not a way to rotate the "
                "first wall; choose the plane for the actual orientation."
            )
        return direction

    @model_validator(mode="after")
    def composed_names_fit_and_chain_is_admissible(self):
        # The wall also creates <label>_sk and the flange becomes <label>_leg2,
        # so the label has to leave room for both suffixes.
        if len(self.label) > 22:
            raise ValueError("sheetmetal_base_flange label must be at most 22 characters")
        if not isinstance(self.plane, str) and any(abs(value) > 0 for value in self.origin):
            raise ValueError(
                "sheetmetal_base_flange origin is a sketch-local offset on XY/XZ/YZ; "
                "a dictionary plane carries its own origin"
            )
        _sheetmetal.base_flange_geometry(self.section)
        return self


class SheetmetalPlanarWallResizeOp(StrictModel):
    """FEAT-058: resize the rectangular planar wall in place.

    The resize drives the wall's own sketch coordinate dimensions, so the wall
    feature id and its thickness stay untouched. Downstream features and
    unsupported frames are refused instead of being silently rebuilt.
    """

    op: Literal["resize_sheetmetal_planar_wall"]
    feature: Label
    length: Positive
    width: Positive


class FlangeRelief(StrictModel):
    # DEV-051 T11 / FEAT-014. Creo 12.4 exposes one relief compound per bend end
    # (ProSmtFlangeWall.h: PRO_E_SMT_BEND_RELIEF_SIDE1/SIDE2) with the types
    # PRO_BEND_RLF_NONE/RIP/STRETCH/RECTANGULAR/OBROUND/PARAM. Only "none" (the
    # pre-T11 tree) and "rectangular" with an explicit blind width and depth are
    # admitted: width and depth stay absolute model units, are never derived from
    # the sheet thickness, and no corner rule is guessed from the edge geometry.
    # This is bend-end relief, not corner relief or a miter: it is not proven to
    # resolve corner overlap, and the adjacent_bend_ends guard still refuses such
    # a flange when this relief is supplied.
    # Rip/stretch/obround/param, corner relief, miter cuts and edge rips remain
    # unsupported and are rejected instead of being silently replaced by "none".
    type: Literal["none", "rip", "stretch", "rectangular", "obround"] = "none"
    ends: Literal["both", "side1", "side2"] = "both"
    width: Annotated[float, Field(gt=0, le=100000)] | None = None
    depth: Annotated[float, Field(ge=0, le=100000)] | None = None

    @field_validator("width", "depth", mode="before")
    @classmethod
    def numeric_dimension(cls, value: Any) -> Any:
        # bool is an int in Python; accepting True as a 1 mm notch would be a
        # silent reinterpretation instead of a rejected request.
        if isinstance(value, bool):
            raise ValueError("relief width and depth are numbers of model units, not booleans")
        return value

    @model_validator(mode="after")
    def relief_valid(self):
        if self.type == "none":
            if self.width is not None or self.depth is not None:
                raise ValueError(
                    "relief type none takes no width or depth; omit them or use rectangular/obround"
                )
            if self.ends != "both":
                raise ValueError(
                    "relief type none has no ends to select; ends applies to rip/stretch/rectangular/obround"
                )
        elif self.type in ("rip", "stretch"):
            if self.width is not None or self.depth is not None:
                raise ValueError(
                    f"relief type {self.type} takes no width or depth; omit them or use rectangular/obround"
                )
        elif self.width is None or self.depth is None:
            raise ValueError(
                f"relief type {self.type} requires width (>0) and depth (>=0) in model units"
            )
        return self


class FlangeMiterCuts(StrictModel):
    # FEAT-014 2026-11-06. The native miter-cut section of the same flange feature
    # (ProSmtFlangeWall.h: PRO_E_SMT_MTR_CUTS), GAP width and offset in model
    # units. A flange whose attachment-edge ends abut existing bends must carry
    # this request to pass the adjacent_bend_ends guard; without it the guard
    # keeps refusing before creation. The live geometry meaning of the gap is
    # measured by the box driver - this request alone claims no cut amount.
    width: Annotated[float, Field(gt=0, le=100000)]
    offset: Annotated[float, Field(ge=0, le=100000)] | None = None

    @field_validator("width", "offset", mode="before")
    @classmethod
    def numeric_dimension(cls, value: Any) -> Any:
        # bool is an int in Python; accepting True as a 1 mm gap would be a
        # silent reinterpretation instead of a rejected request.
        if isinstance(value, bool):
            raise ValueError("miter_cuts width and offset are numbers of model units, not booleans")
        return value

    @model_validator(mode="after")
    def miter_valid(self):
        if self.offset is None:
            self.offset = self.width
        return self


class SheetmetalFlangeOp(StrictModel):
    op: Literal["sheetmetal_flange"]
    label: Label
    # R09/R10: the plan path is operations[i].edge. Two shapes reach the native
    # resolver: a bare current-geometry edge id {kind:'edge',id:N}, or the two
    # straight-edge endpoints in millimetres {kind:'edge_geometry',endpoints_mm:
    # [[x,y,z],[x,y,z]],tolerance_mm:1e-6}. The geometry form is what makes a
    # plan survive a rebuild that renumbers edges; the native side re-queries the
    # model for every operation and requires exactly one match.
    edge: dict[str, Any] = Field(
        description=(
            "Edge reference for operations[i].edge: {kind:'edge',id:N} with the "
            "current edge id from creo_inspect_model, or "
            "{kind:'edge_geometry',endpoints_mm:[[x,y,z],[x,y,z]],"
            "tolerance_mm:1e-6} matching exactly one straight model edge"
        )
    )
    height: Positive = Field(
        description=(
            "Total flange depth in mm measured from the parent wall's outer reference face to "
            "the flange free edge (including the bend zone; e.g., Z=0 plate face to Z=-6.35 "
            "free edge uses height=6.35)."
        )
    )
    angle: Annotated[float, Field(ge=0, lt=180)] = 90
    radius: Positive = 1
    flip: bool = Field(
        default=False,
        description="Flip the flange fold direction (up vs down relative to the attachment face).",
    )
    flip_thickness: StrictBool = Field(
        default=False,
        description=(
            "Flip PRO_E_SMT_WALL_THICKNESS_FLIP (which side of the flange profile receives the "
            "sheet thickness)."
        ),
    )
    bend_position: Literal[
        "profile_on_edge", "bend_outside", "offset_bend_apex", "offset_bend_start"
    ] = Field(
        default="profile_on_edge",
        description=(
            "FEAT-125 (MCP-1): native ProBendPosition (PRO_E_SMT_WALL_HEIGHT_TYPE). "
            "'profile_on_edge' (default, PRO_BEND_POSITION_PROF_ON_EDGE) places the flange "
            "profile on the attachment edge; 'bend_outside' (PRO_BEND_POSITION_BEND_OUTSIDE) "
            "appends the bend outside the attachment edge without widening the blank; "
            "'offset_bend_apex' / 'offset_bend_start' offset the bend by bend_position_offset_mm."
        ),
    )
    bend_position_offset_mm: Annotated[float, Field(ge=-100000, le=100000)] | None = Field(
        default=None,
        description=(
            "Signed offset in mm required when bend_position is 'offset_bend_apex' or "
            "'offset_bend_start'; forbidden otherwise."
        ),
    )
    y_factor: Annotated[float, Field(gt=0, le=1)] = 0.5
    relief: FlangeRelief | None = None
    # FEAT-014: optional native miter cuts on the same flange feature. An explicit
    # request is the only way a wall whose attachment-edge ends abut existing
    # bends passes the adjacent_bend_ends guard; omitting it keeps the previous
    # refusal exactly. relief and miter_cuts are orthogonal and may be combined.
    miter_cuts: FlangeMiterCuts | None = None
    # DEV-051 T05 third-wall contrast: shorten the wall at both chain ends by this
    # absolute model-unit length (both depth sides become blind with this offset).
    # Omitting it keeps the previous full-edge tree. Whether Creo measures the blind
    # offset as a setback from each chain end or a length from the section is a live
    # measurement; the T05 driver probes that on a free wall before the trimmed
    # third wall, so no geometric claim is made from this field alone.
    end_trim_mm: Annotated[float, Field(gt=0, le=100000)] | None = None
    reject_adjacent_material_loss: StrictBool = Field(
        default=False,
        description=(
            "MCP-P10-01: the flange receipt always measures the material envelope before/after "
            "and reports an axis that shrank beyond radius + sheet thickness as "
            "adjacent_material_loss. Set this true to fail and roll back the flange when that "
            "happens, instead of only reporting it. The default auto_relief already prevents "
            "that loss on the verified local-edge case; this flag remains the hard gate for "
            "shapes where the relief cannot help."
        ),
    )
    auto_relief: StrictBool = Field(
        default=True,
        description=(
            "MCP-P10-01 direct fix: when relief is omitted, build the pre-fix no-relief tree "
            "first and keep it if the adjacent-material receipt finds no loss. Only a measured "
            "loss (the P10 notch-bottom flange) makes the executor delete that feature and "
            "rebuild once with the native bend-end rip relief {type:'rip', ends:'both'}; live "
            "2026-12-05 that kept the adjacent same-side strip (envelope 44.65 x 41 x 30). "
            "The lazy order matters: always-on rip changed P08 lip volume/surface by ~0.02 %, "
            "so the verified free shapes keep their byte-identical tree. Set false to disable "
            "the rebuild, or pass an explicit relief to override it."
        ),
    )

    @field_validator("end_trim_mm", mode="before")
    @classmethod
    def trim_is_a_number(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("end_trim_mm is a length in model units, not a boolean")
        return value

    @field_validator("bend_position_offset_mm", mode="before")
    @classmethod
    def bend_position_offset_is_a_number(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("bend_position_offset_mm is a length in model units, not a boolean")
        return value

    @model_validator(mode="after")
    def bend_position_offset_matches_mode(self):
        needs_offset = self.bend_position in ("offset_bend_apex", "offset_bend_start")
        if needs_offset and self.bend_position_offset_mm is None:
            raise ValueError(
                f"sheetmetal_flange bend_position={self.bend_position!r} requires "
                "bend_position_offset_mm"
            )
        if not needs_offset and self.bend_position_offset_mm is not None:
            raise ValueError(
                "sheetmetal_flange bend_position_offset_mm is only valid with "
                "bend_position='offset_bend_apex' or 'offset_bend_start'"
            )
        return self

    @field_validator("edge", mode="before")
    @classmethod
    def edge_is_a_current_reference(cls, value: Any) -> Any:
        if (
            isinstance(value, dict)
            and value.get("kind") == geometry_selectors.GEOMETRY_SELECTOR_KIND
        ):
            normalized = geometry_selectors.validate_geometry_selector(value, "edge")
            if normalized["target"] != "edge":
                raise ValueError("sheetmetal_flange geometry_selector must target an edge")
            return normalized
        if not isinstance(value, dict) or value.get("kind") not in {"edge", "edge_geometry"}:
            raise ValueError(
                "sheetmetal_flange edge must be {kind:'edge',id:N} or "
                "{kind:'edge_geometry',endpoints_mm:[[x,y,z],[x,y,z]],tolerance_mm:1e-6}"
            )
        if value["kind"] == "edge":
            if set(value) != {"kind", "id"}:
                raise ValueError("edge {kind:'edge'} accepts exactly kind and id")
            edge_id = value.get("id")
            if (
                isinstance(edge_id, bool)
                or not isinstance(edge_id, int)
                or not 0 <= edge_id < 2**31
            ):
                raise ValueError(
                    "edge {kind:'edge'} id must be the nonnegative 32-bit integer from "
                    "creo_inspect_model"
                )
            return value
        extra = set(value) - {"kind", "endpoints_mm", "tolerance_mm"}
        if extra:
            raise ValueError(
                "edge_geometry accepts endpoints_mm and tolerance_mm only; the length unit "
                f"comes from the model, not from {sorted(extra)}"
            )
        endpoints = value.get("endpoints_mm")
        if not isinstance(endpoints, list) or len(endpoints) != 2:
            raise ValueError("edge_geometry endpoints_mm must be two [x,y,z] points")
        for point in endpoints:
            if not isinstance(point, list) or len(point) != 3:
                raise ValueError("edge_geometry endpoints_mm must be two [x,y,z] points")
            for coordinate in point:
                if (
                    isinstance(coordinate, bool)
                    or not isinstance(coordinate, (int, float))
                    or not math.isfinite(coordinate)
                ):
                    raise ValueError(
                        "edge_geometry endpoints_mm coordinates must be finite numbers"
                    )
        if math.dist(endpoints[0], endpoints[1]) <= 0:
            raise ValueError("edge_geometry endpoints_mm must describe a non-degenerate edge")
        tolerance = value.get("tolerance_mm", 1e-6)
        if (
            isinstance(tolerance, bool)
            or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance)
            or not 1e-9 <= tolerance <= 1000
        ):
            raise ValueError("edge_geometry tolerance_mm must be between 1e-9 and 1000")
        return {
            "kind": "edge_geometry",
            "endpoints_mm": [[float(coordinate) for coordinate in point] for point in endpoints],
            "tolerance_mm": float(tolerance),
        }


class SheetmetalFlangeProfileOp(StrictModel):
    """DEV-078 gated multi-entity profile; no height/angle reinterpretation."""

    op: Literal["sheetmetal_flange_profile"]
    label: Label
    edge: dict[str, Any]
    profile: FlangeProfile
    radius: Positive = 1
    flip: StrictBool = False
    y_factor: Annotated[float, Field(gt=0, le=1)] = 0.5
    relief: FlangeRelief | None = None
    miter_cuts: FlangeMiterCuts | None = None
    end_trim_mm: Annotated[float, Field(gt=0, le=100000)] | None = None
    auto_relief: StrictBool = True

    @field_validator("edge", mode="before")
    @classmethod
    def current_edge(cls, value: Any) -> Any:
        return SheetmetalFlangeOp.edge_is_a_current_reference(value)

    @field_validator("radius", "y_factor", "end_trim_mm", mode="before")
    @classmethod
    def strict_dimensions(cls, value: Any) -> Any:
        if value is not None and (
            type(value) not in (int, float)
            or not -100000 <= value <= 100000
            or not math.isfinite(value)
        ):
            raise ValueError("profile flange dimensions require finite numbers, not bool or text")
        return value

    @field_validator("relief", "miter_cuts", mode="before")
    @classmethod
    def strict_nested_dimensions(cls, value: Any) -> Any:
        if isinstance(value, dict):
            for key in ("width", "depth", "offset"):
                if key in value and (
                    type(value[key]) not in (int, float)
                    or not -100000 <= value[key] <= 100000
                    or not math.isfinite(value[key])
                ):
                    raise ValueError(
                        "profile flange relief/miter dimensions require finite numbers"
                    )
        return value

    @model_validator(mode="after")
    def line_profile_is_the_verified_subset(self):
        # 2026-12-04 live: a two-line L section (10 mm leg + 10 mm lip) created,
        # saved/reloaded and flattened on Creo 10. A tangent line+arc section was
        # probed on the same day: it created and flattened, but its envelope
        # (x=205, z=11 for a nominal 10 x 5 quarter arc) did not match the
        # requested section, so arc/hem/joggle geometry stays unverified and is
        # refused here instead of being exposed by an ungated operation.
        arcs = [entity.name for entity in self.profile.entities if entity.type == "arc"]
        if arcs:
            raise ValueError(
                "sheetmetal_flange_profile live verification covers line-only sections; "
                f"arc entities are not verified ({', '.join(arcs)}). Use lines"
            )
        return self


class SheetmetalUnbendOp(StrictModel):
    op: Literal["sheetmetal_unbend", "sheetmetal_flat_pattern", "sheetmetal_bend_back"]
    label: Label
    fixed_surface: dict[str, Any]
    references: list[dict[str, Any]] = []


class SheetmetalBendOp(StrictModel):
    """FEAT-119: the sketched bend (Creo "Bend", PRO_FEAT_BEND).

    The 2026-12-04 TXT feedback (5.1) named this as the core blocker: the arm is
    drawn flat and then bent along a line, which ``sheetmetal_flange`` cannot
    express because it needs a free edge.

    The bend line has two documented native forms (ProSmtBend.h):

    * ``sketch`` (+ optional ``surface``) - a sketch feature on the wall face
      that contains the bend line. The sketch's straight curve is handed to the
      native curve form; the sketch must come from an earlier, already saved job
      because Creo 10 regenerates a bend over a same-job sketch as unregenerated;
    * ``curves`` - one straight model curve chain used as the bend line
      (``PRO_SMT_BEND_LINE_CURVE``).

    The SDK's ``PRO_SMT_BEND_LINE_SKETCH`` form (``PRO_E_SEC_USE_SKETCH``) was
    refused by Creo 10 with ``ProFeatureWithoptionsCreate=-1`` and an empty
    element error list on every live variant, so the sketch route is delivered
    through the curve form instead.

    ``fixed_side`` / ``bend_location`` / ``direction`` are the native
    ``ProBendSide`` enum (``one``/``two``). The SDK does not name the physical
    side - it depends on the bend line's direction on the reference surface - so
    the receipt echoes the requested values and publishes the measured pre/post
    material envelope plus its per-axis ``growth_mm``. A caller asserts the fold
    side from that growth instead of running a second inspection.
    """

    op: Literal["sheetmetal_bend"]
    label: Label
    sketch: SketchRef | None = None
    surface: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Optional wall face the bend line was drawn on, e.g. {kind:'surface', id:N}. "
            "The native curve form validates it when given but does not require it; a "
            "non-surface selection is refused before any feature exists."
        ),
    )
    curves: list[dict[str, Any]] | None = Field(
        default=None,
        description=(
            "Bend line as one straight model curve chain, e.g. "
            "[{kind:'curve', id:N}] from the sketch's entity curve ids. Mutually "
            "exclusive with sketch/surface. Creo 10 accepted one straight line; two "
            "disjoint lines in one sketch failed with ProFeatureWithoptionsCreate=-1 "
            "(2026-12-04 probe), so split multiple bend lines into separate bend features."
        ),
    )
    angle_deg: Annotated[float, Field(gt=0, lt=180)]
    radius: Positive
    angle_type: Literal["internal", "external"] = "external"
    radius_side: Literal["inside", "outside"] = "inside"
    fixed_side: Literal["one", "two"] = "one"
    bend_location: Literal["one", "two", "both"] = "one"
    direction: Literal["one", "two"] = "one"
    y_factor: Annotated[float, Field(gt=0, le=1)] = 0.5
    #: FEAT-119 / 5.1 "让空": bend-end relief, reusing the flange relief contract.
    #: Only the rectangular notch with an explicit blind width and depth is
    #: admitted; rip/stretch/obround/param, corner relief and edge rips stay
    #: refused instead of being silently replaced by "none".
    relief: FlangeRelief | None = None
    #: MCP-P10-02 direct fix. Creo's Bend cannot fold a local line whose sheet is
    #: still connected around both ends (it regenerates unregenerated, and no
    #: relief/save variant changes that on Creo 10). When the line actually lies
    #: on a free model edge, the correct geometry is a flange on that edge.
    #: Setting ``height`` asks the executor to use that route in one call: it
    #: reads the single straight bend-line curve, matches its two endpoints to
    #: exactly one current model edge, and creates the flange instead of a Bend.
    #: Omitting ``height`` keeps the previous Bend behaviour.
    height: Positive | None = Field(
        default=None,
        description=(
            "MCP-P10-02: flange height in mm for the local-edge route. When set, the bend "
            "line must be exactly one straight curve whose endpoints match exactly one "
            "current model edge; the executor creates a flange on that edge with this height "
            "and the same angle/radius instead of a Bend. This is the verified route for the "
            "P10 ear; leave it unset for an internal bend line."
        ),
    )
    fallback_flip: StrictBool = Field(
        default=False,
        description=(
            "MCP-P10-02: flange flip for the height route (section extension relative to "
            "the attachment face), used only when height is set. The P10 ear uses false."
        ),
    )
    fallback_tolerance_mm: Annotated[float, Field(ge=1e-9, le=1)] = 1e-3
    dry_run: StrictBool = Field(
        default=False,
        description=(
            "FEAT-125 (MCP-10): when true, creates the bend in session, measures bend_effect "
            "(before/after bbox, fold_direction_world, bend_allowance_mm), and immediately "
            "deletes the temporary feature so the caller can confirm fixed_side/direction "
            "without polluting the model."
        ),
    )

    @field_validator("fallback_tolerance_mm", mode="before")
    @classmethod
    def fallback_tolerance_is_a_number(cls, value: Any) -> Any:
        if isinstance(value, bool) or type(value) not in (int, float):
            raise ValueError("fallback_tolerance_mm is a length in millimetres, not a boolean")
        return value

    @field_validator("angle_deg", mode="before")
    @classmethod
    def angle_is_a_number(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("angle_deg is an angle in degrees, not a boolean")
        return value

    @field_validator("curves", mode="before")
    @classmethod
    def curves_is_a_list(cls, value: Any) -> Any:
        if value is None:
            return value
        if not isinstance(value, list) or not value:
            raise ValueError("curves must be a non-empty array of curve references")
        for item in value:
            if not isinstance(item, dict) or not isinstance(item.get("kind"), str):
                raise ValueError("curves entries require {kind:...} references")
        return value

    @model_validator(mode="after")
    def one_bend_line_route(self):
        if self.curves is not None:
            if self.sketch is not None or self.surface is not None:
                raise ValueError("sheetmetal_bend takes either curves or sketch, not both")
            return self
        if self.sketch is None:
            raise ValueError(
                "sheetmetal_bend requires curves (a curve chain bend line) or sketch (a "
                "sketch feature on the wall face containing the bend line)"
            )
        return self


class SheetmetalRipOp(StrictModel):
    """FEAT-119: the regular rip (Creo "Regular Rip", PRO_FEAT_RIP).

    Gap 5.1 relief: Creo's Bend rotates every connected side of the bend line
    instead of only the drawn span. A regular rip tears the sheet metal along a
    sketch section. Live 2026-12-04 (Creo 10): the section must reach a sheet
    edge at both ends, and a bend on the torn line regenerates unregenerated,
    so a rip is relief rather than a local-bend precursor (see
    ``sheetmetal_split_area`` for the area-split route).

    The documented element tree (ProSmtRegularRip.h) takes a sketch section
    (``PRO_E_STD_SECTION`` + ``PRO_E_SEC_USE_SKETCH``), the projection normal
    (green/driven surface or white/offset surface), the projection side
    (``ProSmtProjDir`` one/two; ``both`` regenerated unregenerated on Creo 10)
    and the material side (``ProSketchRipMatSide`` one/two), plus one selected
    body. The sketch must already be saved: like the bend, Creo 10 regenerates a
    same-job section as unregenerated, so the executor refuses it by name.
    """

    op: Literal["sheetmetal_rip"]
    label: Label
    sketch: SketchRef = Field(
        description=(
            "Existing saved sketch feature whose section is the rip line, e.g. 'rip_line'. "
            "Submit the sketch in its own job (Creo 10 regenerates a same-job section as "
            "unregenerated) and name it here in the following rip job."
        )
    )
    normal_dir: Literal["green", "white"] = Field(
        default="green",
        description=(
            "Projection normal (ProSmtCutNormDir): green = normal to the driven surface "
            "(PRO_SMT_CUT_DRVSIDE_GREEN), white = normal to the offset surface "
            "(PRO_SMT_CUT_DRVSIDE_WHITE)."
        ),
    )
    projection: Literal["one", "two"] = Field(
        default="one",
        description=(
            "Projection side (ProSmtProjDir): one or two. 'both' is refused: the Creo 10 "
            "2026-12-04 probe created the rip with projection='both' but regenerated it "
            "unregenerated (status 6), while 'one' regenerated on the same section."
        ),
    )
    material_side: Literal["one", "two"] = Field(
        default="one",
        description="Rip material direction (ProSketchRipMatSide): one or the opposite two.",
    )
    body: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Optional single sheetmetal body reference, e.g. {kind:'body', id:N}. Omit to "
            "select the current default body; the element tree requires exactly one selected body."
        ),
    )


class SheetmetalSplitAreaOp(StrictModel):
    """FEAT-119: sheet metal split area (Creo "Split Area", PRO_FEAT_DEFORM_AREA).

    The documented tree (ProSmtSplitArea.h) is a closed/sketch section, the
    projection normal (``ProSmtCutNormDir``), the projection side
    (``ProSmtProjDir`` one/two/both), the area direction
    (``ProSplitAreaMatSide`` one/two) and exactly one selected body. Unlike the
    regular rip, the split area is Creo's route for dividing one wall into
    separate areas, which is the remaining candidate for a local bend on the
    2026-12-04 P08 central strip. The sketch must already be saved (Creo 10
    regenerates a same-job section as unregenerated).
    """

    op: Literal["sheetmetal_split_area"]
    label: Label
    sketch: SketchRef = Field(
        description=(
            "Existing saved sketch feature whose section splits the wall area. Submit the "
            "sketch in its own job and name it here in the following split-area job."
        )
    )
    normal_dir: Literal["green", "white"] = Field(
        default="green",
        description=(
            "Projection normal (ProSmtCutNormDir): green = driven surface, white = offset surface."
        ),
    )
    projection: Literal["one", "two", "both"] = Field(
        default="both",
        description="Projection side (ProSmtProjDir): one, two or both.",
    )
    material_side: Literal["one", "two"] = Field(
        default="one",
        description="Area direction (ProSplitAreaMatSide): one or the opposite two.",
    )
    body: dict[str, Any] | None = Field(
        default=None,
        description=(
            "Optional single body reference, e.g. {kind:'body', id:N}. Omit to select the "
            "current default body; the element tree requires exactly one selected body."
        ),
    )


class AssemblyConstraint(StrictModel):
    type: Literal[
        "mate",
        "align",
        "mate_offset",
        "align_offset",
        "insert",
        "csys",
        # DEV-089 T5 relationship words; normalized to a proven native type or
        # refused with the named evidence gap before dispatch.
        "coincident",
        "concentric",
        "parallel",
        "distance",
    ]
    assembly_reference: dict[str, Any]
    component_reference: dict[str, Any]
    offset: float = 0
    assembly_side: Literal["yellow", "red", "none"] = "yellow"
    component_side: Literal["yellow", "red", "none"] = "yellow"
    # T09: explicit same-level sibling component for the assembly side. Omitted
    # means the assembly's own geometry; identity is never inferred from an
    # item_id found in another model. A digit-only string is the stringified ID
    # branch of the public label-or-ID contract (BUG-073).
    assembly_component: Any = None

    @field_validator("assembly_component", mode="before")
    @classmethod
    def valid_assembly_component(cls, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
            value = int(value)
        if type(value) is int:
            if not 0 <= value <= 2147483647:
                raise ValueError("assembly_component IDs must be nonnegative 32-bit integers")
            return value
        if isinstance(value, str) and re.fullmatch(_LABEL_PATTERN, value):
            return value
        raise ValueError(
            "assembly_component must be a component label starting with a lowercase letter "
            "([a-z0-9_], at most 28 characters) or a nonnegative feature ID"
        )

    @model_validator(mode="after")
    def offset_matches_type(self):
        # DEV-089 T5: relationship words become a proven native type, or are
        # refused with the specific missing evidence. Normalize before the
        # offset rule so "coincident with offset" is judged as mate, not as a
        # separate type that silently keeps the value.
        if self.type in assembly_constraints.SEMANTIC_TYPES:
            normalized = assembly_constraints.normalize_constraint_type(
                {
                    "type": self.type,
                    "assembly_reference": self.assembly_reference,
                    "component_reference": self.component_reference,
                }
            )
            self.type = normalized["type"]
            # FEAT-068 A1: keep the validated selector (coordinate_space,
            # tolerance, unit axis) so the dispatched job is the one checked.
            self.assembly_reference = normalized["assembly_reference"]
            self.component_reference = normalized["component_reference"]
        # BUG-132: coaxial='any' relaxes "exactly one cylinder" to "any coaxial
        # cylinder piece", which is only meaningful for insert/concentric. A
        # mate/coincident reference must still name one planar face.
        for key in ("assembly_reference", "component_reference"):
            reference = getattr(self, key)
            if (
                isinstance(reference, dict)
                and reference.get("kind") == geometry_selectors.GEOMETRY_SELECTOR_KIND
                and reference.get("coaxial") is not None
                and self.type != "insert"
            ):
                raise ValueError(
                    f"constraint.{key}.coaxial='any' is only valid on an insert/concentric "
                    f"constraint; type '{self.type}' must name one face"
                )
        # DEV-089 T2 / BUG-041: PRO_ASM_MATE and PRO_ASM_ALIGN have no offset in
        # Creo. The executor used to store the value anyway, so a request that
        # read as "mate with offset 25" was solved as a zero-offset mate. Refuse
        # the ambiguous pair instead of silently dropping or reinterpreting it.
        if self.type in ("mate", "align") and abs(self.offset) > 1e-12:
            raise ValueError(
                f"Assembly constraint type '{self.type}' has no offset; offset={self.offset} "
                "would be stored but not applied. Use 'mate_offset' or 'align_offset' with the "
                "same references, or set offset=0"
            )
        if self.type in ("insert", "csys") and abs(self.offset) > 1e-12:
            raise ValueError(
                f"Assembly constraint type '{self.type}' has no offset; offset={self.offset} "
                "would be stored but not applied. Remove the offset or use mate_offset/"
                "align_offset"
            )
        return self

    @model_validator(mode="after")
    def assembly_selector_needs_component(self):
        # BUG-132: an assembly model itself has no solid faces or edges, so a
        # geometry_selector on the assembly side enumerates zero items unless
        # assembly_component names the placed component that owns the geometry.
        # Name the missing field here instead of letting the native side report
        # "matched none of the 0 planar/cylindrical model faces".
        reference = self.assembly_reference
        if (
            isinstance(reference, dict)
            and reference.get("kind") == geometry_selectors.GEOMETRY_SELECTOR_KIND
            and self.assembly_component is None
        ):
            raise ValueError(
                "constraint.assembly_reference is a geometry_selector, but "
                "constraint.assembly_component is missing. The assembly itself has no solid "
                "faces or edges, so the selector would enumerate 0 items. Set "
                "assembly_component to the placed component label or feature id that owns this "
                "geometry"
            )
        return self


class AssembleOp(AssemblyPose):
    op: Literal["assemble_component"]
    label: Label
    source_model_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
    placement: Literal["fixed", "default", "constraints", "packaged"] = "fixed"
    constraints: list[AssemblyConstraint] = Field(
        default=[],
        description=(
            "DEV-092/T4: constraints for the new component's own placement, written once as a "
            "single group. There is no 20-item cap here: the 20-item cap belongs to "
            "component_constraints, which rewrites one existing component's group."
        ),
    )
    # T09 replay plans bind the source revision and digest they were planned
    # against; admission and the native executor re-check them before use.
    rebuild_binding: dict[str, Any] | None = None

    @model_validator(mode="after")
    def placement_valid(self):
        if self.placement == "constraints" and not self.constraints:
            raise ValueError("Constraint placement needs constraints")
        if self.placement != "constraints" and self.constraints:
            raise ValueError("Use placement=constraints when providing constraints")
        return self


class ComponentPlacementOp(AssemblyPose):
    op: Literal["component_placement"]
    component: str | int


class ComponentConstraintsOp(StrictModel):
    op: Literal["component_constraints"]
    component: str | int
    constraints: Annotated[
        list[AssemblyConstraint],
        Field(
            min_length=1,
            max_length=20,
            description=(
                "DEV-092/T4: the complete constraint group for this one component. Every call "
                "replaces the whole group (ProAsmcompConstraintsSet): constraints from a previous "
                "call are not appended, and a previous FIX placement is replaced. Keep each "
                "component in its own operation instead of treating 20 as a per-assembly limit."
            ),
        ),
    ]


class RemoveComponentOp(StrictModel):
    op: Literal["remove_component"]
    component: str | int | None = None
    component_label: Label | None = Field(default=None, alias="label", exclude=True)

    @model_validator(mode="after")
    def resolve_component_reference(self):
        if (self.component is None) == (self.component_label is None):
            raise ValueError("Provide exactly one of component or label")
        if self.component is None:
            self.component = self.component_label
        return self


# FEAT-052 recolor shape validation. It lives here (not in appearance.py)
# because RecolorAssemblyOp validates at import time of this module and the
# installed package must stay importable without the repo root (bridge is a
# root-only module); appearance.py imports these helpers from here.
FAMILY_NAME_PATTERN = r"^[a-z][a-z0-9_]{0,27}$"
SOURCE_MODEL_PATTERN = re.compile(r"^[a-f0-9]{32}\Z")
MEMBER_ID_MAX = 2147483647
MAX_FAMILIES = 200
MAX_MEMBERS_PER_FAMILY = 500
MAX_MEMBERS_TOTAL = 2000


def validate_rgb(value: Any, path: str = "rgb") -> list[float]:
    """Three finite numbers in 0..1; booleans are refused, even nested in lists."""
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError(f"{path} must be exactly three numbers [r,g,b] in 0..1")
    color = []
    for item in value:
        if isinstance(item, bool) or type(item) not in (int, float):
            raise ValueError(
                f"{path} components must be finite numbers in 0..1; booleans and non-numbers "
                "are refused"
            )
        if not math.isfinite(item) or not 0.0 <= item <= 1.0:
            raise ValueError(f"{path} components must be finite numbers in 0..1")
        color.append(float(item))
    return color


def validate_family_name(value: Any, path: str = "family name") -> str:
    """Project label rule: lowercase start, [a-z0-9_], at most 28 characters."""
    if not isinstance(value, str) or not re.fullmatch(FAMILY_NAME_PATTERN, value):
        raise ValueError(
            f"{path} must start with a lowercase letter and contain only [a-z0-9_], "
            "at most 28 characters"
        )
    return value


def normalize_member_ref(value: Any, path: str = "component reference") -> str | int:
    """A family member is a component label or a nonnegative feature ID."""
    if isinstance(value, bool):
        raise ValueError(f"{path} must be a component label or feature ID, not a boolean")
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        value = int(value)
    if type(value) is int:
        if not 0 <= value <= MEMBER_ID_MAX:
            raise ValueError(f"{path} feature IDs must be nonnegative 32-bit integers")
        return value
    if isinstance(value, str) and re.fullmatch(FAMILY_NAME_PATTERN, value):
        return value
    raise ValueError(
        f"{path} must be a component label starting with a lowercase letter "
        "([a-z0-9_], at most 28 characters) or a nonnegative feature ID"
    )


def validate_families(families: Any, path: str = "families") -> dict[str, list[str | int]] | None:
    if families is None:
        return None
    if not isinstance(families, dict) or not families:
        raise ValueError(
            f"{path} must be a non-empty object mapping family names to component lists "
            "(omit it entirely for automatic grouping)"
        )
    if len(families) > MAX_FAMILIES:
        raise ValueError(f"{path} supports at most {MAX_FAMILIES} families")
    checked: dict[str, list[str | int]] = {}
    total = 0
    for raw_name, members in families.items():
        name = validate_family_name(raw_name, f"{path} key {raw_name!r}")
        if not isinstance(members, list) or not members:
            raise ValueError(
                f"{path}.{name} must be a non-empty list of component labels or feature IDs"
            )
        if len(members) > MAX_MEMBERS_PER_FAMILY:
            raise ValueError(f"{path}.{name} supports at most {MAX_MEMBERS_PER_FAMILY} components")
        refs = [
            normalize_member_ref(item, f"{path}.{name}[{position}]")
            for position, item in enumerate(members)
        ]
        total += len(refs)
        checked[name] = refs
    if total > MAX_MEMBERS_TOTAL:
        raise ValueError(f"{path} supports at most {MAX_MEMBERS_TOTAL} component references")
    return checked


def validate_palette(palette: Any, path: str = "palette") -> dict[str, list[float]] | None:
    if palette is None:
        return None
    if not isinstance(palette, dict) or not palette:
        raise ValueError(
            f"{path} must be a non-empty object mapping family names to [r,g,b] colors "
            "(omit it entirely for a dry_run preview without colors)"
        )
    checked: dict[str, list[float]] = {}
    for key, value in palette.items():
        if not isinstance(key, str) or not key or len(key) > 64:
            raise ValueError(f"{path} keys must be non-empty names of at most 64 characters")
        checked[key] = validate_rgb(value, f"{path}[{key!r}]")
    return checked


def validate_recolor_shape(
    families: Any, palette: Any
) -> tuple[dict[str, list[str | int]] | None, dict[str, list[float]] | None]:
    """Shape validation shared by the tool entry, the plan op and submission.

    Palette key identity depends on the grouping mode: automatic (families
    omitted) keys must look like source model ids or component labels (the
    registry resolves a label to its single source family); explicit keys must
    name the supplied families. Completeness of the palette is an execution
    rule and is checked later against the resolved families.
    """
    checked_families = validate_families(families)
    checked_palette = validate_palette(palette)
    if checked_palette is not None:
        if checked_families is None:
            for key in checked_palette:
                if SOURCE_MODEL_PATTERN.fullmatch(key) or re.fullmatch(_LABEL_PATTERN, key):
                    continue
                raise ValueError(
                    "palette keys must be source model_ids (32 lowercase hex characters) or "
                    f"component labels when families is omitted; got {key!r}"
                )
        else:
            for key in checked_palette:
                if key not in checked_families:
                    raise ValueError(
                        f"palette key {key!r} does not name a family; "
                        f"known families: {sorted(checked_families)}"
                    )
    return checked_families, checked_palette


class RecolorAssemblyOp(StrictModel):
    # FEAT-052 plan operation: paint existing components of a managed
    # single-level assembly by part family. It reuses the exact validation of
    # creo_recolor_assembly in execution mode: palette required and complete,
    # families optional (automatic grouping by source_model_id). The preview
    # parameters of the standalone tool (dry_run/limit/cursor) are not part of
    # a plan and are refused by extra="forbid"; only components that already
    # exist before the plan runs may be selected (plan-created ones refuse).
    op: Literal["recolor_assembly"]
    palette: dict[str, Any]
    families: dict[str, Any] | None = None
    # BUG-104: explicit escape hatch for checkpoints saved before FEAT-052
    # (no component ``appearance`` snapshot). It only relaxes that one gate;
    # ``random`` is a tool-level convenience and stays refused in a plan.
    refresh_baseline: bool = False

    @model_validator(mode="after")
    def recolor_request_valid(self):
        self.families, self.palette = validate_recolor_shape(self.families, self.palette)
        return self


class RecolorPartTarget(StrictModel):
    """Target selector for single-part coloring (FEAT-109)."""

    kind: Literal["part", "body", "feature", "surface"]
    id: int | None = None
    label: Label | None = None

    @model_validator(mode="after")
    def target_fields(self):
        if self.kind == "part":
            if self.id is not None or self.label is not None:
                raise ValueError("kind='part' must omit id and label")
        elif self.kind == "body":
            if self.id is None or self.label is not None:
                raise ValueError("kind='body' requires id (positive body_id or -5778) and no label")
        elif self.kind == "surface":
            if self.id is None or self.id < 0 or self.label is not None:
                raise ValueError("kind='surface' requires nonnegative surface id and no label")
        elif self.kind == "feature":
            if self.label is None and self.id is None:
                raise ValueError("kind='feature' requires label or nonnegative feature id")
            if self.label is not None and self.id is not None:
                raise ValueError("kind='feature' accepts either label or id, not both")
            if self.id is not None and self.id < 0:
                raise ValueError("kind='feature' id must be nonnegative")
        return self


class RecolorPartAssignment(StrictModel):
    target: RecolorPartTarget
    rgb: Annotated[list[float], Field(min_length=3, max_length=3)]

    @field_validator("rgb", mode="after")
    @classmethod
    def valid_rgb(cls, value: list[float]) -> list[float]:
        for ch in value:
            if isinstance(ch, bool) or not math.isfinite(ch) or not (0.0 <= ch <= 1.0):
                raise ValueError("rgb channels must be finite numbers in [0.0, 1.0]")
        return value


class RecolorPartOp(StrictModel):
    """Paint surfaces of a single managed part by part/body/feature/surface (FEAT-109)."""

    op: Literal["recolor_part"]
    assignments: Annotated[list[RecolorPartAssignment], Field(min_length=1, max_length=200)]


def _normalize_feature_target(value: Any) -> Any:
    # BUG-117 (0.19.3 feedback): a {kind:...} selection object used to fall
    # through to the union and surface two internal validator names, so the
    # caller could not tell which shape was legal. Refuse it by name here.
    if isinstance(value, dict):
        raise ValueError(
            "feature_state targets must be a list of feature label strings or nonnegative "
            'feature IDs, for example ["door_upper_neg", 6823]; a {kind:...} selection object '
            "is not accepted in targets"
        )
    if isinstance(value, bool):
        raise ValueError("Feature targets must be feature labels or nonnegative feature IDs")
    # A label always starts with a lowercase letter, so a digit-only string is
    # the stringified ID branch of the public label-or-ID contract (BUG-073).
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        value = int(value)
    if type(value) is int and not 0 <= value <= 2147483647:
        raise ValueError("Feature targets must be nonnegative 32-bit integers")
    return value


FeatureTarget = Annotated[Label | int, BeforeValidator(_normalize_feature_target)]


class FeatureStateOp(StrictModel):
    op: Literal["feature_state"]
    action: Literal["delete", "suppress", "resume"]
    targets: Annotated[list[FeatureTarget], Field(min_length=1, max_length=100)]
    include_dependencies: Annotated[
        bool,
        Field(
            default=True,
            description=(
                "Feedback 2026-12-03 S8: dependency expansion is on by default. Creo also "
                "deletes/suppresses auto-created (no_name) support datums that the first "
                "dependency listing does not name, so requiring the caller to re-submit the "
                "listed ids made every delete a two-step failure. Set false to keep the old "
                "explicit-two-step behaviour."
            ),
        ),
    ] = True

    @field_validator("include_dependencies", mode="before")
    @classmethod
    def strict_include_dependencies(cls, value: Any) -> Any:
        if type(value) is not bool:
            raise ValueError("include_dependencies must be true or false")
        return value

    @model_validator(mode="after")
    def distinct_targets(self):
        keys = [("label", t) if isinstance(t, str) else ("id", t) for t in self.targets]
        if len(keys) != len(set(keys)):
            raise ValueError("feature_state targets must be distinct")
        return self


class GenericFeatureOp(StrictModel):
    op: Literal["feature_tree"]
    label: Label
    tree: dict[str, Any]

    @model_validator(mode="after")
    def valid_tree(self):
        count = 0

        def walk(node, depth=0):
            nonlocal count
            count += 1
            if depth > 40 or count > 5000:
                raise ValueError("Element tree exceeds 40 levels or 5000 nodes")
            if not isinstance(node, dict) or set(node) - {
                "id",
                "integer",
                "double",
                "string",
                "reference",
                "references",
                "curve_collection",
                "children",
            }:
                raise ValueError("Invalid element tree node fields")
            identifier = node.get("id")
            if not (
                type(identifier) is int
                or isinstance(identifier, str)
                and re.fullmatch(r"PRO_[A-Z0-9_]+", identifier)
            ):
                raise ValueError("Element id must be a native integer or SDK constant name")
            if (
                sum(
                    k in node
                    for k in (
                        "integer",
                        "double",
                        "string",
                        "reference",
                        "references",
                        "curve_collection",
                    )
                )
                > 1
            ):
                raise ValueError("Element node may have only one value type")
            if "integer" in node and not (
                type(node["integer"]) is int
                or isinstance(node["integer"], str)
                and re.fullmatch(r"PRO_[A-Z0-9_]+", node["integer"])
            ):
                raise ValueError("Invalid integer element value")
            if "double" in node and type(node["double"]) not in (float, int):
                raise ValueError("Invalid double element value")
            if "string" in node and (
                not isinstance(node["string"], str) or len(node["string"]) > 4096
            ):
                raise ValueError("Invalid string element value")
            if not isinstance(node.get("children", []), list):
                raise ValueError("Element children must be a list")
            for child in node.get("children", []):
                walk(child, depth + 1)

        walk(self.tree)
        return self


class SimpleOp(StrictModel):
    op: Literal["regenerate", "save"]


class AssertionBbox(StrictModel):
    """FEAT-067: expected material bounding box of the model, in millimetres.

    The native side compares the same per-body outline the inspection already
    reports. A model whose principal length unit cannot be converted to
    millimetres keeps its box unmeasured and fails the assertion instead of
    comparing native units against millimetres.
    """

    min: list[float] = Field(min_length=3, max_length=3)
    max: list[float] = Field(min_length=3, max_length=3)
    tolerance_mm: float = Field(default=1e-3, gt=0)

    @field_validator("min", "max", mode="before")
    @classmethod
    def _three_finite_coordinates(cls, value):
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            raise ValueError("bbox_mm needs exactly three finite coordinates (X, Y, Z)")
        coordinates = []
        for item in value:
            if (
                isinstance(item, bool)
                or not isinstance(item, (int, float))
                or not math.isfinite(float(item))
            ):
                raise ValueError("bbox_mm needs exactly three finite coordinates (X, Y, Z)")
            coordinates.append(float(item))
        return coordinates

    @model_validator(mode="after")
    def _ordered_axes(self):
        for low, high in zip(self.min, self.max):
            if low > high:
                raise ValueError("bbox_mm min must not exceed max on any axis")
        return self


class Assertions(StrictModel):
    require_solid: bool = False
    volume_mm3: float | None = Field(default=None, ge=0)
    volume_tolerance: float = Field(default=0.01, gt=0)
    # DEV-077/R01: plan-level fidelity gates over the measured sketch
    # ``geometry_deviation`` blocks. All three are checked after the last
    # operation and before the save, and a failure rolls the job back.
    max_geometry_deviation_mm: Annotated[float, Field(gt=0)] | None = None
    require_exact_solve: bool = False
    preserve_input_geometry: bool = False
    # FEAT-067: the expected millimetre bounding box of the material bodies. This
    # is what a source drawing gives (e.g. the bulb X/Y/Z extents), so it is a
    # plan-level gate like volume_mm3 and never a post-save observation.
    bbox_mm: AssertionBbox | None = None
    # FEAT-067: the expected total surface area of the part in square millimetres.
    # The native side walks every face once, so this is the model's area and not a
    # per-quilt figure. An unknown length unit keeps it unmeasured and fails the
    # assertion instead of comparing native area against millimetres.
    surface_area_mm2: float | None = Field(default=None, ge=0)
    surface_area_tolerance_mm2: float = Field(default=0.01, gt=0)

    @field_validator("surface_area_mm2", mode="before")
    @classmethod
    def _surface_area_is_finite_non_negative(cls, value):
        if value is None:
            return None
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) < 0
        ):
            raise ValueError(
                "surface_area_mm2 must be a finite non-negative number of square millimeters"
            )
        return float(value)

    @field_validator("surface_area_tolerance_mm2", mode="before")
    @classmethod
    def _surface_area_tolerance_is_finite_positive(cls, value):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) <= 0
        ):
            raise ValueError(
                "surface_area_tolerance_mm2 must be a finite positive number of square millimeters"
            )
        return float(value)

    @field_validator("max_geometry_deviation_mm", mode="before")
    @classmethod
    def _deviation_bound_is_finite_positive(cls, value):
        if value is None:
            return None
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(float(value))
            or float(value) <= 0
        ):
            raise ValueError(
                "max_geometry_deviation_mm must be a finite positive number of millimeters"
            )
        return float(value)


def _stl_chord_height(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("chord_height_mm must be a number of millimeters, not a boolean")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ValueError("chord_height_mm must be a finite positive number of millimeters")
    return number


def _stl_angle_control(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("angle_control must be a number, not a boolean")
    number = float(value)
    if not math.isfinite(number) or not 0.0 <= number <= 1.0:
        raise ValueError("angle_control must be finite and within 0.0..1.0")
    return number


class StlOptions(StrictModel):
    """Optional STL quality request (BUG-130 Task 6).

    ``chord_height_mm`` and ``angle_control`` are passed to the tessellation
    input; the receipt repeats both the requested millimeters and the native
    value actually given to the SDK, and never claims they were measured.
    """

    chord_height_mm: Annotated[float, BeforeValidator(_stl_chord_height)] = 0.05
    angle_control: Annotated[float, BeforeValidator(_stl_angle_control)] = 0.1


def _validate_view_matrix(value: Any) -> list[list[float]] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError("jpeg_options.view_matrix must be a 3x3 rotation matrix")
    rows: list[list[float]] = []
    for r_idx, row in enumerate(value):
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError(f"jpeg_options.view_matrix[{r_idx}] must have 3 finite numbers")
        parsed_row: list[float] = []
        for c_idx, item in enumerate(row):
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise ValueError(
                    f"jpeg_options.view_matrix[{r_idx}][{c_idx}] must be a finite number"
                )
            num = float(item)
            if not math.isfinite(num):
                raise ValueError(f"jpeg_options.view_matrix[{r_idx}][{c_idx}] must be finite")
            parsed_row.append(num)
        rows.append(parsed_row)
    for i in range(3):
        for j in range(3):
            dot_val = sum(rows[i][k] * rows[j][k] for k in range(3))
            target = 1.0 if i == j else 0.0
            if abs(dot_val - target) > 1e-4:
                raise ValueError(
                    "jpeg_options.view_matrix must be orthonormal (M * M^T = I within 1e-4)"
                )
    det = (
        rows[0][0] * (rows[1][1] * rows[2][2] - rows[1][2] * rows[2][1])
        - rows[0][1] * (rows[1][0] * rows[2][2] - rows[1][2] * rows[2][0])
        + rows[0][2] * (rows[1][0] * rows[2][1] - rows[1][1] * rows[2][0])
    )
    if abs(det - 1.0) > 1e-4:
        raise ValueError(
            f"jpeg_options.view_matrix must be right-handed (det=+1 within 1e-4, got {det:.6f})"
        )
    return rows


#: BUG-240: natural-language shorthands accepted for ``JpegOptions.view``.
#: ``iso`` is the common shorthand for the isometric view and used to be refused
#: by the enum even though the native executor only ever receives the canonical
#: name, so the alias is normalized here instead of at the tool boundary.
JPEG_VIEW_ALIASES = {"iso": "isometric"}


class JpegOptions(StrictModel):
    view: Literal["isometric", "front", "back", "top", "bottom", "left", "right"] = "isometric"
    view_matrix: Annotated[list[list[float]] | None, BeforeValidator(_validate_view_matrix)] = None
    width_px: Annotated[int, Field(strict=True, ge=200, le=2400)] = 800
    height_px: Annotated[int, Field(strict=True, ge=200, le=2400)] = 600

    @field_validator("view", mode="before")
    @classmethod
    def _normalize_view(cls, value: Any) -> Any:
        """Accept a documented alias and pass everything else to the enum."""
        if isinstance(value, str):
            return JPEG_VIEW_ALIASES.get(value.strip().lower(), value)
        return value

    def model_dump(self, **kwargs: Any) -> dict[str, Any]:
        data = super().model_dump(**kwargs)
        if data.get("view_matrix") is None:
            data.pop("view_matrix", None)
        return data


class ExportOp(StrictModel):
    op: Literal["export"]
    format: Literal["step", "stl", "iges", "jpeg", "pdf", "native_bundle"] = "step"
    stl_options: StlOptions | None = None
    jpeg_options: JpegOptions | None = None

    @model_validator(mode="after")
    def _options_match_format(self):
        if self.stl_options is not None and self.format != "stl":
            raise ValueError("stl_options is only valid when format is 'stl'")
        if self.jpeg_options is not None and self.format != "jpeg":
            raise ValueError("jpeg_options is only valid when format is 'jpeg'")
        return self


#: BUG-124/C1: the suffixes the two import formats actually ship with. The
#: extension is the only offline evidence that the file matches ``format``; the
#: native side re-checks neither name nor content beyond the importer's own code.
IMPORT_GEOMETRY_SUFFIXES = {
    "step": (".stp", ".step"),
    "iges": (".igs", ".iges"),
}


class ImportGeometryOp(StrictModel):
    """BUG-124/C1: import one STEP or IGES file into its own new part.

    ``ProIntfimportModelWithOptionsMdlnameCreate`` always creates a model, so
    this operation is the single operation of a new plan: the imported part is
    what ``assemble_component`` then places, and the job never writes into
    another model. ``profile`` is optional and defaults to Creo's own import
    settings: the header documents that once a profile is set it stays valid for
    the whole session, so a per-job tool only passes one when the caller insists
    (``profile_source`` in the receipt says which way the job went).

    Both digests are optional on input and filled in from the files on disk
    when omitted; the native side re-hashes them before importing, so a file
    swapped between submission and execution fails instead of being imported
    silently.
    """

    op: Literal["import_geometry"]
    file: Annotated[str, Field(min_length=1, max_length=220)]
    profile: Annotated[str, Field(min_length=1, max_length=220)] | None = None
    format: Literal["step", "iges"]
    file_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None
    profile_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None

    @field_validator("file", "profile", mode="before")
    @classmethod
    def _absolute_existing_file(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("import_geometry file/profile must be a non-empty path")
        candidate = Path(value).expanduser()
        resolved = (candidate if candidate.is_absolute() else Path.cwd() / candidate).resolve()
        if not resolved.is_file():
            raise ValueError(f"import_geometry path does not exist: {resolved}")
        return str(resolved)

    @model_validator(mode="after")
    def _format_matches_file_and_digests_are_real(self):
        suffixes = IMPORT_GEOMETRY_SUFFIXES[self.format]
        actual_suffix = Path(self.file).suffix.lower()
        if actual_suffix not in suffixes:
            raise ValueError(
                f"import_geometry format={self.format} needs a {' or '.join(suffixes)} file, "
                f"but file ends with {actual_suffix or 'no suffix'}; the extension is the only "
                "offline check that the file is the format it claims"
            )
        if self.profile is None and self.profile_sha256 is not None:
            raise ValueError(
                "import_geometry profile_sha256 was given without a profile; Creo's default "
                "import settings are not a file this tool can hash"
            )
        for field, path in (
            ("file_sha256", self.file),
            ("profile_sha256", self.profile),
        ):
            if path is None:
                continue
            digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
            declared = getattr(self, field)
            if declared is None:
                setattr(self, field, digest)
            elif declared != digest:
                raise ValueError(
                    f"import_geometry {field} does not match the file on disk ({digest}); "
                    "recompute it instead of importing changed input"
                )
        return self


class DrawingModelOp(StrictModel):
    op: Literal["drawing_model"]
    label: Label
    source_model_id: Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]


class DrawingSheetOp(StrictModel):
    op: Literal["drawing_sheet"]
    action: Literal["add", "resize"] = "add"
    sheet: Annotated[int, Field(ge=1, le=100)] = 1
    width: Annotated[float, Field(gt=10, le=5000)] = 297
    height: Annotated[float, Field(gt=10, le=5000)] = 210
    name: Label | None = None


ViewStyle = Literal["wireframe", "hidden", "no_hidden", "shaded", "shaded_edges"]


class DrawingViewOp(StrictModel):
    op: Literal["drawing_view"]
    label: Label
    model: Label
    sheet: Annotated[int, Field(ge=1, le=100)] = 1
    position: Point2
    orientation: Literal["front", "back", "top", "bottom", "left", "right", "isometric"] = "front"
    scale: Annotated[float, Field(gt=0, le=1000)] = 1
    display: ViewStyle = "no_hidden"


class DrawingProjectionOp(StrictModel):
    op: Literal["drawing_projection"]
    label: Label
    parent: str | int
    position: Point2
    display: ViewStyle = "no_hidden"


class DrawingViewUpdateOp(StrictModel):
    op: Literal["drawing_view_update"]
    view: str | int
    scale: Annotated[float, Field(gt=0, le=1000)] | None = None
    move: Point2 | None = None
    display: ViewStyle | None = None

    @model_validator(mode="after")
    def has_change(self):
        if all(v is None for v in (self.scale, self.move, self.display)):
            raise ValueError("Specify scale, move or display")
        return self


NoteLines = Annotated[
    list[Annotated[str, Field(min_length=1, max_length=79)]], Field(min_length=1, max_length=50)
]


class DrawingNoteOp(StrictModel):
    op: Literal["drawing_note"]
    label: Label
    sheet: Annotated[int, Field(ge=1, le=100)] = 1
    position: Point2
    lines: NoteLines
    text_height: Annotated[float, Field(gt=0, le=100)] = 3.5


class DrawingNoteUpdateOp(StrictModel):
    op: Literal["drawing_note_update"]
    note: str | int
    lines: NoteLines | None = None
    position: Point2 | None = None
    text_height: Annotated[float, Field(gt=0, le=100)] | None = None

    @model_validator(mode="after")
    def has_change(self):
        if all(v is None for v in (self.lines, self.position, self.text_height)):
            raise ValueError("Specify lines, position or text_height")
        return self


class DrawingTableOp(StrictModel):
    op: Literal["drawing_table"]
    label: Label
    sheet: Annotated[int, Field(ge=1, le=100)] = 1
    position: Point2
    columns: Annotated[list[Positive], Field(min_length=1, max_length=50)]
    row_height: Positive = 8
    cells: Annotated[
        list[list[Annotated[str, Field(max_length=79)]]], Field(min_length=1, max_length=100)
    ]

    @model_validator(mode="after")
    def rectangular(self):
        if any(len(row) != len(self.columns) for row in self.cells):
            raise ValueError("Each table row must match the column widths")
        return self


class DrawingTableCellOp(StrictModel):
    op: Literal["drawing_table_cell"]
    table: str | int
    row: Annotated[int, Field(ge=1, le=100)]
    column: Annotated[int, Field(ge=1, le=50)]
    text: Annotated[str, Field(max_length=79)]


class DrawingDimensionOp(StrictModel):
    op: Literal["drawing_dimension"]
    label: Label
    view: str | int
    dimension_id: Annotated[int, Field(ge=0)]
    position: Point2 | None = None


class DrawingDeleteOp(StrictModel):
    op: Literal["drawing_delete"]
    kind: Literal["view", "note", "table", "dimension"]
    target: str | int

    @model_validator(mode="after")
    def dimension_label(self):
        if self.kind == "dimension" and not isinstance(self.target, str):
            raise ValueError("Use a dimension label to identify its source model")
        return self


class UdfInspectOp(StrictModel):
    op: Literal["udf_inspect"]
    file_path: Annotated[str, Field(min_length=1, max_length=250)]
    instance: Label | None = None


class UdfCreateOp(StrictModel):
    op: Literal["udf_create"]
    label: Label
    file_path: Annotated[str, Field(min_length=1, max_length=250)]
    instance: Label | None = None
    references: dict[str, dict[str, Any]]
    dimensions: dict[str, float] = {}


class DumpTreeOp(StrictModel):
    op: Literal["dump_tree"]
    feature: str | int


class MassPropertiesOp(StrictModel):
    """FEAT-057: read-only mass properties of the model itself.

    Parts, sheetmetal parts and assemblies are read. ``density_g_cm3`` is an
    explicit what-if input, used only when the model's own material carries no
    usable density. It never replaces a real material density, and the receipt
    reports which source produced the mass. An assembly total is only reported
    when every active component has a material and resolved.
    """

    op: Literal["mass_properties"]
    density_g_cm3: Annotated[float | None, Field(gt=0, le=30)] = None


class CsysOp(StrictModel):
    op: Literal["datum_csys"]
    label: Label
    reference: dict[str, Any] = {"kind": "default_csys"}
    translation: Point3 = [0, 0, 0]
    rotation: Point3 = [0, 0, 0]


class DatumPoint(StrictModel):
    name: Label
    position: Point3


class PointsOp(StrictModel):
    op: Literal["datum_points"]
    label: Label
    reference: dict[str, Any] = {"kind": "default_csys"}
    points: Annotated[list[DatumPoint], Field(min_length=1, max_length=200)]

    @model_validator(mode="after")
    def unique_names(self):
        if len({p.name for p in self.points}) != len(self.points):
            raise ValueError("Datum point names must be unique")
        return self


class FillOp(StrictModel):
    op: Literal["surface_fill"]
    label: Label
    sketch: SketchRef


class ThickenOp(StrictModel):
    op: Literal["thicken"]
    label: Label
    reference: dict[str, Any]
    thickness: Positive
    side: Literal["positive", "negative", "symmetric"] = "symmetric"
    mode: Literal["add", "cut"] = "add"
    new_body: bool = False


class SurfaceOffsetOp(StrictModel):
    op: Literal["surface_offset"]
    label: Label
    reference: dict[str, Any]
    distance: Positive
    side: Literal["positive", "negative"] = "positive"

    @model_validator(mode="after")
    def reference_is_a_quilt(self):
        # FEAT-039/S07: an offset acts on a surface, so the reference must be a
        # quilt; a body or a datum plane is refused before a job exists.
        problem = quilt_reference_problem(self.reference, allow_datum_plane=False)
        if problem:
            raise ValueError(f"surface_offset reference {problem}")
        return self


class SolidifyOp(StrictModel):
    op: Literal["solidify"]
    label: Label
    reference: dict[str, Any]
    side: Literal["positive", "negative"] = "positive"
    mode: Literal["add", "cut"] = "add"
    new_body: bool = False

    @model_validator(mode="after")
    def reference_matches_mode(self):
        # FEAT-039/S06: adding a solid needs one quilt; a body is not a quilt
        # and the boolean body tools cannot stand in for the quilt semantics.
        # The cut mode trims a solid with a datum plane and keeps its own
        # reference spellings.
        if self.mode == "add":
            problem = quilt_reference_problem(self.reference, allow_datum_plane=False)
            if problem:
                raise ValueError(f"solidify reference {problem}")
        return self


class RedefineSolidifyBodyOp(StrictModel):
    """FEAT-070: rebuild an invalid body reference on an existing solidify/patch.

    When a solidify (实体化/patch) feature carries a stale PRO_E_BODY_SELECT
    reference (status PRO_REF_INVALID) Creo self-locks the feature GUI and the
    model refuses to regenerate. This operation redefines the feature's body
    options through Toolkit, pointing PRO_E_BODY_SELECT at a resolvable body (or
    switching to a fresh body with body_strategy='new').
    """

    op: Literal["redefine_solidify_body"]
    feature: str | int
    body_strategy: Literal["existing", "body_id", "new"] = "existing"
    body_id: int | None = None

    @model_validator(mode="after")
    def _validate_body_id(self):
        if self.body_strategy == "body_id":
            if self.body_id is None or self.body_id < 0:
                raise ValueError(
                    "redefine_solidify_body requires a non-negative body_id when "
                    "body_strategy='body_id'"
                )
        elif self.body_id is not None:
            raise ValueError(
                "redefine_solidify_body body_id is only allowed with body_strategy='body_id'"
            )
        return self


class BooleanOp(StrictModel):
    op: Literal["boolean_bodies"]
    label: Label
    method: Literal["union", "subtract", "intersect"]
    targets: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=100)]
    tools: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=100)]
    keep_tools: bool = False

    @model_validator(mode="after")
    def valid_bodies(self):
        if self.method != "subtract" and len(self.targets) != 1:
            raise ValueError("Union/intersection require one target body")
        if self.method == "subtract" and len(self.tools) != 1:
            raise ValueError("Subtract requires one tool body")
        if self.method != "subtract" and self.keep_tools:
            raise ValueError("keep_tools only applies to subtraction")
        refs = [*self.targets, *self.tools]
        if any(r.get("kind") != "body" or type(r.get("id")) is not int for r in refs):
            raise ValueError("Explicit body IDs are required")
        if any(r["id"] < 0 and r["id"] != -5778 for r in refs):
            raise ValueError(
                "BOOLEAN_BODY_REFERENCE_UNSUPPORTED: negative body IDs other than Creo's "
                "initial body ID (-5778) are not supported by this Boolean feature path; "
                "sheetmetal-to-solid fusion remains unverified even with valid IDs"
            )
        if len({r["id"] for r in refs}) != len(refs):
            raise ValueError("Target and tool bodies must be distinct")
        return self


class RibOp(StrictModel):
    op: Literal["rib"]
    label: Label
    sketch: SketchRef
    thickness: Positive
    side: Literal["positive", "negative", "symmetric"] = "symmetric"
    flip: bool = False


Operation = Annotated[
    Union[
        FeatureGroupOp,
        ReorderOp,
        AxisPatternOp,
        LinearPatternOp,
        GeometryTransformOp,
        TransformUpdateOp,
        AirfoilSketchOp,
        AirfoilUpdateOp,
        SketchGeometryOp,
        UdfInspectOp,
        UdfCreateOp,
        SketchOp,
        ExtrudeOp,
        RevolveOp,
        HoleOp,
        RoundOp,
        ChamferOp,
        PlaneOp,
        AxisOp,
        ShellOp,
        DimensionsOp,
        SketchDimensionsOp,
        ParametersOp,
        RelationsOp,
        PatternOp,
        MirrorOp,
        SweepOp,
        HelicalSweepOp,
        EquationCurveOp,
        LoftOp,
        DraftOp,
        SheetmetalWallOp,
        SheetmetalPlanarWallOp,
        SheetmetalAttachedWallOp,
        SheetmetalBaseFlangeOp,
        SheetmetalPlanarWallResizeOp,
        SheetmetalFlangeOp,
        SheetmetalFlangeProfileOp,
        SheetmetalCornerReliefOp,
        SheetmetalQuiltFormOp,
        SheetmetalUnbendOp,
        SheetmetalBendOp,
        SheetmetalRipOp,
        SheetmetalSplitAreaOp,
        AssembleOp,
        ComponentPlacementOp,
        ComponentConstraintsOp,
        RemoveComponentOp,
        RecolorAssemblyOp,
        RecolorPartOp,
        FeatureStateOp,
        GenericFeatureOp,
        SimpleOp,
        ExportOp,
        ImportGeometryOp,
        DumpTreeOp,
        MassPropertiesOp,
        DrawingModelOp,
        DrawingSheetOp,
        DrawingViewOp,
        DrawingProjectionOp,
        DrawingViewUpdateOp,
        DrawingNoteOp,
        DrawingNoteUpdateOp,
        DrawingTableOp,
        DrawingTableCellOp,
        DrawingDimensionOp,
        DrawingDeleteOp,
        CsysOp,
        PointsOp,
        FillOp,
        ThickenOp,
        SurfaceOffsetOp,
        SolidifyOp,
        RedefineSolidifyBodyOp,
        SurfaceTrimOp,
        SurfaceLoftOp,
        SurfaceBoundaryFillOp,
        SurfaceRoundOp,
        SurfaceCurvatureOp,
        SurfaceQualityInspectOp,
        SurfaceGroupMeasureOp,
        EdgeNearestOp,
        QuiltMergeOp,
        CurveFromPointsOp,
        CurveFromSurfaceUvOp,
        CurveTwoProjectionsOp,
        ProjectCurveOp,
        BooleanOp,
        RibOp,
    ],
    Field(discriminator="op"),
]
OPERATIONS = TypeAdapter(list[Operation])


def dump_plan_operations(operations) -> list[dict]:
    """Dump validated plan models so extrude omissions stay visible (W05).

    ExtrudeOp applies the 1 mm / blind defaults for execution, but the receipt
    must distinguish an omitted field from an explicit one, so a depth or
    depth_type the caller never set is dropped here. validate_operations
    re-applies the defaults and marks them in defaulted_fields.
    """
    dumped = []
    for op in operations:
        data = op.model_dump(exclude_none=True)
        provided = getattr(op, "model_fields_set", ())
        if data.get("op") == "extrude":
            for field in ("depth", "depth_type"):
                if field not in provided:
                    data.pop(field, None)
        elif data.get("op") == "chamfer":
            # BUG-174: ChamferOp excludes chamfer_type from the final native
            # payload, but dump_plan_operations feeds general.submit ->
            # validate_operations, which needs chamfer_type preserved so inline
            # d1_d2 and distance_angle plans are not rejected on re-validation.
            chamfer_type = getattr(op, "chamfer_type", None)
            if chamfer_type is not None and (
                "chamfer_type" in provided or chamfer_type != "equal_distance"
            ):
                data["chamfer_type"] = chamfer_type
        dumped.append(data)
    return dumped


def validate_operations(operations: list[dict]) -> list[dict]:
    if not 0 <= len(operations) <= 200:
        raise ValueError("A plan supports at most 200 operations")
    # W05: the model below applies the depth/depth_type defaults, which would
    # erase the difference between "omitted" and "explicitly 1 / blind". The
    # omission is therefore captured from the caller's dicts (dump_plan_operations
    # already removed the keys the plan entry never set) and marked on the
    # normalized operation for the native receipt.
    defaulted_extrude_fields: dict[int, list[str]] = {}
    for index, raw in enumerate(operations):
        if not isinstance(raw, dict) or raw.get("op") != "extrude":
            continue
        missing = [field for field in ("depth", "depth_type") if field not in raw]
        if missing:
            defaulted_extrude_fields[index] = missing
    try:
        result = OPERATIONS.validate_python(operations)
    except ValidationError as exc:
        raise operation_validation_error(exc, single_operation=len(operations) == 1) from None
    labels = [x.label for x in result if hasattr(x, "label")]
    if len(labels) != len(set(labels)):
        raise ValueError("Feature labels must be unique within a plan")
    # BUG-242/#4: an explicit endpoint-fixed arc re-seat is applied to the
    # validated entities before serialization. The requested endpoints stay,
    # so the audit below still describes what the caller wrote; the receipt
    # records the centre/radius correction itself. A change above the caller's
    # bound refuses the plan before a job exists.
    arc_audits: dict[int, dict[str, Any]] = {}
    arc_reseat_receipts: dict[int, dict[str, Any]] = {}
    reseated_names: dict[int, set[str]] = {}
    for index, operation_model in enumerate(result):
        entities = getattr(operation_model, "entities", None)
        if not isinstance(entities, list):
            continue
        audit = arc_input_audit(
            entities,
            getattr(operation_model, "closure_tolerance_mm", None) or CLOSURE_TOLERANCE_MM,
        )
        if audit is not None:
            arc_audits[index] = audit
        if getattr(operation_model, "arc_reseat", "off") != "fit_endpoints":
            continue
        bound = getattr(operation_model, "max_arc_reseat_mm", None)
        receipt = arc_reseat.plan(entities, bound)
        if receipt["refused_count"]:
            first = receipt["refused"][0]
            shift = first.get("center_shift_mm")
            radius_change = first.get("radius_change_mm")
            direction = first.get("center_shift_direction_deg")
            measured = []
            if shift is not None:
                measured.append(f"centre shift {shift:.6f} mm")
            if direction is not None:
                measured.append(f"towards {direction:.1f} deg")
            if radius_change is not None:
                measured.append(f"radius change {radius_change:.6f} mm")
            detail = ", ".join(measured) if measured else "no measurable correction"
            raise ValueError(
                f"operations[{index}].arc_reseat: {first['entity']} cannot be re-seated within "
                f"the request ({first['reason']}: {detail}); max_arc_reseat_mm="
                f"{float(bound):g} refuses the plan before submission. Raise the bound "
                "explicitly to accept that movement, or correct the arc coordinates / supply "
                "three_points=[start, on_arc, end]."
            )
        arc_reseat_receipts[index] = receipt
        if receipt["applied"]:
            arc_reseat.write(entities, receipt)
            reseated_names[index] = {
                entry["entity"] for entry in receipt.get("arcs") or [] if entry.get("applicable")
            }
    dumped = [x.model_dump(exclude_none=True) for x in result]
    for index, receipt in arc_reseat_receipts.items():
        dumped[index]["arc_reseat_receipt"] = receipt
    for index, audit in arc_audits.items():
        dumped[index]["arc_input_audit"] = audit
    from creo_mechdog.sketch_primitives import expand_plan_sketch_primitives

    dumped = expand_plan_sketch_primitives(dumped)
    for index, missing in defaulted_extrude_fields.items():
        dumped[index]["defaulted_fields"] = missing
    # BUG-241: the arc normaliser can move a requested endpoint onto the
    # declared circle. Publish that move on the operation instead of leaving it
    # silent, so the endpoint policy can follow the point that is really built.
    # BUG-242/#4: an arc already re-seated onto both requested endpoints is
    # skipped; its correction is the arc_reseat receipt, not an endpoint move.
    for index, operation in enumerate(dumped):
        entities = getattr(result[index], "entities", None)
        if not isinstance(entities, list):
            continue
        degenerate_warnings, degenerate_fallbacks = arc_degenerate_audit(entities)
        if degenerate_fallbacks:
            fallback_by_name = {item["entity"]: item for item in degenerate_fallbacks}
            new_entities = []
            for raw_ent in operation.get("entities") or []:
                fb = fallback_by_name.get(raw_ent.get("name"))
                if fb is not None and raw_ent.get("type") == "arc":
                    line_ent: dict[str, Any] = {
                        "type": "line",
                        "name": raw_ent["name"],
                        "start": fb["start"],
                        "end": fb["end"],
                    }
                    if raw_ent.get("construction"):
                        line_ent["construction"] = True
                    new_entities.append(line_ent)
                else:
                    new_entities.append(raw_ent)
            operation["entities"] = new_entities
            operation["arc_degenerate_fallback"] = degenerate_fallbacks
        if degenerate_warnings:
            operation["arc_degenerate"] = degenerate_warnings
        dir_receipt = arc_direction_receipt(entities)
        if dir_receipt:
            operation["arc_direction_resolved"] = dir_receipt
        skip = set(reseated_names.get(index) or ()) | {
            item["entity"] for item in degenerate_fallbacks
        }
        record = arc_endpoint_normalization(entities, skip_names=skip or None)
        if record is not None and record["max_move_mm"] > 0.0:
            operation["arc_endpoint_normalization"] = record
    # B4/F08 / FEAT-075: the contract owns the scope rules (single body, cut only,
    # blind or through_all, no new_body), so the plan path and creo_extrude share
    # one authority instead of two schema-level approximations.
    for index, operation in enumerate(dumped):
        if operation.get("op") != "extrude":
            continue
        verdict = f08_contract.validate_scope(operation)
        if not verdict["accepted"]:
            raise ValueError(
                f"operations[{index}].scope: {f08_contract.error_message(verdict['code'])}"
            )
    validate_linear_pattern_leaders(dumped)

    def finite(x):
        if isinstance(x, float) and not math.isfinite(x):
            raise ValueError("All numeric values must be finite")
        if isinstance(x, list):
            for v in x:
                finite(v)
        if isinstance(x, dict):
            for v in x.values():
                finite(v)

    finite(dumped)
    for index, operation in enumerate(dumped):
        if operation["op"] in ("sketch", "airfoil_sketch") and isinstance(operation["plane"], dict):
            validate_sketch_plane_frame(operation["plane"], f"operations[{index}].plane")
    # FEAT-052: recolor_assembly paints only components that already exist
    # before the plan runs; a label this same plan creates with
    # assemble_component is refused instead of silently matching the
    # component once the plan has built it.
    plan_components = {op["label"] for op in dumped if op["op"] == "assemble_component"}
    for index, operation in enumerate(dumped):
        if operation["op"] != "recolor_assembly":
            continue
        members = [ref for refs in (operation.get("families") or {}).values() for ref in refs]
        offenders = sorted({ref for ref in members if ref in plan_components})
        if offenders:
            raise ValueError(
                f"operations[{index}]: recolor_assembly only selects components that already "
                "exist before the plan runs; these labels are created by assemble_component "
                f"operations inside the same plan: {offenders}"
            )

    # FEAT-053: a through_points reference names datum_points feature labels
    # created earlier in this same plan. Each producer must be a single-point
    # datum_points operation; a plan cannot forward-reference features that do
    # not exist yet when the plane runs, and it never guesses a point out of a
    # multi-point feature.
    producers: dict[str, tuple[int, str, int]] = {}
    for index, operation in enumerate(dumped):
        label = operation.get("label")
        if isinstance(label, str):
            point_count = len(operation["points"]) if operation["op"] == "datum_points" else -1
            producers[label] = (index, operation["op"], point_count)
    for index, operation in enumerate(dumped):
        if operation["op"] != "datum_plane":
            continue
        reference = operation.get("reference") or {}
        if not isinstance(reference, dict) or reference.get("kind") != "through_points":
            continue
        for slot, label in enumerate(reference.get("points") or []):
            where = f"operations[{index}].reference.points[{slot}]"
            entry = producers.get(label)
            if entry is None:
                raise ValueError(
                    f"{where}: through_points label '{label}': this plan does not create it "
                    "(must be created by a single-point datum_points operation earlier in the same "
                    "plan; multi-point datum_points operations do not expose per-point labels)"
                )
            producer_index, producer_op, point_count = entry
            if producer_index == index:
                raise ValueError(
                    f"{where}: through_points label '{label}' is the plane's own label; "
                    "the three points must be created earlier in the same plan"
                )
            if producer_index > index:
                raise ValueError(
                    f"{where}: through_points label '{label}' is created later in this "
                    f"plan (operations[{producer_index}]); the three points must exist "
                    "before the datum_plane runs"
                )
            if producer_op != "datum_points":
                raise ValueError(
                    f"{where}: through_points label '{label}' is created by "
                    f"operations[{producer_index}] (op '{producer_op}'); through_points "
                    "requires a datum_points feature"
                )
            if point_count != 1:
                raise ValueError(
                    f"{where}: datum_points label '{label}' defines {point_count} points; "
                    "through_points requires a single-point datum_points feature"
                )

    # FEAT-065/M3: a surface_loft convergence point named by label must, when
    # this same plan creates it, be an earlier single-point datum_points
    # feature. A label from an earlier plan is checked by the native resolver.
    for index, operation in enumerate(dumped):
        if operation["op"] != "surface_loft":
            continue
        for slot, value in enumerate(operation.get("sections") or []):
            if not isinstance(value, dict) or value.get("kind") != "datum_point_feature":
                continue
            entry = producers.get(value.get("label"))
            if entry is None:
                continue
            where = f"operations[{index}].sections[{slot}]"
            producer_index, producer_op, point_count = entry
            if producer_index >= index:
                raise ValueError(
                    f"{where}: convergence point label '{value['label']}' is created by "
                    f"operations[{producer_index}], not before the surface_loft; create the "
                    "point earlier in the plan"
                )
            if producer_op != "datum_points" or point_count != 1:
                raise ValueError(
                    f"{where}: convergence point label '{value['label']}' is created by "
                    f"operations[{producer_index}] (op '{producer_op}'"
                    + (f", {point_count} points" if producer_op == "datum_points" else "")
                    + "); a convergence end needs a single-point datum_points feature"
                )

    # BUG-115: a thicken that names the quilt_feature of a surface_trim fails on
    # hardware 3/3 with ProFeatureGeomitemVisit(PRO_QUILT) = -4 when the trim's
    # own target quilt is also created in that same plan: the fresh chain
    # fill -> trim -> thicken has not regenerated yet when thicken visits it.
    # The proven working projected_dependency route trims an older quilt, so the
    # guard only refuses the all-new same-plan chain. Refuse before a job exists
    # and give an executable alternative instead of relaying the raw -4.
    quilt_producers = {
        operation["label"]: index
        for index, operation in enumerate(dumped)
        if operation["op"] in ("surface_fill", "surface_trim")
        and isinstance(operation.get("label"), str)
    }
    for index, operation in enumerate(dumped):
        if operation["op"] != "thicken":
            continue
        reference = operation.get("reference") or {}
        if not isinstance(reference, dict) or reference.get("kind") != "quilt_feature":
            continue
        label = reference.get("label")
        trim_index = quilt_producers.get(label)
        if trim_index is None or trim_index >= index:
            continue
        trim = dumped[trim_index]
        if trim["op"] != "surface_trim":
            continue
        target = trim.get("target") or {}
        target_label = target.get("label") if isinstance(target, dict) else None
        target_index = quilt_producers.get(target_label)
        if (
            target.get("kind") != "quilt_feature"
            or target_index is None
            or target_index >= trim_index
        ):
            continue
        raise ValueError(
            f"operations[{index}].reference: thicken names quilt_feature '{label}' from "
            f"operations[{trim_index}], whose own target quilt '{target_label}' is created in "
            f"operations[{target_index}] of the same plan; Creo returns "
            "ProFeatureGeomitemVisit(PRO_QUILT) -4 before the fresh trim chain regenerates "
            "(BUG-115). Submit fill/trim first, then submit thicken in a second plan referencing "
            "the existing quilt feature, or pass an explicit {kind:'quilt',id:N} read back from "
            "creo_inspect_model."
        )

    def references(x, path: str):
        if isinstance(x, list):
            for index, v in enumerate(x):
                references(v, f"{path}[{index}]")
        if isinstance(x, dict):
            if "kind" in x:
                k = x["kind"]
                if k in ("surface", "edge", "axis", "curve", "dimension", "csys", "point", "quilt"):
                    if type(x.get("id")) is not int or x["id"] < 0:
                        raise ValueError("Model item reference requires a nonnegative integer id")
                elif k == "feature":
                    if ("label" in x) == ("id" in x):
                        raise ValueError("Feature reference requires one label or id")
                elif k in (
                    "datum_feature",
                    "datum_axis_feature",
                    "sketch_curves",
                    "quilt_feature",
                    "datum_csys_feature",
                    "datum_point_feature",
                ):
                    if not isinstance(x.get("label"), str):
                        raise ValueError("Datum reference requires a label")
                elif k in ("plane", "datum_plane"):
                    validate_planar_reference(x, path)
                elif k == "through_points":
                    # FEAT-053: the three-point datum_plane reference. Its shape
                    # is validated by PlaneOp and its producers by the plan-level
                    # check below; nothing else accepts this kind.
                    pass
                elif k == "sketch_points":
                    # DEV-100 (§8): two 2D points in the revolve sketch frame.
                    # Validated by RevolveAxis / normalize_revolve_axis.
                    pass
                elif k == "edge_geometry":
                    # R10: a flange attachment edge named by its two current
                    # endpoints. Shape and bounds are enforced by
                    # SheetmetalFlangeOp.edge_is_a_current_reference; every other
                    # operation rejects the kind in its own field validator.
                    pass
                elif k == geometry_selectors.GEOMETRY_SELECTOR_KIND:
                    geometry_selectors.validate_geometry_selector(x, path)
                elif k == geometry_selectors.EDGE_FILTER_KIND:
                    geometry_selectors.validate_edge_filter(x, path)
                elif k == "bodies":
                    # B4/F08: scope.kind names a body set, not a model reference.
                    # f08_contract owns its shape (kind + body_ids) and the
                    # plan-level check above already rejected invalid scopes.
                    pass
                elif k not in ("body", "part", "default_csys"):
                    raise ValueError(f"Unsupported model reference kind: {k}")
            for key, v in x.items():
                references(v, f"{path}.{key}")

    def coaxial_outside_constraints(value: Any, path: str) -> None:
        # BUG-132: coaxial='any' relaxes a constraint's cylinder choice. Any
        # other operation must name one face; only component_constraints and an
        # assemble_component constraint list may carry it.
        if isinstance(value, dict):
            if (
                value.get("kind") == geometry_selectors.GEOMETRY_SELECTOR_KIND
                and value.get("coaxial") is not None
            ):
                raise ValueError(
                    f"{path}: coaxial is only valid on a component_constraints "
                    "insert/concentric reference"
                )
            for key, item in value.items():
                coaxial_outside_constraints(item, f"{path}.{key}")
        elif isinstance(value, list):
            for position, item in enumerate(value):
                coaxial_outside_constraints(item, f"{path}[{position}]")

    for index, operation in enumerate(dumped):
        if operation["op"] not in ("component_constraints", "assemble_component"):
            coaxial_outside_constraints(operation, f"operations[{index}]")
    references([op for op in dumped if not op["op"].startswith("drawing_")], "operations")
    sketches = {
        op["label"]: op
        for op in dumped
        if op["op"] == "sketch" and isinstance(op.get("entities"), list)
    }
    for index, operation in enumerate(dumped):
        # A solid extrude/revolve consumes the sketch section as one profile;
        # thin features may legitimately use open chains. Only same-plan sketch
        # definitions are visible here, so references to earlier jobs stay with
        # the native solver.
        if (
            operation["op"] in ("extrude", "revolve")
            and isinstance(operation.get("sketch"), str)
            and operation.get("mode") != "surface"
            and operation.get("thin") is None
        ):
            source = sketches.get(operation["sketch"])
            if source:
                entities_to_check = source["entities"]
                if source.get("snap_endpoints"):
                    from creo_mechdog import endpoint_welding

                    preview = endpoint_welding.prepare_endpoint_weld(
                        source["entities"],
                        policy=source.get("endpoint_policy", "report"),
                        max_move_mm=source.get("max_endpoint_move_mm"),
                        snap=True,
                        cluster_tolerance_mm=source.get("closure_tolerance_mm"),
                    )
                    snapped = preview.get("_snapped_entities")
                    if isinstance(snapped, list):
                        entities_to_check = snapped
                try:
                    validate_solid_profile(
                        entities_to_check,
                        source.get("dimensioning", "auto"),
                        operation["op"],
                        source.get("closure_tolerance_mm") or CLOSURE_TOLERANCE_MM,
                        arc_audit=source.get("arc_input_audit"),
                    )
                except ValueError as error:
                    raise ValueError(f"operations[{index}]: {error}") from error
        # DEV-051 T03 / BUG-032: the sheetmetal first wall is defined by one open
        # straight line only. A section from an earlier job is enforced by the
        # native operation; a same-plan section is rejected before modelling.
        if operation["op"] == "sheetmetal_wall" and isinstance(operation.get("sketch"), str):
            source = sketches.get(operation["sketch"])
            if source:
                problem = first_wall_section_problem(source["entities"])
                if problem:
                    raise ValueError(f"operations[{index}]: {problem}")
    return dumped
