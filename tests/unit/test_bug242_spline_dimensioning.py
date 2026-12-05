"""BUG-242/#3: interpolating spline dimensioning guidance.

Creo's standard point references expose no internal interpolation-point index,
so an interpolating ``spline`` cannot be held point by point in coordinate
dimensioning.  The executable alternative is ``dimensioning='autodim'`` with
an explicit ``geometry_tolerance_mm``; the exact ``b_spline`` control-point
form still accepts coordinates, but the same point list is a different curve
there.  These tests pin that contract and keep the old rejection path working.
"""

from __future__ import annotations

import unittest

from pydantic import ValidationError

from creo_mechdog.schema import validate_operations

SPLINE_POINTS = [[0.0, 0.0], [25.0, 20.0], [50.0, 25.0], [75.0, 20.0], [100.0, 0.0]]
CLOSING_LINE = {"type": "line", "name": "base", "start": [100.0, 0.0], "end": [0.0, 0.0]}
SPLINE_ENTITY = {"type": "spline", "name": "s", "points": SPLINE_POINTS}
B_SPLINE_ENTITY = {
    "type": "b_spline",
    "name": "b",
    "degree": 3,
    "control_points": [[0.0, 0.0], [25.0, 30.0], [75.0, 30.0], [100.0, 0.0]],
}


def sketch(entities, **overrides):
    operation = {"op": "sketch", "label": "wave", "plane": "XY", "entities": entities}
    operation.update(overrides)
    return operation


class SplineDimensioningGuidanceTests(unittest.TestCase):
    def test_coordinates_reject_an_interpolating_spline_with_the_fix(self):
        with self.assertRaises(ValidationError) as caught:
            validate_operations([sketch([SPLINE_ENTITY], dimensioning="coordinates")])
        message = str(caught.exception)
        self.assertIn("s (spline)", message)
        self.assertIn("exact b_spline", message)
        self.assertIn("no internal interpolation-point index", message)
        self.assertIn("dimensioning='autodim'", message)
        self.assertIn("geometry_tolerance_mm such as 0.001", message)
        self.assertIn("b_spline control points (that changes the curve)", message)

    def test_autodim_with_an_explicit_tolerance_admits_the_same_points(self):
        dumped = validate_operations(
            [
                sketch(
                    [SPLINE_ENTITY, CLOSING_LINE],
                    dimensioning="autodim",
                    geometry_tolerance_mm=0.001,
                )
            ]
        )
        self.assertEqual(dumped[0]["dimensioning"], "autodim")
        self.assertEqual(dumped[0]["geometry_tolerance_mm"], 0.001)
        self.assertEqual(dumped[0]["entities"][0]["type"], "spline")

    def test_auto_with_an_explicit_tolerance_admits_the_same_points(self):
        dumped = validate_operations(
            [
                sketch(
                    [SPLINE_ENTITY, CLOSING_LINE],
                    dimensioning="auto",
                    geometry_tolerance_mm=0.001,
                )
            ]
        )
        self.assertEqual(dumped[0]["dimensioning"], "auto")

    def test_exact_b_spline_still_accepts_coordinates(self):
        dumped = validate_operations([sketch([B_SPLINE_ENTITY], dimensioning="coordinates")])
        self.assertEqual(dumped[0]["dimensioning"], "coordinates")
        self.assertEqual(dumped[0]["entities"][0]["type"], "b_spline")

    def test_the_rejection_names_each_unsupported_entity(self):
        second = {"type": "spline", "name": "s2", "points": [[0.0, 0.0], [10.0, 5.0]]}
        with self.assertRaises(ValidationError) as caught:
            validate_operations([sketch([SPLINE_ENTITY, second], dimensioning="coordinates")])
        message = str(caught.exception)
        self.assertIn("s (spline)", message)
        self.assertIn("s2 (spline)", message)


if __name__ == "__main__":
    unittest.main()
