"""MCP-P10-01/04/05 request contracts from the 2026-12-05 validation report.

The native receipts are proven live (``tools/test_p10_feedback_fixes.py``);
these cases pin the Python admission boundary so a malformed polygon wall or
the new flange rejection flag never reaches a job.
"""

import unittest

from creo_mechdog.native_planar_wall import declared_names, result_projection
from creo_mechdog.schema import validate_operations
from creo_mechdog.sheetmetal import SOLID_ADD_UNSUPPORTED, solid_add_on_sheetmetal_problem


def wall(**overrides):
    operation = {
        "op": "sheetmetal_planar_wall",
        "label": "plate",
        "thickness": 2.0,
        "length": 40.0,
        "width": 30.0,
    }
    operation.update(overrides)
    return operation


class PlanarWallProfileTests(unittest.TestCase):
    def test_rectangle_is_still_accepted(self):
        dumped = validate_operations([wall()])[0]
        self.assertEqual(dumped["length"], 40.0)
        self.assertEqual(dumped["width"], 30.0)
        self.assertIsNone(dumped.get("profile"))

    def test_closed_polygon_is_accepted_without_length_width(self):
        dumped = validate_operations(
            [wall(length=None, width=None, profile=[[-20, -15], [20, -15], [20, 15], [-20, 15]])]
        )[0]
        self.assertEqual(
            dumped["profile"], [[-20.0, -15.0], [20.0, -15.0], [20.0, 15.0], [-20.0, 15.0]]
        )
        self.assertIsNone(dumped.get("length"))
        self.assertIsNone(dumped.get("width"))

    def test_profile_and_length_are_mutually_exclusive(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([wall(profile=[[0, 0], [10, 0], [10, 10]], length=10.0)])
        self.assertIn("either profile or length/width", str(caught.exception))

    def test_a_wall_needs_a_profile_or_both_rectangle_dimensions(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([wall(width=None)])
        self.assertIn("needs either length and width", str(caught.exception))

    def test_repeated_final_profile_point_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations(
                [wall(length=None, width=None, profile=[[0, 0], [10, 0], [10, 10], [0, 0]])]
            )
        self.assertIn("omit the duplicated final point", str(caught.exception))

    def test_degenerate_profile_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([wall(length=None, width=None, profile=[[0, 0], [5, 0], [10, 0]])])
        self.assertIn("encloses no area", str(caught.exception))

    def test_non_finite_profile_component_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations(
                [wall(length=None, width=None, profile=[[0, 0], [10, float("nan")], [10, 10]])]
            )
        self.assertIn("must be finite", str(caught.exception))


class PolygonReceiptTests(unittest.TestCase):
    def receipt(self, **overrides):
        values = {
            "op": "sheetmetal_planar_wall",
            "feature": "plate",
            "feature_id": 10,
            "sketch": "plate_sk",
            "form": "polygon",
            "thickness": 2.0,
            "direction": "negative",
            "origin": [0.0, 0.0],
            "dimension_count": 8,
            "sheetmetal_body": True,
            "profile_area_mm2": 1200.0,
            "profile_points": [[-20.0, -15.0], [20.0, -15.0], [20.0, 15.0], [-20.0, 15.0]],
            "volume_mm3": 2400.0,
            "envelope": {
                "u": {"min": -20.0, "max": 20.0},
                "v": {"min": -15.0, "max": 15.0},
                "n": {"min": -2.0, "max": 0.0},
            },
        }
        values.update(overrides)
        return values

    def test_a_consistent_polygon_receipt_verifies(self):
        projection = result_projection(self.receipt())
        self.assertEqual(projection["problems"], [])
        self.assertTrue(projection["verified"])
        self.assertEqual(projection["form"], "polygon")

    def test_area_must_match_the_echoed_points(self):
        projection = result_projection(self.receipt(profile_area_mm2=999.0))
        self.assertTrue(any("does not match the echoed" in p for p in projection["problems"]))

    def test_envelope_must_match_the_echoed_points(self):
        envelope = self.receipt()["envelope"] | {"u": {"min": -25.0, "max": 20.0}}
        projection = result_projection(self.receipt(envelope=envelope))
        self.assertTrue(any("polygon envelope u" in p for p in projection["problems"]))

    def test_normal_span_must_equal_the_gauge(self):
        envelope = self.receipt()["envelope"] | {"n": {"min": -3.0, "max": 0.0}}
        projection = result_projection(self.receipt(envelope=envelope))
        self.assertTrue(any("along the sketch normal" in p for p in projection["problems"]))

    def test_missing_points_are_refused(self):
        projection = result_projection(self.receipt(profile_points=None))
        self.assertTrue(any("no usable profile_points" in p for p in projection["problems"]))

    def test_malformed_point_is_refused(self):
        projection = result_projection(
            self.receipt(profile_points=[[-20.0, -15.0], [20.0, "x"], [20.0, 15.0]])
        )
        self.assertTrue(any("is not a finite [u, v]" in p for p in projection["problems"]))


class FlangeAdjacentMaterialTests(unittest.TestCase):
    def flange(self, **overrides):
        operation = {
            "op": "sheetmetal_flange",
            "label": "lip",
            "edge": {"kind": "edge", "id": 133},
            "height": 30.0,
            "angle": 90.0,
            "radius": 0.5,
        }
        operation.update(overrides)
        return operation

    def test_rejection_flag_defaults_to_report_only(self):
        dumped = validate_operations([self.flange()])[0]
        self.assertFalse(dumped["reject_adjacent_material_loss"])

    def test_rejection_flag_is_serialized_when_requested(self):
        dumped = validate_operations([self.flange(reject_adjacent_material_loss=True)])[0]
        self.assertTrue(dumped["reject_adjacent_material_loss"])

    def test_rejection_flag_rejects_text(self):
        with self.assertRaises(ValueError):
            validate_operations([self.flange(reject_adjacent_material_loss="yes")])


class SolidAddGuidanceTests(unittest.TestCase):
    def test_sheetmetal_add_block_names_the_verified_route(self):
        problem = solid_add_on_sheetmetal_problem(
            [{"op": "extrude", "label": "boss", "mode": "add"}]
        )
        self.assertTrue(problem.startswith(SOLID_ADD_UNSUPPORTED))
        self.assertIn("new_body=true", problem)
        self.assertIn("Creo 10", problem)
        self.assertIn("non-sheetmetal", problem)


class FlangeAutoReliefTests(unittest.TestCase):
    def flange(self, **overrides):
        operation = {
            "op": "sheetmetal_flange",
            "label": "lip",
            "edge": {"kind": "edge", "id": 133},
            "height": 30.0,
            "angle": 90.0,
            "radius": 0.5,
        }
        operation.update(overrides)
        return operation

    def test_auto_relief_defaults_true(self):
        self.assertTrue(validate_operations([self.flange()])[0]["auto_relief"])

    def test_auto_relief_can_be_disabled(self):
        dumped = validate_operations([self.flange(auto_relief=False)])[0]
        self.assertFalse(dumped["auto_relief"])

    def test_auto_relief_rejects_text(self):
        with self.assertRaises(ValueError):
            validate_operations([self.flange(auto_relief="no")])

    def test_explicit_relief_is_kept_beside_auto_relief(self):
        dumped = validate_operations([self.flange(relief={"type": "none"}, auto_relief=False)])[0]
        self.assertEqual(dumped["relief"]["type"], "none")
        self.assertFalse(dumped["auto_relief"])


class BendHeightRouteTests(unittest.TestCase):
    def bend(self, **overrides):
        operation = {
            "op": "sheetmetal_bend",
            "label": "ear",
            "curves": [{"kind": "curve", "id": 77}],
            "angle_deg": 90.0,
            "radius": 0.5,
        }
        operation.update(overrides)
        return operation

    def test_height_is_optional(self):
        dumped = validate_operations([self.bend()])[0]
        self.assertIsNone(dumped.get("height"))
        self.assertFalse(dumped["fallback_flip"])
        self.assertEqual(dumped["fallback_tolerance_mm"], 1e-3)

    def test_height_and_flip_are_serialized(self):
        dumped = validate_operations(
            [self.bend(height=30.0, fallback_flip=True, fallback_tolerance_mm=0.01)]
        )[0]
        self.assertEqual(dumped["height"], 30.0)
        self.assertTrue(dumped["fallback_flip"])
        self.assertEqual(dumped["fallback_tolerance_mm"], 0.01)

    def test_height_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_operations([self.bend(height=-1.0)])

    def test_bool_tolerance_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([self.bend(fallback_tolerance_mm=True)])


class AttachedWallTests(unittest.TestCase):
    def wall(self, **overrides):
        operation = {
            "op": "sheetmetal_attached_wall",
            "label": "boss",
            "length": 5.5,
            "width": 6.35,
            "thickness": 2.0,
            "plane": "XY",
            "origin": [-2.75, -20.5],
        }
        operation.update(overrides)
        return operation

    def test_rectangle_is_accepted(self):
        dumped = validate_operations([self.wall()])[0]
        self.assertEqual(dumped["length"], 5.5)
        self.assertEqual(dumped["width"], 6.35)
        self.assertIsNone(dumped.get("body_id"))

    def test_body_id_is_serialized(self):
        dumped = validate_operations([self.wall(body_id=-5778)])[0]
        self.assertEqual(dumped["body_id"], -5778)

    def test_zero_or_bool_body_id_is_refused(self):
        for value in (0, True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_operations([self.wall(body_id=value)])

    def test_label_must_leave_room_for_the_sketch(self):
        with self.assertRaises(ValueError):
            validate_operations([self.wall(label="a" * 26)])

    def test_the_driving_sketch_name_is_declared(self):
        self.assertEqual(declared_names([self.wall()]), ["boss", "boss_sk"])

    def test_boolean_origin_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([self.wall(origin=[True, 0.0])])


if __name__ == "__main__":
    unittest.main()
