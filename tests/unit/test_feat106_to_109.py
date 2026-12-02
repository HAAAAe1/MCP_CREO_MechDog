"""Unit tests for FEAT-106, FEAT-107, FEAT-108, and FEAT-109."""

from __future__ import annotations

import unittest

from creo_mechdog.blend_callback import callback_guidance
from creo_mechdog.plan_mirror import adapt_bspline_cut_extrudes, adapt_mirrored_extrudes
from creo_mechdog.profile_checks import closed_profile
from creo_mechdog.schema import validate_operations


class TestSketchPrimitives(unittest.TestCase):
    def test_rounded_rectangle_expansion_closed_and_area(self):
        ops = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "rr_sk",
                    "plane": "XY",
                    "offset": 0,
                    "entities": [
                        {
                            "type": "rounded_rectangle",
                            "name": "pad",
                            "min": [0, 0],
                            "max": [100, 60],
                            "corner_radius": 10,
                        }
                    ],
                }
            ]
        )
        ents = ops[0]["entities"]
        self.assertEqual(len(ents), 8)
        self.assertEqual(
            [e["type"] for e in ents], ["line", "arc", "line", "arc", "line", "arc", "line", "arc"]
        )
        # Verify closure via project's own closed_profile check
        closed_profile(ents, tolerance=1e-6)

    def test_rounded_rectangle_rejects_oversized_radius(self):
        with self.assertRaises(ValueError):
            validate_operations(
                [
                    {
                        "op": "sketch",
                        "label": "bad_rr",
                        "entities": [
                            {
                                "type": "rounded_rectangle",
                                "name": "pad",
                                "min": [0, 0],
                                "max": [20, 10],
                                "corner_radius": 5,
                            }
                        ],
                    }
                ]
            )

    def test_slot_expansion_closed_horizontal_and_angled(self):
        ops = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "slot_sk",
                    "plane": "XZ",
                    "offset": 0,
                    "entities": [
                        {
                            "type": "slot",
                            "name": "cap1",
                            "start": [4000, -1800],
                            "end": [9000, -1800],
                            "radius": 600,
                        },
                        {
                            "type": "slot",
                            "name": "cap2",
                            "start": [0, 0],
                            "end": [30, 40],
                            "radius": 5,
                        },
                    ],
                }
            ]
        )
        ents = ops[0]["entities"]
        self.assertEqual(len(ents), 8)
        closed_profile(ents[:4], tolerance=1e-6)
        closed_profile(ents[4:], tolerance=1e-6)

    def test_slot_rejects_coincident_centers(self):
        with self.assertRaises(ValueError):
            validate_operations(
                [
                    {
                        "op": "sketch",
                        "label": "bad_slot",
                        "entities": [
                            {
                                "type": "slot",
                                "name": "s",
                                "start": [10, 10],
                                "end": [10, 10],
                                "radius": 5,
                            }
                        ],
                    }
                ]
            )


class TestBSplineCutAdaptation(unittest.TestCase):
    def test_adapts_bspline_cut_into_derived_sketch(self):
        raw = [
            {
                "op": "sketch",
                "label": "stern_sk",
                "plane": "XZ",
                "offset": 0,
                "entities": [
                    {
                        "type": "b_spline",
                        "name": "bs",
                        "degree": 3,
                        "control_points": [[30, 0], [12, 0], [2, 5], [0, 5]],
                        "knots": [0, 0, 0, 0, 1, 1, 1, 1],
                    },
                    {
                        "type": "polyline",
                        "name": "box",
                        "points": [[0, 5], [0, -2], [30, -2], [30, 0]],
                        "closed": False,
                    },
                ],
            },
            {
                "op": "extrude",
                "label": "stern_cut",
                "sketch": "stern_sk",
                "mode": "cut",
                "depth_type": "through_all",
                "direction": "symmetric",
                "b_spline_cut_approximation_segments": 32,
            },
        ]
        adapted, report = adapt_bspline_cut_extrudes(raw)
        self.assertEqual(len(report), 1)
        self.assertEqual(report[0]["approximation_segments"], 32)
        self.assertEqual(report[0]["derived_sketch"], "stern_sk_bsc")
        # Original sketch untouched, derived sketch has approximation_segments=32
        self.assertIsNone(adapted[0]["entities"][0].get("approximation_segments"))
        self.assertEqual(adapted[1]["entities"][0]["approximation_segments"], 32)
        self.assertEqual(adapted[2]["sketch"], "stern_sk_bsc")
        self.assertNotIn("b_spline_cut_approximation_segments", adapted[2])
        # Validated cleanly
        validate_operations(adapted)


class TestPlanMirrorExpansion(unittest.TestCase):
    def test_parallel_plane_mirror_flips_offset_and_direction(self):
        raw = [
            {
                "op": "sketch",
                "label": "port_sk",
                "plane": "XZ",
                "offset": -6900,
                "entities": [
                    {"type": "circle", "name": "p1", "center": [26000, -1700], "radius": 250}
                ],
            },
            {
                "op": "extrude",
                "label": "port_cut",
                "sketch": "port_sk",
                "mode": "cut",
                "depth": 1500,
                "direction": "negative",
                "mirror_plane": "XZ",
            },
        ]
        adapted, report = adapt_mirrored_extrudes(raw)
        self.assertEqual(len(report), 1)
        self.assertTrue(report[0]["flipped_offset"])
        self.assertTrue(report[0]["flipped_direction"])
        self.assertEqual(adapted[2]["offset"], 6900.0)
        self.assertEqual(adapted[3]["direction"], "positive")
        self.assertEqual(adapted[3]["sketch"], "port_sk_mir")
        validate_operations(adapted)

    def test_perpendicular_plane_mirror_flips_v_and_arc_dir(self):
        raw = [
            {
                "op": "sketch",
                "label": "xy_sk",
                "plane": "XY",
                "offset": 100,
                "entities": [
                    {
                        "type": "arc",
                        "name": "a1",
                        "center": [10, 20],
                        "radius": 5,
                        "start_angle": 0,
                        "end_angle": 90,
                        "dir": 1,
                    }
                ],
            },
            {
                "op": "extrude",
                "label": "xy_ext",
                "sketch": "xy_sk",
                "depth": 10,
                "direction": "positive",
                "mirror_plane": "XZ",
            },
        ]
        adapted, report = adapt_mirrored_extrudes(raw)
        self.assertEqual(len(report), 1)
        self.assertFalse(report[0]["flipped_offset"])
        self.assertFalse(report[0]["flipped_direction"])
        mir_arc = adapted[2]["entities"][0]
        self.assertEqual(mir_arc["center"], [10.0, -20.0])
        self.assertEqual(mir_arc["dir"], -1)
        self.assertAlmostEqual(mir_arc["start_angle"], 0.0)
        self.assertAlmostEqual(mir_arc["end_angle"], 270.0)


class TestExtrudeDraftAndRecolorPartSchema(unittest.TestCase):
    def test_extrude_draft_angle_valid_and_invalid(self):
        ops = validate_operations(
            [
                {
                    "op": "extrude",
                    "label": "taper_boss",
                    "sketch": "s1",
                    "depth": 50,
                    "draft_angle": 15.0,
                }
            ]
        )
        self.assertEqual(ops[0]["draft_angle"], 15.0)
        with self.assertRaises(ValueError):
            validate_operations(
                [
                    {
                        "op": "extrude",
                        "label": "bad_surf_draft",
                        "sketch": "s1",
                        "mode": "surface",
                        "depth": 50,
                        "draft_angle": 15.0,
                    }
                ]
            )
        with self.assertRaises(ValueError):
            validate_operations(
                [
                    {
                        "op": "extrude",
                        "label": "bad_thru_draft",
                        "sketch": "s1",
                        "mode": "cut",
                        "depth_type": "through_all",
                        "draft_angle": 10.0,
                    }
                ]
            )

    def test_recolor_part_schema_validation(self):
        ops = validate_operations(
            [
                {
                    "op": "recolor_part",
                    "assignments": [
                        {"target": {"kind": "part"}, "rgb": [0.4, 0.5, 0.6]},
                        {"target": {"kind": "body", "id": -5778}, "rgb": [0.1, 0.2, 0.3]},
                        {"target": {"kind": "feature", "label": "boss1"}, "rgb": [0.9, 0.1, 0.1]},
                        {"target": {"kind": "surface", "id": 42}, "rgb": [0.0, 1.0, 0.0]},
                    ],
                }
            ]
        )
        self.assertEqual(len(ops[0]["assignments"]), 4)
        with self.assertRaises(ValueError):
            validate_operations(
                [
                    {
                        "op": "recolor_part",
                        "assignments": [{"target": {"kind": "part"}, "rgb": [1.5, 0.0, 0.0]}],
                    }
                ]
            )

    def test_callback_guidance_service_source_changed(self):
        guidance = callback_guidance({"readiness": "unknown", "reason": "service_source_changed"})
        self.assertEqual(guidance["next_action"], "restart_mcp_service")
        self.assertTrue(any("Restart this MCP service" in s for s in guidance["recovery_steps"]))


if __name__ == "__main__":
    unittest.main()
