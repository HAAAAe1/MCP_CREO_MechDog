"""Regression tests for the 2026-12-03 frigate feedback (C2/S1/S6/S8/S10)."""

from __future__ import annotations

import unittest

from creo_mechdog import endpoint_welding, generic_bridge, model_queries, schema


def _closed_square(prefix: str = "s") -> list[dict]:
    points = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    return [
        {
            "type": "line",
            "name": f"{prefix}{index}",
            "start": list(points[index]),
            "end": list(points[(index + 1) % 4]),
        }
        for index in range(4)
    ]


class LoftSectionPreflightTests(unittest.TestCase):
    def test_one_closed_contour_passes(self):
        operations = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": _closed_square(),
            },
            {
                "op": "sketch",
                "label": "sec_b",
                "plane": "XY",
                "offset": 20.0,
                "entities": _closed_square("t"),
            },
            {
                "op": "loft",
                "label": "body_loft",
                "sections": ["sec_a", "sec_b"],
            },
        ]
        generic_bridge._check_loft_sections(operations)

    def test_open_section_is_refused_before_the_job(self):
        operations = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": _closed_square()[:3],
            },
            {"op": "loft", "label": "body_loft", "sections": ["sec_a"]},
        ]
        with self.assertRaisesRegex(ValueError, "LOFT_SECTION_NOT_CLOSED"):
            generic_bridge._check_loft_sections(operations)

    def test_parallel_yz_sections_pass_and_non_parallel_rejected(self):
        # C1: arbitrary parallel planes (e.g. YZ) are accepted.
        yz_ops = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "YZ",
                "offset": 10.0,
                "entities": _closed_square(),
            },
            {
                "op": "sketch",
                "label": "sec_b",
                "plane": "YZ",
                "offset": 30.0,
                "entities": _closed_square("t"),
            },
            {"op": "loft", "label": "body_loft", "sections": ["sec_a", "sec_b"]},
        ]
        generic_bridge._check_loft_sections(yz_ops)

        # Non-parallel sections (XY + YZ) are rejected.
        mixed_ops = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": _closed_square(),
            },
            {
                "op": "sketch",
                "label": "sec_b",
                "plane": "YZ",
                "offset": 10.0,
                "entities": _closed_square("t"),
            },
            {"op": "loft", "label": "body_loft", "sections": ["sec_a", "sec_b"]},
        ]
        with self.assertRaisesRegex(ValueError, "LOFT_SECTION_FRAME_UNSUPPORTED"):
            generic_bridge._check_loft_sections(mixed_ops)

    def test_section_offsets_must_be_strictly_monotonic(self):
        # Strictly decreasing is monotonic and passes.
        decreasing = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "XY",
                "offset": 20.0,
                "entities": _closed_square(),
            },
            {
                "op": "sketch",
                "label": "sec_b",
                "plane": "XY",
                "offset": 0.0,
                "entities": _closed_square("t"),
            },
            {"op": "loft", "label": "body_loft", "sections": ["sec_a", "sec_b"]},
        ]
        generic_bridge._check_loft_sections(decreasing)

        # Reversing order (0 -> 20 -> 10) is rejected.
        reversing = [
            {
                "op": "sketch",
                "label": "sec_a",
                "plane": "XY",
                "offset": 0.0,
                "entities": _closed_square(),
            },
            {
                "op": "sketch",
                "label": "sec_b",
                "plane": "XY",
                "offset": 20.0,
                "entities": _closed_square("t"),
            },
            {
                "op": "sketch",
                "label": "sec_c",
                "plane": "XY",
                "offset": 10.0,
                "entities": _closed_square("u"),
            },
            {"op": "loft", "label": "body_loft", "sections": ["sec_a", "sec_b", "sec_c"]},
        ]
        with self.assertRaisesRegex(ValueError, "LOFT_SECTION_ORDER"):
            generic_bridge._check_loft_sections(reversing)


class PanelSectionPreflightTests(unittest.TestCase):
    def _operations(self, entities: list[dict]) -> list[dict]:
        return [
            {"op": "sketch", "label": "panel_a", "plane": "YZ", "entities": entities},
            {
                "op": "surface_loft",
                "label": "bulb",
                "creation_route": "resident_panel",
                "sections": [{"label": "panel_a", "open_confirmed": True}],
            },
        ]

    def test_single_open_curve_passes(self):
        entries = [
            {"type": "spline", "name": "c0", "points": [[0.0, 0.0], [1.0, 1.0]]},
        ]
        generic_bridge._check_panel_surface_loft_sections(self._operations(entries))

    def test_polyline_is_refused_as_composite(self):
        entries = [
            {
                "type": "polyline",
                "name": "c0",
                "points": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]],
            },
        ]
        with self.assertRaisesRegex(ValueError, "PANEL_CURVE_AMBIGUOUS"):
            generic_bridge._check_panel_surface_loft_sections(self._operations(entries))

    def test_two_curves_are_refused(self):
        entries = [
            {"type": "line", "name": "c0", "start": [0.0, 0.0], "end": [1.0, 0.0]},
            {"type": "line", "name": "c1", "start": [1.0, 0.0], "end": [2.0, 0.0]},
        ]
        with self.assertRaisesRegex(ValueError, "PANEL_CURVE_AMBIGUOUS"):
            generic_bridge._check_panel_surface_loft_sections(self._operations(entries))


class MicroGapAutoSnapTests(unittest.TestCase):
    def _prepared(self, gap_mm: float) -> dict:
        operations = [
            {
                "op": "sketch",
                "label": "micro",
                "entities": [
                    {
                        "type": "line",
                        "name": "l0",
                        "start": [0.0, 0.0],
                        "end": [10.0, 0.0],
                    },
                    {
                        "type": "line",
                        "name": "l1",
                        "start": [10.0 + gap_mm, 0.0],
                        "end": [20.0, 0.0],
                    },
                ],
            }
        ]
        return endpoint_welding.prepare_operations(operations)[0]

    def test_sub_micrometre_seam_is_closed_by_default(self):
        operation = self._prepared(2.58e-7)
        receipt = operation["snap_endpoint_receipt"]
        self.assertEqual(receipt["applied_by"], "python_default_microgap")
        joined = operation["entities"]
        residual = abs(joined[0]["end"][0] - joined[1]["start"][0])
        self.assertLessEqual(residual, 1e-9)
        self.assertLessEqual(receipt["snap"]["max_shift_mm"], 2.58e-7)

    def test_wider_gap_keeps_report_geometry(self):
        operation = self._prepared(5e-3)
        self.assertNotIn("snap_endpoint_receipt", operation)
        self.assertEqual(operation["entities"][1]["start"], [10.005, 0.0])


class InspectLabelFilterTests(unittest.TestCase):
    def _model(self) -> dict:
        return {
            "model_id": "a" * 32,
            "model_name": "frigate",
            "revision": 35,
            "status": "ready",
            "model_type": "part",
            "inspection": {
                "features": [
                    {"id": 1, "name": "hull_loft", "label": "hull_loft"},
                    {"id": 2, "name": "deck_sketch", "label": "deck_sketch"},
                ]
            },
        }

    def test_label_returns_only_the_matching_feature(self):
        page = model_queries.inspect_page(
            self._model(), detail="full", section="features", limit=10, label="deck_sketch"
        )
        self.assertEqual([item["id"] for item in page["data"]["features"]], [2])
        self.assertEqual(page["label_filter"], {"label": "deck_sketch", "matched_total": 1})

    def test_label_requires_the_features_section(self):
        with self.assertRaisesRegex(ValueError, "section=features"):
            model_queries.inspect_page(
                self._model(), detail="full", section="edges", limit=10, label="deck_sketch"
            )

    def test_include_dependencies_defaults_to_true(self):
        operation = schema.FeatureStateOp(
            op="feature_state", action="delete", targets=["deck_sketch"]
        )
        self.assertTrue(operation.include_dependencies)


class FeatureMirrorAndQuiltIdTests(unittest.TestCase):
    def test_feature_mirror_expands_same_plan_extrude(self):
        from creo_mechdog.plan_mirror import adapt_feature_mirrors

        operations = [
            {
                "op": "sketch",
                "label": "sk_rib",
                "plane": "XY",
                "offset": 0.0,
                "entities": [{"type": "rectangle", "name": "r", "min": [0, 10], "max": [20, 30]}],
            },
            {
                "op": "extrude",
                "label": "rib_pos",
                "sketch": "sk_rib",
                "mode": "add",
                "depth": 15.0,
            },
            {
                "op": "mirror",
                "label": "rib_neg",
                "plane": {"kind": "datum_plane", "axis": "y"},
                "references": [{"kind": "feature", "label": "rib_pos"}],
            },
        ]
        expanded, info = adapt_feature_mirrors(operations)
        self.assertEqual(len(info), 1)
        self.assertEqual([op["op"] for op in expanded], ["sketch", "extrude", "sketch", "extrude"])
        mir_sketch = expanded[2]
        mir_ext = expanded[3]
        self.assertEqual(mir_ext["label"], "rib_neg")
        self.assertEqual(mir_sketch["entities"][0]["min"], [0.0, -30.0])
        self.assertEqual(mir_sketch["entities"][0]["max"], [20.0, -10.0])

    def test_inspect_quilts_exposes_id_and_feature_name(self):
        model = {
            "model_id": "m1",
            "model_name": "ship",
            "model_type": "part",
            "status": "ready",
            "revision": 1,
            "inspection": {
                "features": [{"id": 10, "name": "bulb_loft"}],
                "quilts": [{"quilt_id": 42, "feature_ids": [10]}],
            },
        }
        page = model_queries.inspect_page(model, detail="full", section="quilts", limit=10)
        rec = page["data"]["quilts"][0]
        self.assertEqual(rec["id"], 42)
        self.assertEqual(rec["quilt_id"], 42)
        self.assertEqual(rec["name"], "bulb_loft")


class SymmetricDraftAndFilletCheckTests(unittest.TestCase):
    def test_symmetric_draft_splits_into_positive_and_negative_halves(self):
        from creo_mechdog.plan_mirror import adapt_symmetric_draft_extrudes

        ops = [
            {
                "op": "extrude",
                "label": "mast_top",
                "sketch": "sk_top",
                "mode": "add",
                "direction": "symmetric",
                "depth": 20.0,
                "draft_angle": -15.0,
            }
        ]
        expanded, info = adapt_symmetric_draft_extrudes(ops)
        self.assertEqual(len(info), 1)
        self.assertEqual(len(expanded), 2)
        self.assertEqual(expanded[0]["direction"], "positive")
        self.assertEqual(expanded[0]["depth"], 10.0)
        self.assertEqual(expanded[1]["direction"], "negative")
        self.assertEqual(expanded[1]["depth"], 10.0)

    def test_inward_draft_exceeding_fillet_radius_raises_fillet_self_intersection(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_block",
                "plane": "XY",
                "offset": 0.0,
                "entities": [
                    {
                        "type": "rounded_rectangle",
                        "name": "rr",
                        "min": [-1000.0, -1000.0],
                        "max": [1000.0, 1000.0],
                        "radius": 250.0,
                    }
                ],
            },
            {
                "op": "extrude",
                "label": "block_draft",
                "sketch": "sk_block",
                "mode": "add",
                "depth": 750.0,
                "draft_angle": -24.0,
            },
        ]
        with self.assertRaisesRegex(ValueError, "DRAFT_FILLET_SELF_INTERSECTION"):
            generic_bridge._check_draft_collapse(ops)


class ContourAutoUnionTests(unittest.TestCase):
    def test_h_shape_three_touching_rectangles_auto_union_to_12_vertices(self):
        from creo_mechdog.contour_union import auto_union_touching_contours
        from creo_mechdog.profile_diagnostics import validate_solid_profile

        ops = [
            {
                "op": "sketch",
                "label": "h_mark",
                "plane": "XY",
                "offset": 0.0,
                "entities": [
                    {"type": "rectangle", "name": "left", "min": [0, 0], "max": [20, 100]},
                    {"type": "rectangle", "name": "bar", "min": [20, 40], "max": [60, 60]},
                    {"type": "rectangle", "name": "right", "min": [60, 0], "max": [80, 100]},
                ],
            }
        ]
        unioned, info = auto_union_touching_contours(ops)
        self.assertEqual(len(info), 1)
        self.assertEqual(info[0]["output_loops"], 1)
        self.assertEqual(info[0]["output_vertices"], 12)
        report = validate_solid_profile(unioned[0]["entities"])
        self.assertEqual(report["closed_contour_count"], 1)
        self.assertAlmostEqual(report["material_area_mm2"], 20 * 100 * 2 + 40 * 20, places=3)


class Feedback1203Batch2Tests(unittest.TestCase):
    def test_plan_file_object_wrapper_raises_plan_file_not_array(self):
        import tempfile
        from pathlib import Path

        from creo_mechdog import plan_files

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "wrapped.json"
            p.write_text('{"operations": [{"op": "sketch"}]}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "PLAN_FILE_NOT_ARRAY"):
                plan_files.load_plan_operations(str(p))

    def test_chained_feature_mirror_x_then_y_produces_four_ribs(self):
        from creo_mechdog.plan_mirror import adapt_feature_mirrors

        ops = [
            {
                "op": "sketch",
                "label": "sk_r",
                "plane": "XY",
                "offset": 0.0,
                "entities": [{"type": "rectangle", "name": "r", "min": [10, 10], "max": [20, 20]}],
            },
            {"op": "extrude", "label": "rib_pp", "sketch": "sk_r", "mode": "add", "depth": 5.0},
            {
                "op": "mirror",
                "label": "rib_np",
                "plane": {"kind": "datum_plane", "axis": "x"},
                "references": [{"kind": "feature", "label": "rib_pp"}],
            },
            {
                "op": "mirror",
                "label": "ribs_neg_y",
                "plane": {"kind": "datum_plane", "axis": "y"},
                "references": [
                    {"kind": "feature", "label": "rib_pp"},
                    {"kind": "feature", "label": "rib_np"},
                ],
            },
        ]
        expanded, info = adapt_feature_mirrors(ops)
        self.assertEqual(len(info), 3)
        extrudes = [o for o in expanded if o["op"] == "extrude"]
        self.assertEqual(len(extrudes), 4)

    def test_mass_properties_preserves_inertia_block(self):
        from creo_mechdog.mass_properties import normalize_mass_properties

        inertia = {
            "unit": "g*mm^2",
            "source": "computed_from_density",
            "about_cg": {
                "ixx": 16.6667,
                "iyy": 16.6667,
                "izz": 16.6667,
                "ixy": 0.0,
                "ixz": 0.0,
                "iyz": 0.0,
            },
            "principal_moments": [16.6667, 16.6667, 16.6667],
        }
        out = normalize_mass_properties(
            {
                "volume_mm3": 1000.0,
                "surface_area_mm2": 600.0,
                "mass_g": 1.0,
                "density_g_cm3": 1.0,
                "density_source": "request",
                "mass_source": "computed_from_density",
                "inertia": inertia,
            }
        )
        self.assertEqual(out["inertia"], inertia)

    def test_lightweight_status_views_stay_under_1kb(self):
        import json

        from creo_mechdog import job_pages

        model = {
            "model_id": "m_big",
            "model_name": "asm49",
            "model_type": "assembly",
            "status": "ready",
            "revision": 3,
            "inspection": {
                "volume_mm3": 12345.0,
                "total_surface_area_mm2": 6789.0,
                "bounding_box_mm": [[0, 0, 0], [10, 10, 10]],
                "bounding_box_source": "solid_face_tessellation",
                "counts": {"features": 500, "components": 49},
                "features": [{"id": i, "name": f"f{i}"} for i in range(500)],
            },
        }
        insp_status = model_queries.inspect_page(model, detail="compact", section="status")
        self.assertEqual(insp_status["section"], "status")
        self.assertEqual(insp_status["volume_mm3"], 12345.0)
        self.assertLess(len(json.dumps(insp_status)), 1024)

        list_status = model_queries.list_page([model], lambda _id: model, detail="status")
        self.assertEqual(len(list_status["models"]), 1)
        self.assertNotIn("inspection", list_status["models"][0])
        self.assertLess(len(json.dumps(list_status)), 1024)

        manifest = {
            "job_id": "j1",
            "status": "succeeded",
            "stage": "complete",
            "model_id": "m_big",
            "revision": 3,
            "operations": [{"op": "sketch"} for _ in range(50)],
            "result": {
                "saved_file_reloaded_and_verified": True,
                "volume_mm3": 12345.0,
                "operations": [{"index": i} for i in range(50)],
            },
        }
        job_status = job_pages.job_page(manifest, section="status")
        self.assertEqual(job_status["section"], "status")
        self.assertTrue(job_status["saved_file_reloaded_and_verified"])
        self.assertLess(len(json.dumps(job_status)), 1024)


if __name__ == "__main__":
    unittest.main()
