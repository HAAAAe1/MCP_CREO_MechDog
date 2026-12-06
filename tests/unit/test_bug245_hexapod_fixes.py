"""Unit tests for BUG-245 (2026-12-06 hexapod robot modeling report fixes).

Covers:
1. plan_mirror.adapt_feature_mirrors:
   - Chained mirror referencing a previously expanded multi-feature mirror label.
   - Mixed extrude + geometry_selector round/chamfer mirror (extrudes emitted before dress-ups).
   - Fail-fast ValueError naming the exact unsupported solid feature (e.g. revolve or raw-ID round).
   - Native quilt_feature mirror passthrough preserved.
2. model_queries:
   - Paginated ``section='component_bounds'`` and ``section='component_cylindrical_axes'``.
   - Accurate ``items_hint`` in compact summary.
"""

from __future__ import annotations

import unittest

from creo_mechdog import model_queries
from creo_mechdog.plan_mirror import adapt_feature_mirrors


class Bug245MirrorAdaptationTests(unittest.TestCase):
    def test_chained_multi_ref_mirror_expands_all_members(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_base",
                "plane": "XZ",
                "offset": 0.0,
                "entities": [
                    {"type": "rectangle", "name": "b", "min": [-20, -10], "max": [20, 10]}
                ],
            },
            {"op": "extrude", "label": "base", "sketch": "sk_base", "mode": "add", "depth": 5.0},
            {
                "op": "sketch",
                "label": "sk_hex",
                "plane": "XZ",
                "offset": 0.0,
                "entities": [
                    {"type": "rectangle", "name": "h", "min": [-15, -8], "max": [-10, -5]}
                ],
            },
            {"op": "extrude", "label": "f_n8", "sketch": "sk_hex", "mode": "cut", "depth": 2.0},
            {
                "op": "sketch",
                "label": "sk_hole",
                "plane": "XZ",
                "offset": 0.0,
                "entities": [
                    {"type": "circle", "name": "c", "center": [-12.5, -6.5], "radius": 1.0}
                ],
            },
            {"op": "extrude", "label": "f_n10", "sketch": "sk_hole", "mode": "cut", "depth": 5.0},
            {
                "op": "mirror",
                "label": "f_n11",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [
                    {"kind": "feature", "label": "f_n8"},
                    {"kind": "feature", "label": "f_n10"},
                ],
            },
            {
                "op": "mirror",
                "label": "f_n12",
                "plane": {"kind": "datum_plane", "axis": "z"},
                "references": [{"kind": "feature", "label": "f_n11"}],
            },
        ]
        expanded, info = adapt_feature_mirrors(ops)
        self.assertFalse(any(op.get("op") == "mirror" for op in expanded))
        # 2 original + 2 from f_n11 + 2 from f_n12 -> 4 mirrored extrudes total
        self.assertEqual(len(info), 4)
        labels = [op.get("label") for op in expanded if op.get("op") == "extrude"]
        self.assertIn("f_n11_1", labels)
        self.assertIn("f_n11_2", labels)
        self.assertIn("f_n12_1", labels)
        self.assertIn("f_n12_2", labels)
        # Check f_n12_2 circle center was reflected across both X=0 and Z=0 -> (+12.5, +6.5)
        sk_map = {op["label"]: op for op in expanded if op.get("op") == "sketch"}
        ext_map = {op["label"]: op for op in expanded if op.get("op") == "extrude"}
        c_ent = sk_map[ext_map["f_n12_2"]["sketch"]]["entities"][0]
        self.assertEqual(c_ent["center"], [12.5, 6.5])

    def test_mixed_extrude_and_geometry_selector_round_expands_extrudes_first(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_a",
                "plane": "XZ",
                "offset": 0.0,
                "entities": [{"type": "rectangle", "name": "r", "min": [2, -2], "max": [6, 2]}],
            },
            {"op": "extrude", "label": "f_n8", "sketch": "sk_a", "mode": "add", "depth": 6.0},
            {
                "op": "sketch",
                "label": "sk_b",
                "plane": "YZ",
                "offset": 2.0,
                "entities": [{"type": "rectangle", "name": "c", "min": [3, -1], "max": [6, 1]}],
            },
            {
                "op": "extrude",
                "label": "f_n11",
                "sketch": "sk_b",
                "mode": "cut",
                "direction": "positive",
                "depth": 4.0,
            },
            {
                "op": "round",
                "label": "f_n13",
                "size": 0.5,
                "references": [
                    {
                        "edge": {
                            "kind": "geometry_selector",
                            "target": "edge",
                            "point_mm": [3.0, 6.0, 1.0],
                            "tolerance_mm": 0.5,
                        }
                    }
                ],
            },
            {
                "op": "mirror",
                "label": "f_n14",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [
                    {"kind": "feature", "label": "f_n8"},
                    {"kind": "feature", "label": "f_n13"},
                    {"kind": "feature", "label": "f_n11"},
                ],
            },
        ]
        expanded, info = adapt_feature_mirrors(ops)
        self.assertFalse(any(op.get("op") == "mirror" for op in expanded))
        self.assertEqual(len(info), 3)
        # Mirrored round must appear AFTER both mirrored extrudes
        tail_ops = [op["op"] for op in expanded[5:]]
        self.assertEqual(tail_ops, ["sketch", "extrude", "sketch", "extrude", "round"])
        mir_round = expanded[-1]
        self.assertEqual(
            mir_round["references"][0]["edge"]["point_mm"],
            [-3.0, 6.0, 1.0],
        )

    def test_mixed_mirror_with_raw_edge_id_round_raises_specific_error(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": [{"type": "rectangle", "name": "r", "min": [2, 0], "max": [6, 4]}],
            },
            {"op": "extrude", "label": "f_n8", "sketch": "sk_a", "mode": "add", "depth": 5.0},
            {
                "op": "round",
                "label": "f_raw",
                "size": 0.5,
                "references": [{"edge": {"kind": "edge", "id": 12}}],
            },
            {
                "op": "mirror",
                "label": "f_mir",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [
                    {"kind": "feature", "label": "f_n8"},
                    {"kind": "feature", "label": "f_raw"},
                ],
            },
        ]
        with self.assertRaises(ValueError) as ctx:
            adapt_feature_mirrors(ops)
        msg = str(ctx.exception)
        self.assertIn("f_raw", msg)
        self.assertIn("geometry_selector", msg)

    def test_mixed_mirror_with_revolve_raises_specific_error(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": [{"type": "rectangle", "name": "r", "min": [2, 0], "max": [6, 4]}],
            },
            {"op": "extrude", "label": "f_ext", "sketch": "sk_a", "mode": "add", "depth": 5.0},
            {"op": "revolve", "label": "f_rev", "sketch": "sk_a", "mode": "add", "angle": 360.0},
            {
                "op": "mirror",
                "label": "f_mir",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [
                    {"kind": "feature", "label": "f_ext"},
                    {"kind": "feature", "label": "f_rev"},
                ],
            },
        ]
        with self.assertRaises(ValueError) as ctx:
            adapt_feature_mirrors(ops)
        self.assertIn("f_rev", str(ctx.exception))
        self.assertIn("revolve", str(ctx.exception))

    def test_native_quilt_feature_mirror_passes_through_untouched(self):
        ops = [
            {
                "op": "mirror",
                "label": "mir_q",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [{"kind": "quilt_feature", "label": "hull_loft"}],
            }
        ]
        expanded, info = adapt_feature_mirrors(ops)
        self.assertEqual(expanded, ops)
        self.assertEqual(info, [])


class Bug245ComponentBoundsSectionTests(unittest.TestCase):
    def _assembly_model(self) -> dict:
        return {
            "model_id": "a" * 32,
            "model_name": "hex_asm",
            "model_type": "assembly",
            "status": "ready",
            "revision": 1,
            "part_file": "hex_asm.asm.2",
            "inspection": {
                "model_type": "assembly",
                "healthy": True,
                "has_solid": True,
                "bounding_box_source": "solid_face_tessellation",
                "bounding_box_mm": {"min": [-10.0, -5.0, -5.0], "max": [10.0, 5.0, 5.0]},
                "component_bounds": {
                    "source": "solid_face_tessellation",
                    "applicability": "assembly_only",
                    "component_count": 2,
                    "measured_component_count": 2,
                    "truncated": False,
                    "items": [
                        {
                            "feature_id": 40,
                            "path": [40],
                            "state": "measured",
                            "bounding_box_mm": {"min": [-10.0, -5.0, -5.0], "max": [0.0, 5.0, 5.0]},
                        },
                        {
                            "feature_id": 41,
                            "path": [41],
                            "state": "measured",
                            "bounding_box_mm": {"min": [0.0, -5.0, -5.0], "max": [10.0, 5.0, 5.0]},
                        },
                    ],
                },
                "component_cylindrical_axes": {
                    "source": "solid_face_tessellation",
                    "applicability": "assembly_only",
                    "axis_count": 1,
                    "returned_count": 1,
                    "truncated": False,
                    "items": [
                        {
                            "feature_id": 40,
                            "surface_id": 100,
                            "radius_mm": 3.5,
                            "axis_world": [0.0, 1.0, 0.0],
                        }
                    ],
                },
            },
        }

    def test_component_bounds_and_axes_sections_are_paginated(self):
        model = self._assembly_model()
        page_bounds = model_queries.inspect_page(
            model, detail="full", section="component_bounds", limit=1
        )
        self.assertEqual(page_bounds["total_count"], 2)
        self.assertEqual(len(page_bounds["data"]["component_bounds"]), 1)
        self.assertEqual(page_bounds["data"]["component_bounds"][0]["feature_id"], 40)
        self.assertIsNotNone(page_bounds["next_cursor"])

        page_2 = model_queries.inspect_page(
            model,
            detail="full",
            section="component_bounds",
            limit=1,
            cursor=page_bounds["next_cursor"],
        )
        self.assertEqual(page_2["data"]["component_bounds"][0]["feature_id"], 41)
        self.assertIsNone(page_2["next_cursor"])

        page_axes = model_queries.inspect_page(
            model, detail="full", section="component_cylindrical_axes", limit=10
        )
        self.assertEqual(page_axes["total_count"], 1)
        self.assertEqual(page_axes["data"]["component_cylindrical_axes"][0]["radius_mm"], 3.5)

    def test_compact_summary_hints_name_sections(self):
        model = self._assembly_model()
        compact = model_queries.inspect_page(model, detail="compact")
        self.assertIn("component_bounds", compact["sections_available"])
        self.assertIn("component_cylindrical_axes", compact["sections_available"])
        self.assertIn(
            "section='component_bounds'",
            compact["inspection"]["component_bounds"]["items_hint"],
        )
        self.assertIn(
            "section='component_cylindrical_axes'",
            compact["inspection"]["component_cylindrical_axes"]["items_hint"],
        )


if __name__ == "__main__":
    unittest.main()
