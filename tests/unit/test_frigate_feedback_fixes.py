"""Regression tests for the 2026-12-02 frigate 9-item Creo 10 v0.55.0 feedback (BUG-225..229)."""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch

import server
from creo_mechdog import generic_bridge
from creo_mechdog.profile_checks import closed_profile
from creo_mechdog.schema import ExtrudeOp, SketchOp, validate_operations


class CallbackFreeRouteHintTests(unittest.TestCase):
    """BUG-225: BLEND_CALLBACK_SETUP_REQUIRED states updated seeds and assembly workaround."""

    def test_loft_hint_lists_12_seed_matrix_and_assembly_route(self) -> None:
        hint = generic_bridge.callback_free_route_hint(has_loft=True, has_panel=False)
        self.assertIn("2/3/4/5/6 straight & 2/3/4/5/6/7/8 smooth", hint)
        self.assertIn("creo_new_assembly + assemble_component", hint)


class DraftCollapsePreflightTests(unittest.TestCase):
    """BUG-226: draft_angle semantics and pre-submission collapse rejection."""

    def test_schema_documents_sign_neutral_plane_and_ellipse_curvature(self) -> None:
        desc = ExtrudeOp.model_fields["draft_angle"].description
        self.assertIn("neutral plane = sketch plane", desc)
        self.assertIn("Positive angles flare OUTWARD", desc)
        self.assertIn("negative angles taper INWARD", desc)
        self.assertIn("2*delta", desc)
        self.assertIn("min(a,b)^2 / max(a,b)", desc)
        self.assertIn("DRAFT_COLLAPSES_SECTION", desc)

    def test_circle_collapse_rejected_with_safe_angle(self) -> None:
        ops = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk_c",
                    "plane": "XY",
                    "entities": [{"type": "circle", "name": "c1", "center": [0, 0], "radius": 10}],
                },
                {
                    "op": "extrude",
                    "label": "ex_c",
                    "sketch": "sk_c",
                    "mode": "add",
                    "depth": 20,
                    "draft_angle": -30,
                },
            ]
        )
        with self.assertRaisesRegex(ValueError, r"DRAFT_COLLAPSES_SECTION.*26\.57 deg"):
            generic_bridge._check_draft_collapse(ops)

    def test_ellipse_curvature_collapse_reproduces_frigate_bulb_case(self) -> None:
        # Feedback report issue 3: ellipse semi-axes (1500, 598), depth 6000, -3.0 deg
        ops = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk_e",
                    "plane": "XY",
                    "entities": [
                        {
                            "type": "ellipse",
                            "name": "e1",
                            "center": [0, 0],
                            "x_radius": 1500,
                            "y_radius": 598,
                        }
                    ],
                },
                {
                    "op": "extrude",
                    "label": "ex_e",
                    "sketch": "sk_e",
                    "mode": "add",
                    "depth": 6000,
                    "draft_angle": -3.0,
                },
            ]
        )
        with self.assertRaisesRegex(
            ValueError, r"DRAFT_COLLAPSES_SECTION.*curvature radius b\^2/a"
        ):
            generic_bridge._check_draft_collapse(ops)

    def test_rectangle_collapse_and_safe_symmetric_pass(self) -> None:
        collapsed = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk_r",
                    "plane": "XY",
                    "entities": [
                        {"type": "rectangle", "name": "r1", "min": [-5, -5], "max": [5, 5]}
                    ],
                },
                {
                    "op": "extrude",
                    "label": "ex_r",
                    "sketch": "sk_r",
                    "mode": "add",
                    "depth": 20,
                    "draft_angle": -15,
                },
            ]
        )
        with self.assertRaisesRegex(ValueError, r"DRAFT_COLLAPSES_SECTION.*minimum half-span"):
            generic_bridge._check_draft_collapse(collapsed)

        # Symmetric uses depth/2 = 10 mm -> delta = 10*tan(15 deg) = 2.68 mm < 5 mm (safe)
        safe_sym = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk_r2",
                    "plane": "XY",
                    "entities": [
                        {"type": "rectangle", "name": "r1", "min": [-5, -5], "max": [5, 5]}
                    ],
                },
                {
                    "op": "extrude",
                    "label": "ex_r2",
                    "sketch": "sk_r2",
                    "mode": "add",
                    "direction": "symmetric",
                    "depth": 20,
                    "draft_angle": -15,
                },
            ]
        )
        generic_bridge._check_draft_collapse(safe_sym)

        # Positive outward flare is always allowed
        safe_out = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk_r3",
                    "plane": "XY",
                    "entities": [
                        {"type": "rectangle", "name": "r1", "min": [-5, -5], "max": [5, 5]}
                    ],
                },
                {
                    "op": "extrude",
                    "label": "ex_r3",
                    "sketch": "sk_r3",
                    "mode": "add",
                    "depth": 20,
                    "draft_angle": 45,
                },
            ]
        )
        generic_bridge._check_draft_collapse(safe_out)


class SurfacePlaneFrameDocTests(unittest.TestCase):
    """BUG-227: deterministic surface support u_axis/v_axis rules are published."""

    def test_sketch_plane_and_tool_doc_publish_frame_rule(self) -> None:
        desc = SketchOp.model_fields["plane"].description
        self.assertIn("|normal.x|<0.9", desc)
        self.assertIn("v_axis = normalize(normal x u_axis)", desc)
        self.assertIn("normal = u_axis x v_axis", desc)
        self.assertIn("|n.x|<0.9", server.creo_create_sketch.__doc__)
        self.assertIn("v_axis = normalize(n x u_axis)", server.creo_create_sketch.__doc__)


class LoftEndpointSnappingPreflightTests(unittest.TestCase):
    """BUG-228: creo_new_loft_part preflight honors snap_endpoints and endpoint_policy='weld'."""

    @staticmethod
    def _section_with_seam(label: str, z: float, gap: float, **extras) -> dict:
        # Closed 2-line + 1-arc-like loop with a controlled endpoint gap at (20, 0)
        sec = {
            "op": "sketch",
            "label": label,
            "plane": "XY",
            "offset": z,
            "entities": [
                {"type": "line", "name": "l1", "start": [0, 0], "end": [20, 0]},
                {"type": "line", "name": "l2", "start": [20, gap], "end": [20, 10]},
                {"type": "line", "name": "l3", "start": [20, 10], "end": [0, 10]},
                {"type": "line", "name": "l4", "start": [0, 10], "end": [0, 0]},
            ],
        }
        sec.update(extras)
        return sec

    def test_unsnapped_gap_rejected_but_snap_endpoints_passes_preflight(self) -> None:
        s0 = self._section_with_seam("sec0", 0.0, 0.005)
        s1 = self._section_with_seam("sec1", 50.0, 0.0)
        with self.assertRaisesRegex(ValueError, r"Section sec0: Profile is open or branched"):
            generic_bridge.new_loft_part(None, None, [s0, s1])

        s0_snap = self._section_with_seam(
            "sec0", 0.0, 0.005, snap_endpoints=True, max_endpoint_move_mm=0.05
        )
        with patch.object(generic_bridge, "submit", return_value={"job_id": "fake"}) as mock_sub:
            res = generic_bridge.new_loft_part(None, None, [s0_snap, s1])
        self.assertEqual(res["job_id"], "fake")
        mock_sub.assert_called_once()

    def test_weld_policy_passes_new_loft_part_preflight(self) -> None:
        s0_weld = self._section_with_seam(
            "sec0", 0.0, 0.005, endpoint_policy="weld", max_endpoint_move_mm=0.05
        )
        s1 = self._section_with_seam("sec1", 50.0, 0.0)
        with patch.object(generic_bridge, "submit", return_value={"job_id": "fake"}) as mock_sub:
            res = generic_bridge.new_loft_part(None, None, [s0_weld, s1])
        self.assertEqual(res["job_id"], "fake")
        mock_sub.assert_called_once()

    def test_branched_vertex_error_suggests_outer_contour_merge(self) -> None:
        # Two triangles sharing one vertex (0,0) -> degree 4 at (0,0)
        entities = [
            {"type": "line", "name": "a1", "start": [0, 0], "end": [10, 0]},
            {"type": "line", "name": "a2", "start": [10, 0], "end": [5, 5]},
            {"type": "line", "name": "a3", "start": [5, 5], "end": [0, 0]},
            {"type": "line", "name": "b1", "start": [0, 0], "end": [-10, 0]},
            {"type": "line", "name": "b2", "start": [-10, 0], "end": [-5, -5]},
            {"type": "line", "name": "b3", "start": [-5, -5], "end": [0, 0]},
        ]
        with self.assertRaisesRegex(
            ValueError, r"4 curves meet at one vertex.*merge adjacent loops"
        ):
            closed_profile(entities)


class DocsGuidanceTests(unittest.TestCase):
    """BUG-229: b_spline_cut_approximation_segments and creo_get_job wait/sections docs."""

    def test_bspline_cut_and_get_job_schema_descriptions(self) -> None:
        bs_desc = ExtrudeOp.model_fields["b_spline_cut_approximation_segments"].description
        self.assertIn("24-64", bs_desc)
        self.assertIn("mode='cut'", bs_desc)

        tools = {t.name: t for t in asyncio.run(server.mcp.list_tools())}
        gj_props = tools["creo_get_job"].input_schema["properties"]
        self.assertIn("inspection_summary", gj_props["sections"]["description"])
        self.assertIn("empty array []", gj_props["sections"]["description"])
        self.assertIn(">=200 features", gj_props["wait_seconds"]["description"])


if __name__ == "__main__":
    unittest.main()
