"""FEAT-119: the regular rip contract and its publication (offline).

The 2026-12-04 gap document (5.1) needs a local bend: Creo's Bend folds every
connected side of its line, so the sheet must be torn along a saved sketch
section first. These cases pin the request contract (one saved-section route,
the documented ProSmtRegularRip element enums) and pin that both delivered
sheetmetal operations are actually published in REGISTERED_OPERATIONS.
"""

import unittest

from creo_mechdog.capabilities import REGISTERED_OPERATIONS
from creo_mechdog.schema import validate_operations


def rip(**overrides):
    operation = {
        "op": "sheetmetal_rip",
        "label": "rip1",
        "sketch": "rip_line",
    }
    operation.update(overrides)
    return operation


class SheetmetalRipContractTests(unittest.TestCase):
    def test_sketch_route_is_accepted_with_documented_defaults(self):
        dumped = validate_operations([rip()])[0]
        self.assertEqual(dumped["sketch"], "rip_line")
        self.assertEqual(dumped["normal_dir"], "green")
        self.assertEqual(dumped["projection"], "one")
        self.assertEqual(dumped["material_side"], "one")
        self.assertIsNone(dumped.get("body"))

    def test_projection_and_material_side_enums_are_admitted(self):
        dumped = validate_operations(
            [
                rip(
                    normal_dir="white",
                    projection="one",
                    material_side="two",
                    body={"kind": "body", "id": 12},
                )
            ]
        )[0]
        self.assertEqual(dumped["normal_dir"], "white")
        self.assertEqual(dumped["projection"], "one")
        self.assertEqual(dumped["material_side"], "two")
        self.assertEqual(dumped["body"], {"kind": "body", "id": 12})

    def test_missing_sketch_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([rip(sketch=None)])

    def test_unknown_normal_dir_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([rip(normal_dir="both")])

    def test_unknown_projection_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([rip(projection="green")])

    def test_projection_both_is_refused(self):
        # Live 2026-12-04: projection='both' created the rip but regenerated it
        # unregenerated (status 6); 'one' regenerated on the same section.
        with self.assertRaises(ValueError):
            validate_operations([rip(projection="both")])

    def test_unknown_material_side_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([rip(material_side="both")])

    def test_unknown_fields_are_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([rip(angle_deg=90)])

    def test_delivered_sheetmetal_operations_are_published(self):
        # Regression: sheetmetal_bend shipped in FEAT-119 but was missing from
        # REGISTERED_OPERATIONS, so capabilities/check_environment never listed
        # it. Both the bend and the new rip must stay published.
        self.assertIn("sheetmetal_bend", REGISTERED_OPERATIONS)
        self.assertIn("sheetmetal_rip", REGISTERED_OPERATIONS)

    def test_rip_runs_after_the_sketch_it_consumes(self):
        dumped = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "rip_line",
                    "entities": [
                        {
                            "type": "line",
                            "name": "tear",
                            "start": [0.0, 50.0],
                            "end": [0.0, 60.0],
                        }
                    ],
                },
                rip(),
            ]
        )
        self.assertEqual([operation["op"] for operation in dumped], ["sketch", "sheetmetal_rip"])


if __name__ == "__main__":
    unittest.main()
