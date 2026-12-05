"""FEAT-119: the sketched bend operation contract (offline).

The live driver proves the bend builds and folds on Creo 10
(``tools/test_feat119_sketched_bend.py``). These cases pin the request contract
so a malformed bend is refused before a job exists: exactly one bend-line route
(sketch or curves), sane angle/radius, and the native ProBendSide names.
"""

import unittest

from creo_mechdog.schema import validate_operations


def bend(**overrides):
    operation = {
        "op": "sheetmetal_bend",
        "label": "bend1",
        "sketch": "bend_line",
        "angle_deg": 90,
        "radius": 1.0,
    }
    operation.update(overrides)
    return operation


class SheetmetalBendContractTests(unittest.TestCase):
    def test_sketch_route_is_accepted(self):
        dumped = validate_operations([bend()])[0]
        self.assertEqual(dumped["sketch"], "bend_line")
        self.assertIsNone(dumped.get("curves"))
        self.assertEqual(dumped["fixed_side"], "one")
        self.assertEqual(dumped["bend_location"], "one")
        self.assertEqual(dumped["direction"], "one")
        self.assertEqual(dumped["angle_type"], "external")
        self.assertEqual(dumped["radius_side"], "inside")

    def test_curve_route_is_accepted_without_a_surface(self):
        dumped = validate_operations([bend(sketch=None, curves=[{"kind": "curve", "id": 108}])])[0]
        self.assertEqual(dumped["curves"], [{"kind": "curve", "id": 108}])
        self.assertIsNone(dumped.get("sketch"))

    def test_both_routes_at_once_are_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(curves=[{"kind": "curve", "id": 108}])])
        self.assertIn("either curves or sketch", str(caught.exception))

    def test_neither_route_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(sketch=None)])
        self.assertIn("requires curves", str(caught.exception))

    def test_empty_curves_are_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(sketch=None, curves=[])])
        self.assertIn("non-empty array", str(caught.exception))

    def test_curve_entries_need_a_kind(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(sketch=None, curves=[{"id": 108}])])
        self.assertIn("require {kind:...} references", str(caught.exception))

    def test_rectangular_relief_is_accepted(self):
        dumped = validate_operations(
            [
                bend(
                    relief={
                        "type": "rectangular",
                        "ends": "both",
                        "width": 2.0,
                        "depth": 2.0,
                    }
                )
            ]
        )[0]
        self.assertEqual(
            dumped["relief"],
            {"type": "rectangular", "ends": "both", "width": 2.0, "depth": 2.0},
        )

    def test_rectangular_relief_without_dimensions_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(relief={"type": "rectangular"})])
        self.assertIn("requires width", str(caught.exception))

    def test_relief_none_with_dimensions_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(relief={"type": "none", "width": 2.0})])
        self.assertIn("takes no width or depth", str(caught.exception))

    def test_obround_rip_and_stretch_reliefs_are_accepted(self):
        obround = validate_operations(
            [bend(relief={"type": "obround", "ends": "both", "width": 2.0, "depth": 2.0})]
        )[0]
        self.assertEqual(obround["relief"]["type"], "obround")
        for kind in ("rip", "stretch"):
            dumped = validate_operations([bend(relief={"type": kind, "ends": "side1"})])[0]
            self.assertEqual(dumped["relief"], {"type": kind, "ends": "side1"})
            with self.assertRaises(ValueError):
                validate_operations([bend(relief={"type": kind, "width": 2.0})])

    def test_unsupported_relief_type_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([bend(relief={"type": "param", "width": 2.0, "depth": 2.0})])

    def test_bend_location_accepts_both(self):
        dumped = validate_operations([bend(bend_location="both")])[0]
        self.assertEqual(dumped["bend_location"], "both")

    def test_angle_must_be_inside_zero_and_one_eighty(self):
        for angle in (0, 180, -90, 181):
            with self.subTest(angle=angle):
                with self.assertRaises(ValueError):
                    validate_operations([bend(angle_deg=angle)])

    def test_a_boolean_angle_is_not_a_number(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations([bend(angle_deg=True)])
        self.assertIn("not a boolean", str(caught.exception))

    def test_radius_must_be_positive(self):
        with self.assertRaises(ValueError):
            validate_operations([bend(radius=0)])

    def test_side_names_are_the_native_enum(self):
        with self.assertRaises(ValueError):
            validate_operations([bend(fixed_side="left")])
        dumped = validate_operations([bend(direction="two")])[0]
        self.assertEqual(dumped["direction"], "two")

    def test_unknown_fields_are_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([bend(flip=True)])

    def test_the_bend_runs_after_the_sketch_it_consumes(self):
        dumped = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "bend_line",
                    "entities": [
                        {
                            "type": "line",
                            "name": "fold",
                            "start": [100.0, 0.0],
                            "end": [100.0, 100.0],
                        }
                    ],
                },
                bend(),
            ]
        )
        self.assertEqual([operation["op"] for operation in dumped], ["sketch", "sheetmetal_bend"])


if __name__ == "__main__":
    unittest.main()
