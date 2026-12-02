import math
import unittest

from creo_mechdog.profile_diagnostics import validate_solid_profile
from creo_mechdog.schema import Arc, SketchOp, validate_operations


class TestFeat105ArcEndpoints(unittest.TestCase):
    def test_p06_hood_arc_endpoint_closure(self):
        """P06 hood arc defined by center + start + end closes with zero gap."""
        arc = Arc(
            type="arc",
            name="a02",
            center=[25.4, 0.0],
            start=[28.506, -11.0],
            end=[28.506, 11.0],
            dir=1,
        )
        expected_radius = math.hypot(28.506 - 25.4, -11.0)
        self.assertAlmostEqual(arc.radius, expected_radius, places=9)
        dumped = arc.model_dump()
        self.assertNotIn("start", dumped)
        self.assertNotIn("end", dumped)
        self.assertAlmostEqual(dumped["radius"], expected_radius, places=9)

        sketch = SketchOp(
            op="sketch",
            label="sk_hood",
            plane="YZ",
            entities=[
                {"type": "line", "name": "l01", "start": [0.0, 19.05], "end": [0.0, -19.05]},
                {"type": "line", "name": "l02", "start": [0.0, -19.05], "end": [28.506, -11.0]},
                dumped,
                {"type": "line", "name": "l03", "start": [28.506, 11.0], "end": [0.0, 19.05]},
            ],
        )
        report = validate_solid_profile(sketch.model_dump()["entities"])
        self.assertEqual(report["closed_contour_count"], 1)
        self.assertEqual(report["open_contour_count"], 0)

    def test_clockwise_major_arc_from_endpoints(self):
        """dir=-1 sweeps clockwise between start and end (major arc > 180 deg)."""
        arc = Arc(
            type="arc",
            name="a_cw",
            center=[0.0, 0.0],
            start=[10.0, 0.0],
            end=[0.0, 10.0],
            dir=-1,
        )
        self.assertAlmostEqual(arc.radius, 10.0, places=9)
        self.assertEqual(arc.dir, -1)
        self.assertAlmostEqual(arc.start_angle, 0.0, places=9)
        self.assertAlmostEqual(arc.end_angle, 90.0, places=9)

    def test_endpoint_validation_rejections(self):
        with self.assertRaisesRegex(ValueError, "both start and end"):
            Arc(type="arc", name="a1", center=[0, 0], start=[10, 0])

        with self.assertRaisesRegex(ValueError, "either start/end or start_angle/end_angle"):
            Arc(
                type="arc",
                name="a2",
                center=[0, 0],
                start=[10, 0],
                end=[0, 10],
                start_angle=0.0,
            )

        with self.assertRaisesRegex(ValueError, "radius mismatch"):
            Arc(type="arc", name="a3", center=[0, 0], start=[10, 0], end=[0, 10.2])

        with self.assertRaisesRegex(ValueError, "radius conflicts"):
            Arc(type="arc", name="a4", center=[0, 0], radius=10.2, start=[10, 0], end=[0, 10])

        with self.assertRaisesRegex(ValueError, "distinct from center"):
            Arc(type="arc", name="a5", center=[0, 0], start=[0, 0], end=[0, 10])

        with self.assertRaisesRegex(ValueError, "coincide"):
            Arc(type="arc", name="a6", center=[0, 0], start=[10, 0], end=[10, 0])

    def test_execute_plan_accepts_axis_reorder_pattern_sequence(self):
        validated = validate_operations(
            [
                {
                    "op": "datum_axis",
                    "label": "ax_y",
                    "references": [
                        {"kind": "datum_plane", "id": 2},
                        {"kind": "datum_plane", "id": 6},
                    ],
                },
                {"op": "reorder_features", "features": ["ax_y"], "before": 71},
                {
                    "op": "axis_pattern",
                    "label": "pat_blades",
                    "leader": 71,
                    "axis": {"kind": "datum_axis_feature", "label": "ax_y"},
                    "count": 2,
                    "increment_deg": 180.0,
                },
            ]
        )
        self.assertEqual(len(validated), 3)
        self.assertEqual(validated[1]["op"], "reorder_features")


if __name__ == "__main__":
    unittest.main()
