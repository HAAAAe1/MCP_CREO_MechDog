"""Offline checks of saved native measurements for monitor bracket TXT v1.7 (FEAT-119).

Run python tools/monitor_bracket_checks.py p08|p09 <native_result.json>.
Checks only the named measurements; a pass is not a 57-face correspondence proof.
"""

import argparse
import json
import math
from pathlib import Path

MM_TOL = 0.005  # TXT Appendix A.2, sheet-metal directional extrema
REL_TOL = 0.0001  # TXT P08 section ⑤, volume and surface area
P08_VOLUME = 13724.2
P08_AREA = 15292.8
EAR_Z = -18.0


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def near(value, target, tol=MM_TOL):
    return finite(value) and abs(value - target) <= tol


def vec(value):
    return isinstance(value, (tuple, list)) and len(value) == 3 and all(map(finite, value))


def box3(value):
    return (
        isinstance(value, (tuple, list))
        and len(value) == 2
        and all(map(vec, value))
        and all(a <= b for a, b in zip(*value))
    )


def parallel(vector, axis):
    if not vec(vector):
        return False
    norm = math.hypot(*vector)
    # Sign and magnitude of an axis direction do not affect the axis line.
    return norm > 0 and math.hypot(*(v for i, v in enumerate(vector) if i != axis)) <= 1e-6 * norm


def check(name, passed, actual, expected):
    return {"name": name, "passed": bool(passed), "actual": actual, "expected": expected}


def mapping(value):
    return value if isinstance(value, dict) else {}


def material_faces(inspection):
    bodies = inspection.get("bodies")
    if not isinstance(bodies, list):
        return []
    ids = [b.get("id") for b in bodies if isinstance(b, dict) and b.get("material") is True]
    faces = inspection.get("surfaces")
    if len(ids) != 1 or type(ids[0]) is not int or not isinstance(faces, list):
        return []
    return [s for s in faces if isinstance(s, dict) and s.get("body_id") == ids[0]]


def cylinder_band(faces, name, axis, center, radius, bounds, fraction, span=None, overlap=None):
    """Match a full, half or quarter cylinder, including separate seam patches.

    center and bounds are in the two transverse coordinates, in XYZ order.
    Axial span is fixed for holes; corner blends may extend past the fixed plate.
    """
    across = [i for i in range(3) if i != axis]
    matches = []
    for face in faces:
        origin, box = face.get("origin"), face.get("bbox")
        if not (
            face.get("type") == 36
            and near(face.get("radius"), radius)
            and parallel(face.get("axis"), axis)
            and vec(origin)
            and box3(box)
            and all(near(origin[i], target) for i, target in zip(across, center))
        ):
            continue
        if overlap and min(box[1][axis], overlap[1]) - max(box[0][axis], overlap[0]) <= MM_TOL:
            continue
        if span and not all(near(point[axis], target) for point, target in zip(box, span)):
            continue
        matches.append(face)
    ids = [f.get("id") for f in matches]
    valid = bool(matches) and all(type(i) is int for i in ids) and len(set(ids)) == len(ids)
    area = 0.0
    axial = []
    if valid:
        axial = [min(f["bbox"][0][axis] for f in matches), max(f["bbox"][1][axis] for f in matches)]
        for f in matches:
            if not finite(f.get("area_mm2")) or f["area_mm2"] <= 0:
                valid = False
                break
            area += f["area_mm2"]
        for i, (lo, hi) in zip(across, bounds):
            valid &= near(min(f["bbox"][0][i] for f in matches), lo)
            valid &= near(max(f["bbox"][1][i] for f in matches), hi)
        height = axial[1] - axial[0]
        nominal_area = math.tau * radius * height * fraction
        valid &= height > MM_TOL and near(area, nominal_area, MM_TOL * math.tau * (radius + height))
    return check(
        name,
        valid,
        {"face_ids": ids, "span": axial, "area_mm2": area},
        {
            "radius": radius,
            "axis": "XYZ"[axis],
            "center": center,
            "bounds": bounds,
            "span": span,
            "circumference_fraction": fraction,
        },
    )


def saved_geometry(native):
    native = mapping(native)
    insp = mapping(native.get("inspection"))
    faces = material_faces(insp)
    counts = mapping(insp.get("body_counts"))
    unit = mapping(insp.get("length_unit")).get("name")
    checks = [
        check(
            "saved_and_reloaded",
            native.get("success") is True
            and native.get("saved_file_reloaded_and_verified") is True,
            [native.get("success"), native.get("saved_file_reloaded_and_verified")],
            [True, True],
        ),
        check(
            "millimetres",
            unit == "mm",
            unit,
            "mm",
        ),
        check(
            "one_sheetmetal_material_body",
            type(counts.get("with_material")) is int
            and counts["with_material"] == 1
            and any(f.get("sheetmetal_type") in (1, 2) for f in faces),
            counts.get("with_material"),
            1,
        ),
    ]
    return insp, faces, checks


def ear_hole_checks(faces):
    checks = []
    for side, y in (("negative", -49.139), ("positive", 49.139)):
        checks.append(
            cylinder_band(
                faces,
                f"{side}_ear_hole",
                1,
                (0, EAR_Z),
                4,
                ((-4, 4), (EAR_Z - 4, EAR_Z + 4)),
                1,
                (y - 1, y + 1),
            )
        )
    return checks


def p08_checks(native):
    insp, faces, checks = saved_geometry(native)
    envelope = mapping(insp.get("bounding_box_mm"))
    limits = [envelope.get("min"), envelope.get("max")]
    for i, (axis, lo, hi) in enumerate(zip("xyz", (-24.405, -75.5, -25.258), (24.405, 75.5, 0))):
        for side, point, target in zip(("min", "max"), limits, (lo, hi)):
            actual = point[i] if vec(point) else None
            checks.append(check(f"{axis}_{side}_mm", near(actual, target), actual, target))
    for key, target in (("volume_mm3", P08_VOLUME), ("total_surface_area_mm2", P08_AREA)):
        actual = insp.get(key)
        checks.append(check(key, near(actual, target, REL_TOL * target), actual, target))

    center = insp.get("center_of_gravity")
    reference = (0, 0.642, -2.631)
    checks.append(
        check(
            "center_of_gravity_mm",
            vec(center) and all(near(v, ref, 0.001) for v, ref in zip(center, reference)),
            center,
            reference,
        )
    )
    # Raw analytic face inventory is a necessary check, not cross-CAD face correspondence.
    planes = sum(f.get("type") == 34 for f in faces)
    cylinders = sum(f.get("type") == 36 for f in faces)
    census = (planes, cylinders, len(faces) - planes - cylinders)
    checks.append(check("plane_cylinder_other_faces", census == (30, 23, 4), census, (30, 23, 4)))
    checks.extend(ear_hole_checks(faces))
    checks.append(
        cylinder_band(faces, "upper_hole", 2, (0, 65), 4, ((-4, 4), (61, 69)), 1, (-2, 0))
    )
    for side, x in (("left", -4.125), ("right", 4.125)):
        x_range = (x - 4, x) if x < 0 else (x, x + 4)
        checks.append(
            cylinder_band(
                faces, f"slot_{side}", 2, (x, -66), 4, (x_range, (-70, -62)), 0.5, (-2, 0)
            )
        )
    return checks


def p09_checks(native):
    insp, faces, checks = saved_geometry(native)
    # TXT P09 and H.2: fixed plate top Z=0; terminal cap crosses both flange
    # skins Y=-19.6/-17.6. Isolate this face before measuring its signed offset.
    planes = [
        f["bbox"]
        for f in faces
        if f.get("type") == 34
        and parallel(f.get("normal"), 2)
        and box3(f.get("bbox"))
        and near(f["bbox"][0][2], f["bbox"][1][2])
    ]
    tops = [
        b[0][2]
        for b in planes
        if near(b[0][2], 0) and b[0][0] < 0 < b[1][0] and b[0][1] < 0 < b[1][1]
    ]
    ends = [
        b[0][2]
        for b in planes
        if near(b[0][1], -19.6) and near(b[1][1], -17.6) and b[0][0] < 0 < b[1][0]
    ]
    # The narrow cap must actually terminate both vertical skins on the attached edge.
    for y in (-19.6, -17.6):
        skins = [
            f["bbox"]
            for f in faces
            if f.get("type") == 34
            and parallel(f.get("normal"), 1)
            and box3(f.get("bbox"))
            and f["bbox"][1][2] - f["bbox"][0][2] > MM_TOL
            and near(f["bbox"][0][1], y)
            and near(f["bbox"][1][1], y)
            and f["bbox"][0][0] < 0 < f["bbox"][1][0]
        ]
        ends = [z for z in ends if any(near(z, b[0][2]) or near(z, b[1][2]) for b in skins)]
    offset = ends[0] - tops[0] if len(ends) == len(tops) == 1 else None
    checks.append(
        check(
            "flange_direction",
            finite(offset) and offset < -2,
            offset,
            "free edge below fixed plate bottom (-2 mm)",
        )
    )
    bbox = mapping(insp.get("bounding_box_mm"))
    box = [bbox.get("min"), bbox.get("max")]
    total = box[1][2] - box[0][2] if box3(box) else None
    checks.append(
        check(
            "flange_total_depth_mm",
            near(offset, -6.35) and near(total, 6.35),
            {"cap_minus_plate": offset, "overall_depth": total},
            {"cap_minus_plate": -6.35, "overall_depth": 6.35},
        )
    )
    for x in (-21.25, 21.25):
        for y in (-18.6, 18.6):
            # One vertical tangent quarter-cylinder at each distinct plate corner.
            side = "left" if x < 0 else "right"
            end = "negative_y" if y < 0 else "positive_y"
            bounds = [sorted((v, v + math.copysign(1, v))) for v in (x, y)]
            checks.append(
                cylinder_band(
                    faces, f"r1_{side}_{end}", 2, (x, y), 1, bounds, 0.25, overlap=(-2, 0)
                )
            )
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("p08", "p09"))
    parser.add_argument("native_result", type=Path)
    args = parser.parse_args(argv)
    native = json.loads(args.native_result.read_text(encoding="utf-8"))
    checks = (p08_checks if args.part == "p08" else p09_checks)(native)
    passed = all(c["passed"] for c in checks)
    print(json.dumps({"part": args.part, "passed": passed, "checks": checks}, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
