"""BUG-241: repairs made from the 2026-12-04 live-modelling feedback, part 2.

The source is
``docs/validation/2026-12-04_CREO_0.58.0_复杂钣金特征与草图求解及装配验收缺口.md``
(5.3 and 5.5). These cases cover the three Python-side fixes: an arc can be
submitted as ``three_points`` without hand-computing centre/radius/angles, a
failed record keeps its measured geometry deviation (including the per-stage
verdicts) in the compact result and on the bounded failure block, and an
assembly refuses a part-level ``near`` query instead of answering an empty
measurement.
"""

import unittest

from pydantic import ValidationError

from creo_mechdog import (
    contour_union,
    geometry_deviation,
    operation_results,
    plan_mirror,
    sketch_regions,
)
from creo_mechdog.model_queries import inspect_page
from creo_mechdog.schema import Arc, validate_operations


def deviation_block(**overrides):
    block = {
        "available": True,
        "unavailable_reason": None,
        "measurement_scope": "section",
        "warning_threshold_mm": 0.5,
        "max_deviation_mm": 1.81862,
        "exceeds_warning": True,
        "total": 3,
        "sample": [
            {"entity": "a1", "kind": "arc", "deviation_mm": 0.396665},
            {"entity": "l1", "kind": "line", "deviation_mm": 0.0},
            {"entity": "a2", "kind": "arc", "deviation_mm": 1.81862},
        ],
        "truncated": False,
        "enforced": True,
        "tolerance_source": "request",
        "shape_deviation_mm": 1.110976,
        "residual_mm": 0.2,
        "rigid": False,
        "translation_mm": {"u": 0.1, "v": 0.0},
        "accepted_by_request": True,
        "accepted_rigid": False,
        "stages": {
            "section_regenerate": {
                "available": True,
                "max_deviation_mm": 0.396665,
                "total": 2,
                "sample": [{"entity": "a1", "deviation_mm": 0.396665}],
                "truncated": False,
                "unavailable_reason": None,
            },
            "complete_feature": {
                "available": True,
                "max_deviation_mm": 1.81862,
                "total": 3,
                "sample": [{"entity": "a2", "deviation_mm": 1.81862}],
                "truncated": False,
                "unavailable_reason": None,
            },
        },
    }
    block.update(overrides)
    return block


class ThreePointArcTests(unittest.TestCase):
    def test_on_arc_point_decides_minor_versus_major_arc(self):
        minor = Arc(type="arc", name="a1", three_points=[[10, 0], [0, 10], [-10, 0]])
        self.assertEqual(minor.center, [0.0, 0.0])
        self.assertAlmostEqual(minor.radius, 10.0)
        self.assertAlmostEqual(minor.start_angle, 0.0)
        self.assertAlmostEqual(minor.end_angle, 180.0)
        self.assertEqual(minor.dir, 1)

        # The same start/end with an on-arc point on the other side is the
        # major arc: it must run clockwise and keep the caller's endpoints.
        major = Arc(type="arc", name="a2", three_points=[[10, 0], [-10, 0], [0, 10]])
        self.assertEqual(major.dir, -1)
        self.assertAlmostEqual(major.start_angle, 0.0)
        self.assertAlmostEqual(major.end_angle, 90.0)

    def test_derived_values_are_exact_and_never_serialized_as_three_points(self):
        # Circle through (0,0), (4,3) and (8,0): centre (4, -7/6), radius 25/6.
        arc = Arc(type="arc", name="a1", three_points=[[0, 0], [4, 3], [8, 0]])
        dumped = arc.model_dump()
        self.assertNotIn("three_points", dumped)
        self.assertAlmostEqual(dumped["radius"], 25 / 6)
        self.assertAlmostEqual(dumped["center"][0], 4.0)
        self.assertAlmostEqual(dumped["center"][1], -7 / 6)
        self.assertEqual(dumped["dir"], -1)

    def test_off_centre_circle_is_solved_from_the_three_points(self):
        # P08-style arc: R9.26 around (0, 35) given only by its endpoints and
        # an on-arc point, so no angle arithmetic is needed.
        import math

        center = (0.0, 35.0)
        radius = 9.26
        points = [
            [
                center[0] + radius * math.cos(math.radians(angle)),
                center[1] + radius * math.sin(math.radians(angle)),
            ]
            for angle in (210.0, 270.0, 330.0)
        ]
        arc = Arc(type="arc", name="a1", three_points=points)
        self.assertAlmostEqual(arc.center[0], center[0], places=9)
        self.assertAlmostEqual(arc.center[1], center[1], places=9)
        self.assertAlmostEqual(arc.radius, radius, places=9)
        self.assertEqual(arc.dir, 1)

    def test_conflicting_and_degenerate_forms_are_refused(self):
        cases = (
            (
                {"three_points": [[10, 0], [0, 10], [-10, 0]], "start": [10, 0], "end": [-10, 0]},
                "not both",
            ),
            (
                {"three_points": [[10, 0], [0, 10], [-10, 0]], "start_angle": 0.0},
                "not both",
            ),
            ({"three_points": [[0, 0], [1, 0], [2, 0]]}, "collinear"),
            ({"three_points": [[0, 0], [0, 0], [2, 2]]}, "coincide"),
            ({"three_points": [[10, 0], [0, 10]]}, "three points"),
            (
                {"three_points": [[10, 0], [0, 10], [-10, 0]], "center": [5, 5]},
                "conflicts",
            ),
            (
                {"three_points": [[10, 0], [0, 10], [-10, 0]], "radius": 12.0},
                "conflicts",
            ),
            (
                {"three_points": [[10, 0], [0, 10], [-10, 0]], "dir": -1},
                "conflicts with the on-arc point",
            ),
        )
        for payload, expected in cases:
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValidationError, expected):
                    Arc(type="arc", name="a1", **payload)

    def test_consistent_center_radius_and_dir_are_accepted(self):
        arc = Arc(
            type="arc",
            name="a1",
            center=[0, 0],
            radius=10.0,
            dir=1,
            three_points=[[10, 0], [0, 10], [-10, 0]],
        )
        self.assertAlmostEqual(arc.radius, 10.0)

    def test_center_stays_required_for_every_other_form(self):
        with self.assertRaisesRegex(ValidationError, "requires center"):
            Arc(type="arc", name="a1", radius=10.0, start_angle=0.0, end_angle=90.0)
        with self.assertRaisesRegex(ValidationError, "requires center"):
            Arc(type="arc", name="a1", start=[10, 0], end=[0, 10])
        with self.assertRaisesRegex(ValidationError, "three_points"):
            Arc(type="arc", name="a1", through=[[10, 0], [0, 10], [-10, 0]])


class PreValidationContourUnionTests(unittest.TestCase):
    """BUG-241: submit runs the contour union before schema validation.

    The analyzer therefore receives the caller's raw entities. An arc using the
    robust ``three_points`` form (or only ``start``/``end``) has no derived
    centre/angles yet, so the union step used to raise ``KeyError: 'center'``
    and the live submission never reached validation. These cases pin the two
    input forms the schema supports.
    """

    def _plan(self, entities):
        return [
            {"op": "sketch", "label": "profile", "plane": "XY", "entities": entities},
            {
                "op": "extrude",
                "label": "solid",
                "sketch": "profile",
                "depth": 5.0,
                "direction": "positive",
            },
        ]

    def test_three_point_arc_does_not_break_the_union_step(self):
        entities = [
            {"type": "line", "name": "base", "start": [0.0, 0.0], "end": [20.0, 0.0]},
            {"type": "arc", "name": "cap", "three_points": [[20, 0], [10, 10], [0, 0]]},
        ]
        operations, adaptations = contour_union.auto_union_touching_contours(self._plan(entities))
        self.assertEqual(adaptations, [])
        self.assertEqual(operations[0]["entities"], entities)
        validate_operations(operations)

    def test_endpoint_form_arc_does_not_break_the_union_step(self):
        entities = [
            {
                "type": "arc",
                "name": "cap",
                "center": [10.0, 0.0],
                "radius": 10.0,
                "start": [20.0, 0.0],
                "end": [0.0, 0.0],
            },
            {"type": "line", "name": "base", "start": [0.0, 0.0], "end": [20.0, 0.0]},
        ]
        operations, adaptations = contour_union.auto_union_touching_contours(self._plan(entities))
        self.assertEqual(adaptations, [])
        self.assertEqual(operations[0]["entities"], entities)
        validate_operations(operations)

    def test_schema_invalid_entity_still_reports_the_normal_error(self):
        operations = self._plan(
            [
                {"type": "arc", "name": "cap", "three_points": [[0, 0], [1, 0], [2, 0]]},
                {"type": "line", "name": "base", "start": [0.0, 0.0], "end": [2.0, 0.0]},
            ]
        )
        self.assertEqual(contour_union.auto_union_touching_contours(operations)[0], operations)
        with self.assertRaisesRegex(ValueError, "collinear"):
            validate_operations(operations)


class PreValidationRegionAndMirrorTests(unittest.TestCase):
    """BUG-241: region resolution and mirror expansion also run before schema
    validation. Both used to read ``center`` off a ``three_points`` arc and
    fail with ``KeyError``; they now normalise a copy through the public entity
    union so the derived geometry is what the native payload will carry."""

    def _sketch(self):
        return {
            "op": "sketch",
            "label": "profile",
            "plane": "XY",
            "entities": [
                {"type": "line", "name": "base", "start": [0.0, 5.0], "end": [20.0, 5.0]},
                {"type": "arc", "name": "cap", "three_points": [[20, 5], [10, 15], [0, 5]]},
            ],
        }

    def test_region_resolution_reads_three_point_arc_geometry(self):
        operations = [
            self._sketch(),
            {
                "op": "extrude",
                "label": "solid",
                "sketch": "profile",
                "depth": 5.0,
                "region": {"closed_chain": [{"entity": "base"}, {"entity": "cap"}]},
            },
        ]
        adapted, records = sketch_regions.adapt_region_extrudes(operations)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["entity_names"], ["base", "cap"])
        derived = next(
            operation for operation in adapted if operation["label"] == records[0]["derived_sketch"]
        )
        arc = next(entity for entity in derived["entities"] if entity["name"] == "cap")
        self.assertNotIn("three_points", arc)
        self.assertEqual(arc["center"], [10.0, 5.0])
        self.assertAlmostEqual(arc["radius"], 10.0)
        validate_operations(adapted)

    def test_mirror_expansion_reads_three_point_arc_geometry(self):
        operations = [
            self._sketch(),
            {
                "op": "extrude",
                "label": "solid",
                "sketch": "profile",
                "depth": 5.0,
                "mirror_plane": "XZ",
            },
        ]
        adapted, records = plan_mirror.adapt_mirrored_extrudes(operations)
        self.assertEqual(len(records), 1)
        mirrored = next(
            operation
            for operation in adapted
            if operation["label"] == records[0]["mirrored_sketch"]
        )
        arc = next(entity for entity in mirrored["entities"] if entity["name"] == "cap")
        self.assertNotIn("three_points", arc)
        self.assertEqual(arc["center"], [10.0, -5.0])
        self.assertEqual(arc["dir"], -1)
        self.assertAlmostEqual(arc["radius"], 10.0)
        validate_operations(adapted)


class FailedGeometryDeviationTests(unittest.TestCase):
    def test_compact_projection_keeps_stage_verdicts_and_drops_stage_samples(self):
        compact = geometry_deviation.compact_geometry_deviation(deviation_block())
        self.assertTrue(compact["available"])
        self.assertEqual(compact["max_deviation_mm"], 1.81862)
        self.assertEqual(compact["shape_deviation_mm"], 1.110976)
        self.assertEqual(compact["enforced"], True)
        self.assertEqual(compact["tolerance_source"], "request")
        self.assertEqual(compact["stages"]["complete_feature"]["max_deviation_mm"], 1.81862)
        self.assertNotIn("sample", compact["stages"]["complete_feature"])
        self.assertEqual(
            [item["entity"] for item in compact["displaced_sample"]],
            ["a2", "a1"],
        )

    def test_compact_projection_never_invents_a_measurement(self):
        compact = geometry_deviation.compact_geometry_deviation("not a block")
        self.assertFalse(compact["available"])
        self.assertIn("malformed", compact["unavailable_reason"])

    def test_summary_names_the_stages_and_the_threshold(self):
        summary = geometry_deviation.geometry_deviation_summary(deviation_block())
        self.assertIn("section_regenerate max 0.396665 mm", summary)
        self.assertIn("complete_feature max 1.818620 mm", summary)
        self.assertIn("overall max 1.818620 mm", summary)
        self.assertIn("threshold 0.500000 mm", summary)
        self.assertIn("enforced", summary)
        self.assertIn("shape deviation 1.110976 mm", summary)

    def test_summary_reports_an_unmeasured_block_instead_of_zero(self):
        summary = geometry_deviation.geometry_deviation_summary(
            {"available": False, "unavailable_reason": "no snapshot was taken"}
        )
        self.assertEqual(summary, "geometry deviation not measured: no snapshot was taken")
        self.assertIsNone(geometry_deviation.geometry_deviation_summary({"available": True}))
        self.assertIsNone(geometry_deviation.geometry_deviation_summary(None))

    def test_failed_record_keeps_deviation_in_the_compact_status_core(self):
        record = {
            "op": "sketch",
            "execution_status": "failed",
            "geometry_deviation": deviation_block(),
        }
        core = operation_results._status_core(record, failed=True)
        self.assertEqual(
            core["geometry_deviation"]["stages"]["complete_feature"]["max_deviation_mm"], 1.81862
        )
        self.assertNotIn("sample", core["geometry_deviation"])

    def test_succeeded_record_keeps_the_stage_scalars_without_samples(self):
        record = {
            "op": "sketch",
            "execution_status": "succeeded",
            "geometry_deviation": deviation_block(),
        }
        core = operation_results._status_core(record, failed=False)
        # BUG-241 (remaining scope 2): the per-stage scalars stay in a compact
        # succeeded record too, so a poll can see which stage moved the
        # geometry; the per-entity stage samples stay out.
        self.assertEqual(
            core["geometry_deviation"]["stages"]["complete_feature"]["max_deviation_mm"], 1.81862
        )
        self.assertNotIn("sample", core["geometry_deviation"]["stages"]["complete_feature"])
        self.assertEqual(core["geometry_deviation"]["max_deviation_mm"], 1.81862)

    def test_failed_operation_block_carries_the_deviation_summary(self):
        result = {
            "success": False,
            "failed_operation": {"index": 0, "operation": "sketch"},
            "operations": [{"op": "sketch", "geometry_deviation": deviation_block()}],
        }
        annotated = geometry_deviation.attach_failed_operation_geometry_deviation(result)
        self.assertIn(
            "complete_feature max 1.818620 mm",
            annotated["failed_operation"]["geometry_deviation_summary"],
        )

    def test_summary_is_absent_without_a_failing_record(self):
        for result in (
            {"failed_operation": {"index": 0}, "operations": []},
            {"failed_operation": {"index": None}, "operations": [{"op": "sketch"}]},
            {"operations": [{"op": "sketch"}]},
        ):
            with self.subTest(result=result):
                annotated = geometry_deviation.attach_failed_operation_geometry_deviation(result)
                block = annotated.get("failed_operation")
                if isinstance(block, dict):
                    self.assertNotIn("geometry_deviation_summary", block)


class AssemblyNearQueryTests(unittest.TestCase):
    def _assembly(self):
        return {
            "model_id": "b" * 32,
            "model_name": "asm",
            "model_type": "assembly",
            "revision": 2,
            "status": "ready",
            "updated_at": "2026-12-04",
            "inspection": {
                "healthy": True,
                "model_type": "assembly",
                "counts": {"components": 46},
                "components": [{"id": 1, "name": "c0"}],
                "edges": [],
                "surfaces": [],
            },
        }

    def test_assembly_near_query_is_refused_with_the_part_level_route(self):
        with self.assertRaisesRegex(ValueError, "part-level only"):
            inspect_page(self._assembly(), "full", "surfaces", near=[0, 0, -42])

    def test_part_near_query_still_answers(self):
        part = {
            "model_id": "a" * 32,
            "model_name": "part",
            "revision": 1,
            "status": "ready",
            "updated_at": "2026-12-04",
            "inspection": {
                "healthy": True,
                "has_solid": True,
                "edges": [{"id": 1, "start": [0, 0, 0], "end": [10, 0, 0]}],
                "surfaces": [],
            },
        }
        page = inspect_page(part, "full", "edges", near=[5, 0, 0])
        self.assertEqual(page["near_filter"]["matched_total"], 1)
