"""FEAT-119: the split-area contract and its publication (offline).

Creo's Bend folds every connected side of its line. The regular rip needs a
boundary-to-boundary section, so it cannot isolate an interior tab. The split
area (PRO_FEAT_DEFORM_AREA) is the documented route that divides one wall into
separate areas, and is the remaining candidate for a local bend. These cases pin
the request contract before native work is attempted.
"""

import unittest

from creo_mechdog.capabilities import REGISTERED_OPERATIONS
from creo_mechdog.schema import validate_operations


def split_area(**overrides):
    operation = {
        "op": "sheetmetal_split_area",
        "label": "area1",
        "sketch": "area_section",
    }
    operation.update(overrides)
    return operation


class SheetmetalSplitAreaContractTests(unittest.TestCase):
    def test_section_route_is_accepted_with_documented_defaults(self):
        dumped = validate_operations([split_area()])[0]
        self.assertEqual(dumped["sketch"], "area_section")
        self.assertEqual(dumped["normal_dir"], "green")
        self.assertEqual(dumped["projection"], "both")
        self.assertEqual(dumped["material_side"], "one")
        self.assertIsNone(dumped.get("body"))

    def test_all_projection_sides_are_admitted(self):
        for projection in ("one", "two", "both"):
            with self.subTest(projection=projection):
                dumped = validate_operations([split_area(projection=projection)])[0]
                self.assertEqual(dumped["projection"], projection)

    def test_body_and_material_side_are_admitted(self):
        dumped = validate_operations(
            [split_area(normal_dir="white", material_side="two", body={"kind": "body", "id": 12})]
        )[0]
        self.assertEqual(dumped["normal_dir"], "white")
        self.assertEqual(dumped["material_side"], "two")
        self.assertEqual(dumped["body"], {"kind": "body", "id": 12})

    def test_missing_sketch_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([split_area(sketch=None)])

    def test_unknown_projection_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([split_area(projection="green")])

    def test_unknown_material_side_is_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([split_area(material_side="both")])

    def test_unknown_fields_are_refused(self):
        with self.assertRaises(ValueError):
            validate_operations([split_area(angle_deg=90)])

    def test_the_split_area_is_published(self):
        self.assertIn("sheetmetal_split_area", REGISTERED_OPERATIONS)

    def test_split_area_runs_after_the_sketch_it_consumes(self):
        dumped = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "area_section",
                    "entities": [
                        {
                            "type": "rectangle",
                            "name": "area",
                            "min": [40.0, 40.0],
                            "max": [80.0, 80.0],
                        }
                    ],
                },
                split_area(),
            ]
        )
        self.assertEqual(
            [operation["op"] for operation in dumped],
            ["sketch", "sheetmetal_split_area"],
        )


if __name__ == "__main__":
    unittest.main()
