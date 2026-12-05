"""BUG-240 / gap 5.8: natural-language cut direction semantics.

``both_sides`` is a safe alias for ``direction="symmetric"``. ``into_material``
is the higher-level contract the native executor resolves before creating the
cut; the schema only admits it on a one-sided cut and refuses contradictory
combinations before any job exists.
"""

import unittest

from pydantic import ValidationError

from creo_mechdog.schema import ExtrudeOp


def extrude(**overrides):
    values = {"op": "extrude", "label": "cut_1", "sketch": "sk"}
    values.update(overrides)
    return ExtrudeOp(**values)


class BothSidesAliasTests(unittest.TestCase):
    def test_omitted_direction_becomes_symmetric(self):
        self.assertEqual(extrude(mode="cut", both_sides=True).direction, "symmetric")

    def test_explicit_symmetric_is_accepted(self):
        self.assertEqual(
            extrude(mode="cut", both_sides=True, direction="symmetric").direction, "symmetric"
        )

    def test_explicit_one_sided_direction_is_refused(self):
        for direction in ("positive", "negative"):
            with self.subTest(direction=direction):
                with self.assertRaises(ValidationError):
                    extrude(mode="cut", both_sides=True, direction=direction)

    def test_both_sides_and_depth2_is_refused(self):
        with self.assertRaises(ValidationError):
            extrude(mode="cut", both_sides=True, depth2=2.0)

    def test_both_sides_with_into_material_is_refused(self):
        with self.assertRaises(ValidationError):
            extrude(mode="cut", both_sides=True, into_material=True)


class IntoMaterialTests(unittest.TestCase):
    def test_a_one_sided_cut_keeps_the_requested_direction(self):
        entry = extrude(mode="cut", into_material=True, direction="negative")
        self.assertTrue(entry.into_material)
        self.assertEqual(entry.direction, "negative")

    def test_add_is_refused(self):
        with self.assertRaises(ValidationError):
            extrude(mode="add", into_material=True)

    def test_symmetric_is_refused(self):
        with self.assertRaises(ValidationError):
            extrude(mode="cut", into_material=True, direction="symmetric")

    def test_defaults_are_off(self):
        entry = extrude(mode="cut")
        self.assertFalse(entry.into_material)
        self.assertFalse(entry.both_sides)
        self.assertEqual(entry.direction, "positive")


if __name__ == "__main__":
    unittest.main()
