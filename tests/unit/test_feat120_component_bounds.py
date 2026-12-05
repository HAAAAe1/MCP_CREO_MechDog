"""FEAT-120: the assembly audit projection in ``inspection_summary``.

The native executor publishes one world box per component occurrence, the
component behind every envelope extreme and the envelope/union self-check
(``native/solid_bounds.h``). These cases cover the Python projection: a summary
carries the counts and the extremes, never the per-component box list, and a
part never claims an assembly audit.
"""

import unittest

from creo_mechdog.model_queries import inspection_summary


def assembly_inspection(**overrides):
    state = {
        "model_type": "assembly",
        "healthy": True,
        "has_solid": True,
        "bounding_box_source": "solid_face_tessellation",
        "bounding_box_mm": {"min": [-202.54, -75.5, -42.0], "max": [20.5, 75.5, 100.0]},
        "component_bounds": {
            "source": "solid_face_tessellation",
            "applicability": "assembly_only",
            "component_count": 46,
            "measured_component_count": 46,
            "truncated": False,
            "items": [
                {
                    "feature_id": 76,
                    "path": [76],
                    "depth": 1,
                    "state": "measured",
                    "bounding_box_mm": {"min": [-10.0, -10.0, -42.0], "max": [10.0, 10.0, 0.0]},
                }
            ],
        },
        "bounding_box_extremes": {
            "z": {
                "min": {
                    "value_mm": -42.0,
                    "point_mm": [-0.126, -1.996, -42.0],
                    "feature_id": 76,
                    "surface_id": 1234,
                    "path": [76],
                }
            }
        },
        "envelope_consistency": {
            "state": "consistent",
            "max_delta_mm": 0.0,
            "basis": "union_of_component_boxes",
        },
        "component_cylindrical_axes": {
            "source": "solid_face_tessellation",
            "applicability": "assembly_only",
            "axis_count": 2,
            "returned_count": 2,
            "truncated": False,
            "items": [
                {
                    "feature_id": 76,
                    "path": [76],
                    "surface_id": 4321,
                    "radius_mm": 5.0,
                    "axis_world": [0.0, 0.0, 1.0],
                }
            ],
        },
        "native_outline_mm": {
            "available": True,
            "query_code": 0,
            "basis": "regeneration_outline",
            "min": [-202.54, -75.5, -42.0],
            "max": [20.5, 75.5, 100.0],
        },
        "outline_vs_tessellation": {
            "state": "consistent",
            "max_delta_mm": 0.004,
            "tolerance_mm": 0.05,
            "basis": "native_regeneration_outline_minus_tessellated_bounds",
        },
    }
    state.update(overrides)
    return state


class ComponentBoundsProjectionTests(unittest.TestCase):
    def test_summary_carries_the_counts_and_the_extremes_without_the_boxes(self):
        summary = inspection_summary(assembly_inspection())
        self.assertEqual(summary["component_bounds"]["component_count"], 46)
        self.assertEqual(summary["component_bounds"]["measured_component_count"], 46)
        self.assertEqual(summary["component_bounds"]["applicability"], "assembly_only")
        self.assertNotIn("items", summary["component_bounds"])
        self.assertIn("detail='full'", summary["component_bounds"]["items_hint"])
        self.assertEqual(
            summary["bounding_box_extremes"]["z"]["min"]["feature_id"],
            76,
        )
        self.assertEqual(summary["bounding_box_extremes"]["z"]["min"]["surface_id"], 1234)
        self.assertEqual(summary["envelope_consistency"]["state"], "consistent")
        self.assertEqual(summary["outline_vs_tessellation"]["state"], "consistent")
        self.assertEqual(summary["native_outline_mm"]["basis"], "regeneration_outline")
        self.assertEqual(summary["component_cylindrical_axes"]["axis_count"], 2)
        self.assertEqual(summary["component_cylindrical_axes"]["returned_count"], 2)
        self.assertNotIn("items", summary["component_cylindrical_axes"])
        self.assertIn("surface_id", summary["component_cylindrical_axes"]["items_hint"])

    def test_a_part_never_publishes_an_assembly_audit(self):
        summary = inspection_summary(
            {
                "model_type": "part",
                "healthy": True,
                "has_solid": True,
                "bounding_box_source": "solid_face_tessellation",
                "bounding_box_mm": {"min": [0, 0, 0], "max": [1, 1, 1]},
            }
        )
        self.assertNotIn("component_bounds", summary)
        self.assertNotIn("bounding_box_extremes", summary)
        self.assertNotIn("envelope_consistency", summary)
        self.assertNotIn("component_cylindrical_axes", summary)

    def test_an_unmeasured_extreme_is_not_invented(self):
        state = assembly_inspection()
        del state["bounding_box_extremes"]
        summary = inspection_summary(state)
        self.assertNotIn("bounding_box_extremes", summary)
        self.assertEqual(summary["component_bounds"]["component_count"], 46)


if __name__ == "__main__":
    unittest.main()
