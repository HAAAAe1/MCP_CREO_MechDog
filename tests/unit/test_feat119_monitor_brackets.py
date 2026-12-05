"""FEAT-119: TXT v1.7 reference geometry, independent of local Creo job files."""

import math
import unittest

from tools.monitor_bracket_checks import p08_checks, p09_checks


def saved(surfaces, bounds):
    for idx, surface in enumerate(surfaces, 1):
        surface.update(id=idx, body_id=7, sheetmetal_type=1)
    return {
        "success": True,
        "saved_file_reloaded_and_verified": True,
        "inspection": {
            "length_unit": {"name": "mm"},
            "bodies": [{"id": 7, "material": True}],
            "body_counts": {"with_material": 1},
            "bounding_box_mm": {"min": bounds[0], "max": bounds[1]},
            "surfaces": surfaces,
        },
    }


def cylinder(origin, axis, radius, box, area):
    return {
        "type": 36,
        "origin": list(origin),
        "axis": axis,
        "radius": radius,
        "bbox": box,
        "area_mm2": area,
    }


def reference_p08():
    # One complete cylinder per through-hole here. Real Creo can split them at seams.
    s = [
        cylinder([0, 65, 0], [0, 0, 1], 4, [[-4, 61, -2], [4, 69, 0]], 16 * math.pi),
        cylinder(
            [-4.125, -66, 0], [0, 0, 1], 4, [[-8.125, -70, -2], [-4.125, -62, 0]], 8 * math.pi
        ),
        cylinder([4.125, -66, 0], [0, 0, 1], 4, [[4.125, -70, -2], [8.125, -62, 0]], 8 * math.pi),
    ]
    for y in [-49.139, 49.139]:
        s.append(
            cylinder([0, 60, -18], [0, -1, 0], 4, [[-4, y - 1, -22], [4, y + 1, -14]], 16 * math.pi)
        )
    # Counts are inputs for the face-inventory check, not a synthetic CAD model.
    s.extend({"type": t} for t in [34] * 30 + [36] * 18 + [42] * 4)
    n = saved(s, [[-24.405, -75.5, -25.258], [24.405, 75.5, 0]])
    n["inspection"].update(
        volume_mm3=13724.2, total_surface_area_mm2=15292.8, center_of_gravity=[0, 0.642, -2.631]
    )
    return n


def reference_p09():
    # P09 A.3 / H.2: outer R=0.5+2, bend centre Y=-17.1, Z=-2.5.
    # Straight skin length from the tangent to the terminal cap is 6.35-2.5.
    fixed = {"type": 34, "normal": [0, 0, 1], "bbox": [[-22.25, -17.1, 0], [22.25, 19.6, 0]]}
    cap = {
        "type": 34,
        "normal": [0, 0, -1],
        "bbox": [[-22.25, -19.6, -6.35], [22.25, -17.6, -6.35]],
    }
    surfaces = [fixed, cap]
    for y in (-19.6, -17.6):
        surfaces.append(
            {"type": 34, "normal": [0, 1, 0], "bbox": [[-22.25, y, -6.35], [22.25, y, -2.5]]}
        )
    for x in (-21.25, 21.25):
        for y in (-18.6, 18.6):
            x_tip = math.copysign(22.25, x)
            y_tip = math.copysign(19.6, y)
            surfaces.append(
                cylinder(
                    [x, y, 0],
                    [0, 0, -1],
                    1,
                    [[min(x, x_tip), min(y, y_tip), -2], [max(x, x_tip), max(y, y_tip), 0]],
                    math.pi,
                )
            )
    return saved(surfaces, [[-22.25, -19.6, -6.35], [22.25, 19.6, 0]])


def failures(checks):
    return {c["name"] for c in checks if not c["passed"]}


class P08RegressionTests(unittest.TestCase):
    def test_reference_values_pass_with_unsplit_or_split_ear(self):
        n = reference_p08()
        self.assertEqual(failures(p08_checks(n)), set())
        # Split the positive ear into two halves with opposite axis orientations.
        half = n["inspection"]["surfaces"][4]
        half["bbox"][1][0] = 0
        half["area_mm2"] /= 2
        other = {**half, "id": 90, "axis": [0, 1, 0], "bbox": [[0, 48.139, -22], [4, 50.139, -14]]}
        n["inspection"]["surfaces"][36] = other  # replace an unused cylindrical fixture record
        self.assertEqual(failures(p08_checks(n)), set())

    def test_previous_geometry_fails_even_with_correct_envelope_and_net_cut(self):
        n = reference_p08()
        i = n["inspection"]
        i.update(volume_mm3=13727.463696, total_surface_area_mm2=15295.402262)
        for face in i["surfaces"][3:5]:
            face["origin"][2] = -16
            for corner in face["bbox"]:
                corner[2] += 2
        self.assertEqual(
            failures(p08_checks(n)),
            {
                "positive_ear_hole",
                "negative_ear_hole",
                "volume_mm3",
                "total_surface_area_mm2",
            },
        )

    def test_two_ears_must_be_distinct_through_holes_in_the_material_body(self):
        n = reference_p08()
        surfaces = n["inspection"]["surfaces"]
        surfaces[3]["body_id"] = 99
        surfaces[4]["bbox"][1][1] -= 1
        self.assertTrue({"negative_ear_hole", "positive_ear_hole"} <= failures(p08_checks(n)))
        surfaces[0]["axis"] = [0, 1, 0]
        surfaces[1]["area_mm2"] = math.pi
        self.assertTrue({"upper_hole", "slot_left"} <= failures(p08_checks(n)))

    def test_missing_or_malformed_measurements_fail_closed(self):
        n = reference_p08()
        i = n["inspection"]
        del i["bounding_box_mm"]
        i["total_surface_area_mm2"] = None
        i["area_mm2"] = 15292.8
        i["center_of_gravity"] = [0, float("nan"), 0]
        i["body_counts"]["with_material"] = 2
        n["saved_file_reloaded_and_verified"] = False
        self.assertTrue(
            {f"{axis}_{end}_mm" for axis in "xyz" for end in ["min", "max"]}
            | {
                "total_surface_area_mm2",
                "center_of_gravity_mm",
                "one_sheetmetal_material_body",
                "saved_and_reloaded",
            }
            <= failures(p08_checks(n))
        )

    def test_one_wrong_extreme_at_unchanged_size_fails(self):
        n = reference_p08()
        for point in n["inspection"]["bounding_box_mm"].values():
            point[0] += 0.01
        self.assertEqual(failures(p08_checks(n)), {"x_min_mm", "x_max_mm"})


class P09RegressionTests(unittest.TestCase):
    def test_reference_section_and_four_different_quarter_cylinders(self):
        self.assertEqual(failures(p09_checks(reference_p09())), set())

    def test_upward_flange_fails_even_with_nominal_overall_depth(self):
        n = reference_p09()
        i = n["inspection"]
        # Upward cap at +4.35, fixed plate extends down to -2: global depth still 6.35.
        for f in i["surfaces"][1:4]:
            f["bbox"][0][2] = 4.35 if f is i["surfaces"][1] else 0.5
            f["bbox"][1][2] = 4.35
        i["bounding_box_mm"]["min"][2] = -2
        i["bounding_box_mm"]["max"][2] = 4.35
        self.assertEqual(failures(p09_checks(n)), {"flange_direction", "flange_total_depth_mm"})

    def test_straight_extension_is_not_the_dimension_across_the_part(self):
        n = reference_p09()
        i = n["inspection"]
        for f in i["surfaces"][1:4]:
            f["bbox"][0][2] = -4.35
        i["surfaces"][1]["bbox"][1][2] = -4.35
        i["bounding_box_mm"]["min"][2] = -4.35
        self.assertEqual(failures(p09_checks(n)), {"flange_total_depth_mm"})

    def test_same_radius_elsewhere_or_same_corner_twice_does_not_fill_four_corners(self):
        n = reference_p09()
        surfaces = n["inspection"]["surfaces"]
        surfaces[4]["bbox"][0][2], surfaces[4]["bbox"][1][2] = 5, 7
        surfaces[5]["radius"] = 0.5
        surfaces[6]["origin"] = [0, 0, 0]
        surfaces[7]["axis"] = [1, 0, 0]
        self.assertEqual(sum(k.startswith("r1_") for k in failures(p09_checks(n))), 4)
        m = reference_p09()
        faces = m["inspection"]["surfaces"]
        faces[-1] = dict(faces[-2], id=88)
        self.assertIn("r1_right_positive_y", failures(p09_checks(m)))

    def test_unrelated_cap_or_missing_evidence_fails(self):
        n = reference_p09()
        n["inspection"]["surfaces"][2]["bbox"][0][2] = -5
        self.assertTrue({"flange_direction", "flange_total_depth_mm"} <= failures(p09_checks(n)))
        self.assertEqual(sum(k.startswith("r1_") for k in failures(p09_checks({}))), 4)
