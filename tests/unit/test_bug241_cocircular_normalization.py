"""BUG-241 (remaining scope 1): submission-time arc normalization evidence.

The 2026-12-04 TXT modelling feedback reported two things the endpoint policy
could not do: an arc endpoint rounded to three decimals sat off its declared
circle and the neighbour never followed it, and two arcs that describe one
circle arrived with slightly different centres and radii. Both moves are now
measured and published instead of silent, and co-circular unification only
happens when the caller asked for snapping.
"""

import math
import unittest

from creo_mechdog import (
    arc_cocircular,
    endpoint_welding,
    geometry_deviation,
    job_projection,
)
from creo_mechdog.schema import Arc, arc_endpoint_normalization, validate_operations


def _point(center, radius, degrees):
    return [
        center[0] + radius * math.cos(math.radians(degrees)),
        center[1] + radius * math.sin(math.radians(degrees)),
    ]


def _rounded_arc_profile():
    """P08-style arc: text endpoints rounded to three decimals."""
    center, radius = [0.0, 35.0], 9.26
    start = [round(value, 3) for value in _point(center, radius, 210.0)]
    end = [round(value, 3) for value in _point(center, radius, 330.0)]
    return [
        {
            "type": "arc",
            "name": "a1",
            "center": center,
            "radius": radius,
            "start": start,
            "end": end,
        },
        {"type": "line", "name": "l1", "start": end, "end": [end[0] + 10.0, end[1]]},
        {"type": "line", "name": "l2", "start": [start[0] - 10.0, start[1]], "end": start},
    ]


def _two_arc_circle(center_shift=0.0003, radius_delta=0.0004):
    """Two arcs of one circle whose centre and radius were rounded apart."""
    first = {"type": "arc", "name": "a1", "center": [0.0, 35.0], "radius": 9.26}
    second = {
        "type": "arc",
        "name": "a2",
        "center": [center_shift, 35.0 + center_shift],
        "radius": 9.26 + radius_delta,
    }
    first.update(
        start=_point(first["center"], first["radius"], 200.0),
        end=_point(first["center"], first["radius"], 270.0),
    )
    second.update(
        start=_point(second["center"], second["radius"], 270.0),
        end=_point(second["center"], second["radius"], 340.0),
    )
    return [first, second]


class ArcEndpointNormalizationTests(unittest.TestCase):
    def test_the_record_publishes_the_move_the_normaliser_applied(self):
        arc = Arc(
            type="arc",
            name="a1",
            center=[0.0, 35.0],
            radius=9.26,
            start=[-8.019, 30.37],
            end=[8.019, 30.37],
        )
        record = arc_endpoint_normalization([arc])
        self.assertEqual(record["endpoint_count"], 2)
        self.assertAlmostEqual(record["max_move_mm"], 0.00034228, places=7)
        entry = record["entities"][0]
        self.assertEqual(entry["requested_start"], [-8.019, 30.37])
        self.assertAlmostEqual(entry["start_move_mm"], 0.00034228, places=7)
        # The built endpoint is the one the caller must connect to.
        self.assertAlmostEqual(math.dist(entry["actual_start"], [0.0, 35.0]), 9.26, places=9)

    def test_an_exact_endpoint_pair_reports_no_move(self):
        arc = Arc(
            type="arc",
            name="a1",
            center=[0.0, 0.0],
            radius=10.0,
            start=[10.0, 0.0],
            end=[0.0, 10.0],
        )
        record = arc_endpoint_normalization([arc])
        self.assertLess(record["max_move_mm"], 1e-9)

    def test_three_point_and_angle_arcs_have_nothing_to_report(self):
        through = Arc(type="arc", name="a1", three_points=[[10, 0], [0, 10], [-10, 0]])
        angles = Arc(
            type="arc", name="a2", center=[0, 0], radius=10.0, start_angle=0.0, end_angle=90.0
        )
        self.assertIsNone(arc_endpoint_normalization([through, angles]))

    def test_validate_operations_attaches_the_record(self):
        dumped = validate_operations(
            [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
        )
        record = dumped[0]["arc_endpoint_normalization"]
        self.assertAlmostEqual(record["max_move_mm"], 0.00034228, places=7)

    def test_an_echoed_plan_drops_the_internal_receipts(self):
        dumped = validate_operations(
            [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
        )
        prepared = endpoint_welding.prepare_operations(dumped)
        # Re-validating the normalized operation (an echoed plan) must not fail
        # on the service's own receipts.
        again = validate_operations(prepared)
        self.assertNotIn("arc_endpoint_normalization", again[0])
        self.assertNotIn("cocircular_receipt", again[0])


class NeighborFollowsNormalizedArcTests(unittest.TestCase):
    def test_the_neighbour_follows_the_arc_endpoint_that_is_built(self):
        dumped = validate_operations(
            [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
        )
        prepared = endpoint_welding.prepare_operations(dumped)
        operation = prepared[0]
        receipt = operation["snap_endpoint_receipt"]
        self.assertTrue(receipt["snap"]["applied"])
        self.assertAlmostEqual(receipt["snap"]["max_shift_mm"], 0.00034228, places=7)
        self.assertAlmostEqual(receipt["max_geometry_move_mm"], 0.00034228, places=7)
        arc = next(entity for entity in operation["entities"] if entity["type"] == "arc")
        built_start = _point(arc["center"], arc["radius"], arc["start_angle"])
        line = next(entity for entity in operation["entities"] if entity["name"] == "l2")
        self.assertAlmostEqual(math.dist(line["end"], built_start), 0.0, places=12)

    def test_the_move_is_published_on_the_operation_result(self):
        operations = endpoint_welding.prepare_operations(
            validate_operations(
                [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
            )
        )
        result = {"operations": [{"index": 0, "op": "sketch"}]}
        endpoint_welding.annotate_result(result, operations)
        entry = result["operations"][0]
        self.assertAlmostEqual(
            entry["arc_endpoint_normalization"]["max_move_mm"], 0.00034228, places=7
        )
        self.assertIn("arc_cocircular", entry)
        self.assertFalse(entry["arc_cocircular"]["applied"])

    def test_the_compact_projection_keeps_the_measured_move(self):
        operations = endpoint_welding.prepare_operations(
            validate_operations(
                [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
            )
        )
        result = {"operations": [{"index": 0, "op": "sketch"}]}
        endpoint_welding.annotate_result(result, operations)
        compact = job_projection.compact_operation(result["operations"][0])
        self.assertAlmostEqual(
            compact["arc_endpoint_normalization"]["max_move_mm"], 0.00034228, places=7
        )
        self.assertIn("bound_mm", compact["arc_cocircular"])
        self.assertNotIn("entities", compact["arc_endpoint_normalization"])


class CocircularSnapTests(unittest.TestCase):
    def test_plan_reports_the_cluster_without_moving_geometry(self):
        entities = _two_arc_circle()
        report = arc_cocircular.plan(entities, 0.01)
        self.assertFalse(report["applied"])
        self.assertEqual(report["applicable_clusters"], 1)
        self.assertEqual(report["clusters"][0]["members"], ["a1", "a2"])
        self.assertGreater(report["max_move_mm"], 0.0)
        self.assertEqual(entities[0]["center"], [0.0, 35.0])
        self.assertEqual(entities[0]["radius"], 9.26)

    def test_apply_puts_both_arcs_on_one_circle_and_reports_the_move(self):
        entities, receipt = arc_cocircular.apply(_two_arc_circle(), 0.01)
        self.assertTrue(receipt["applied"])
        self.assertEqual(receipt["applied_cluster_count"], 1)
        self.assertLessEqual(receipt["max_move_mm"], 0.01)
        first, second = entities
        self.assertEqual(first["center"], second["center"])
        self.assertEqual(first["radius"], second["radius"])
        # Both arcs now live on one circle; the junction seam that is left is
        # the endpoint policy's job and stays inside the caller's bound.
        junction = math.dist(
            _point(first["center"], first["radius"], first["end_angle"]),
            _point(second["center"], second["radius"], second["start_angle"]),
        )
        self.assertLessEqual(junction, 0.01)
        moved = receipt["clusters"][0]["arcs"][0]
        self.assertEqual(moved["entity"], "a1")
        self.assertGreater(moved["radius_move_mm"], 0.0)
        self.assertGreater(moved["center_move_mm"], 0.0)

    def test_a_cluster_beyond_the_bound_is_refused_and_left_alone(self):
        # Two arcs over the same angular span whose circles differ by 0.007 mm
        # in both centre and radius: they cluster inside 0.01 mm, but adopting
        # either circle would move the far endpoint by 0.014 mm.
        first = {"type": "arc", "name": "a1", "center": [0.0, 0.0], "radius": 10.0}
        second = {"type": "arc", "name": "a2", "center": [0.0, 0.007], "radius": 10.007}
        for arc in (first, second):
            arc.update(
                start=_point(arc["center"], arc["radius"], 0.0),
                end=_point(arc["center"], arc["radius"], 90.0),
            )
        rewritten, receipt = arc_cocircular.apply([first, second], 0.01)
        self.assertFalse(receipt["applied"])
        self.assertEqual(receipt["refused"][0]["reason"], arc_cocircular.REFUSAL_MOVE_EXCEEDED)
        self.assertGreater(receipt["refused"][0]["max_move_mm"], 0.01)
        self.assertEqual(rewritten[0]["radius"], 10.0)
        self.assertEqual(rewritten[1]["radius"], 10.007)
        self.assertEqual(rewritten[1]["center"], [0.0, 0.007])

    def test_arcs_that_do_not_touch_are_never_unified(self):
        entities = _two_arc_circle()
        # Same circle family, but the second arc sits on the far side.
        entities[1].update(
            start=_point(entities[1]["center"], entities[1]["radius"], 20.0),
            end=_point(entities[1]["center"], entities[1]["radius"], 80.0),
        )
        report = arc_cocircular.plan(entities, 0.01)
        self.assertEqual(report["cluster_count"], 0)
        self.assertEqual(report["max_move_mm"], 0.0)

    def test_snap_endpoints_applies_the_unification_before_the_pairs(self):
        entities = _two_arc_circle()
        closing = [
            {
                "type": "line",
                "name": "l1",
                "start": _point(entities[1]["center"], entities[1]["radius"], 340.0),
                "end": [
                    _point(entities[1]["center"], entities[1]["radius"], 340.0)[0] + 12.0,
                    _point(entities[1]["center"], entities[1]["radius"], 340.0)[1],
                ],
            },
            {
                "type": "line",
                "name": "l2",
                "start": [
                    _point(entities[0]["center"], entities[0]["radius"], 200.0)[0] - 12.0,
                    _point(entities[0]["center"], entities[0]["radius"], 200.0)[1],
                ],
                "end": _point(entities[0]["center"], entities[0]["radius"], 200.0),
            },
        ]
        dumped = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk1",
                    "entities": entities + closing,
                    "snap_endpoints": True,
                    "max_endpoint_move_mm": 0.01,
                }
            ]
        )
        operation = endpoint_welding.prepare_operations(dumped)[0]
        receipt = operation["cocircular_receipt"]
        self.assertTrue(receipt["applied"])
        self.assertLessEqual(receipt["max_move_mm"], 0.01)
        arcs = [entity for entity in operation["entities"] if entity["type"] == "arc"]
        self.assertEqual(arcs[0]["center"], arcs[1]["center"])
        self.assertEqual(arcs[0]["radius"], arcs[1]["radius"])

    def test_report_policy_only_plans_the_unification(self):
        dumped = validate_operations(
            [
                {
                    "op": "sketch",
                    "label": "sk1",
                    "entities": _two_arc_circle(),
                    "max_endpoint_move_mm": 0.01,
                }
            ]
        )
        operation = endpoint_welding.prepare_operations(dumped)[0]
        receipt = operation["cocircular_receipt"]
        self.assertFalse(receipt["applied"])
        self.assertEqual(receipt["applicable_clusters"], 1)


class PythonStageEvidenceTests(unittest.TestCase):
    """Remaining scope 2: parse and profile-check stages reach the result."""

    def test_the_parse_stage_reports_the_normalisation_move(self):
        stage = geometry_deviation.parse_stage(
            {
                "entities": [
                    {
                        "entity": "a1",
                        "requested_start": [-8.019, 30.37],
                        "actual_start": [-8.0192, 30.3697],
                        "start_move_mm": 0.00034228,
                    }
                ],
                "max_move_mm": 0.00034228,
            }
        )
        self.assertTrue(stage["available"])
        self.assertAlmostEqual(stage["max_deviation_mm"], 0.00034228, places=7)
        self.assertEqual(stage["total"], 1)
        self.assertEqual(stage["sample"][0]["measurement"], "start_endpoint")

    def test_a_profile_without_a_normalisation_move_is_not_a_zero(self):
        stage = geometry_deviation.parse_stage(None)
        self.assertFalse(stage["available"])
        self.assertIsNone(stage["max_deviation_mm"])
        self.assertIn("normalization", stage["unavailable_reason"])

    def test_the_profile_check_stage_measures_the_submitted_joins(self):
        entities = validate_operations(
            [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
        )[0]["entities"]
        stage = geometry_deviation.python_profile_check_stage(entities)
        self.assertTrue(stage["available"])
        self.assertIsNotNone(stage["max_deviation_mm"])
        self.assertGreaterEqual(stage["total"], 1)

    def test_the_profile_check_stage_never_fabricates_a_measurement(self):
        stage = geometry_deviation.python_profile_check_stage([])
        self.assertFalse(stage["available"])
        self.assertIsNone(stage["max_deviation_mm"])
        self.assertIn("no profile entity", stage["unavailable_reason"])

    def test_both_python_stages_are_merged_into_the_operation_record(self):
        operations = endpoint_welding.prepare_operations(
            validate_operations(
                [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
            )
        )
        result = {"operations": [{"index": 0, "op": "sketch"}]}
        geometry_deviation.attach_python_stage_evidence(result, operations)
        block = result["operations"][0]["geometry_deviation"]
        self.assertFalse(block["available"])
        self.assertIn("executor reported no geometry deviation", block["unavailable_reason"])
        self.assertAlmostEqual(block["stages"]["parse"]["max_deviation_mm"], 0.00034228, places=7)
        self.assertTrue(block["stages"]["python_profile_check"]["available"])

    def test_native_stages_are_kept_next_to_the_python_stages(self):
        operations = endpoint_welding.prepare_operations(
            validate_operations(
                [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
            )
        )
        result = {
            "operations": [
                {
                    "index": 0,
                    "op": "sketch",
                    "geometry_deviation": {
                        "available": True,
                        "max_deviation_mm": 0.4,
                        "stages": {
                            "section_regenerate": {
                                "available": True,
                                "max_deviation_mm": 0.4,
                                "total": 1,
                                "sample": [],
                                "truncated": False,
                                "unavailable_reason": None,
                            }
                        },
                    },
                }
            ]
        }
        geometry_deviation.attach_python_stage_evidence(result, operations)
        stages = result["operations"][0]["geometry_deviation"]["stages"]
        self.assertEqual(stages["section_regenerate"]["max_deviation_mm"], 0.4)
        self.assertIn("parse", stages)
        self.assertIn("python_profile_check", stages)

    def test_a_refused_record_summary_names_the_python_stages(self):
        operations = endpoint_welding.prepare_operations(
            validate_operations(
                [{"op": "sketch", "label": "sk1", "entities": _rounded_arc_profile()}]
            )
        )
        result = {
            "success": False,
            "failed_operation": {"index": 0, "operation": "sketch"},
            "operations": [{"index": 0, "op": "sketch"}],
        }
        geometry_deviation.attach_python_stage_evidence(result, operations)
        geometry_deviation.attach_failed_operation_geometry_deviation(result)
        summary = result["failed_operation"]["geometry_deviation_summary"]
        self.assertIn("parse max 0.000342 mm", summary)


if __name__ == "__main__":
    unittest.main()
