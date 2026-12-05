"""BUG-242/#4: requested-arc seating audit and endpoint-fixed re-seat.

Three inputs must be told apart before submission:

* arcs whose requested endpoints coincide exactly while each centre misses the
  circle through its own endpoints (a text-export radius mismatch) - the build
  projects the endpoints and opens the seam;
* a genuinely weldable narrow seam on one circle - welding may close it;
* a contour that is really missing a segment - only the input can fix it.

The re-seat option must keep both requested endpoints, move the centre onto
the chord's perpendicular bisector, publish centre/radius/direction, and refuse
before a job exists when the caller's bound is exceeded.
"""

from __future__ import annotations

import math
import unittest

from pydantic import ValidationError

from creo_mechdog import arc_reseat, geometry_deviation
from creo_mechdog.schema import validate_operations


def mismatch_arcs():
    """Two arcs around (0, 0): shared endpoints, 0.002 mm radius mismatch."""
    return [
        {
            "type": "arc",
            "name": "a1",
            "center": [0.0, 0.0],
            "radius": 10.0,
            "start": [10.0, 0.0],
            "end": [-10.002, 0.0],
        },
        {
            "type": "arc",
            "name": "a2",
            "center": [0.0, 0.0],
            "radius": 10.002,
            "start": [-10.002, 0.0],
            "end": [10.0, 0.0],
        },
    ]


def weldable_seam(gap=5e-5, radius=200.0):
    """Two arcs on one circle whose closing seam is `gap` mm wide."""
    return [
        {
            "type": "arc",
            "name": "b1",
            "center": [0.0, 0.0],
            "radius": radius,
            "start_angle": 0.0,
            "end_angle": 180.0,
        },
        {
            "type": "arc",
            "name": "b2",
            "center": [0.0, 0.0],
            "radius": radius,
            "start_angle": 180.0,
            "end_angle": 360.0 - math.degrees(gap / radius),
        },
    ]


def missing_segment(gap=0.5, radius=200.0):
    """Two arcs on one circle with a gap far beyond every closure scale."""
    return [
        {
            "type": "arc",
            "name": "c1",
            "center": [0.0, 0.0],
            "radius": radius,
            "start_angle": 0.0,
            "end_angle": 180.0,
        },
        {
            "type": "arc",
            "name": "c2",
            "center": [0.0, 0.0],
            "radius": radius,
            "start_angle": 180.0,
            "end_angle": 360.0 - math.degrees(gap / radius),
        },
    ]


def plan(entities, **sketch_overrides):
    sketch = {"op": "sketch", "label": "profile", "plane": "XY", "entities": entities}
    sketch.update(sketch_overrides)
    return [
        sketch,
        {"op": "extrude", "label": "solid", "sketch": "profile", "depth": 3.0},
    ]


class ArcSeatingAuditTests(unittest.TestCase):
    def test_audit_names_the_arc_and_both_end_radii(self):
        dumped = validate_operations(
            plan(mismatch_arcs(), arc_reseat="fit_endpoints", max_arc_reseat_mm=0.01)
        )
        audit = dumped[0]["arc_input_audit"]
        self.assertEqual(audit["method"], "analytic-input")
        self.assertAlmostEqual(audit["max_radius_mismatch_mm"], 0.002, places=9)
        first = next(arc for arc in audit["arcs"] if arc["entity"] == "a1")
        self.assertAlmostEqual(first["start_radius_mm"], 10.0, places=12)
        self.assertAlmostEqual(first["end_radius_mm"], 10.002, places=12)
        self.assertAlmostEqual(first["radius_mismatch_mm"], 0.002, places=12)
        self.assertAlmostEqual(first["end_projected_mm"], 0.002, places=12)
        join = audit["joins"][0]
        self.assertEqual(sorted(join["entities"]), ["a1", "a2"])
        self.assertAlmostEqual(join["requested_gap_mm"], 0.0, places=12)
        self.assertAlmostEqual(join["projected_gap_mm"], 0.002, places=12)

    def test_mismatch_rejection_gives_the_entity_values_and_fixes(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations(plan(mismatch_arcs()))
        message = str(caught.exception)
        self.assertIn("[arc_reseat] a1", message)
        self.assertIn("10.000000", message)
        self.assertIn("10.002000", message)
        self.assertIn("0.002000 mm", message)
        self.assertIn("requested 0.000000 mm, built 0.002000 mm", message)
        self.assertIn("three_points=[start, on_arc, end]", message)
        self.assertIn("arc_reseat='fit_endpoints'", message)
        self.assertIn("max_arc_reseat_mm >=", message)
        self.assertIn("arc_inconsistent", message)
        # A wider closure tolerance would admit the wrong shape; the generic
        # tolerance remediation must not be offered for this profile.
        self.assertNotIn("set closure_tolerance_mm", message)

    def test_a_weldable_seam_still_recommends_weld(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations(plan(weldable_seam(), dimensioning="coordinates"))
        message = str(caught.exception)
        self.assertIn("All 1 near join(s) are weldable", message)
        self.assertIn("endpoint_policy='weld'", message)
        self.assertNotIn("[arc_reseat]", message)

    def test_a_missing_segment_is_not_dressed_up_as_weldable(self):
        with self.assertRaises(ValueError) as caught:
            validate_operations(plan(missing_segment()))
        message = str(caught.exception)
        self.assertIn("structurally open", message)
        self.assertNotIn("All 1 near join(s) are weldable", message)
        self.assertNotIn("[arc_reseat]", message)


class EndpointFixedReseatTests(unittest.TestCase):
    def _dumped(self, bound=0.01):
        return validate_operations(
            plan(mismatch_arcs(), arc_reseat="fit_endpoints", max_arc_reseat_mm=bound)
        )

    def test_reseat_keeps_both_endpoints_and_joins_the_arcs(self):
        dumped = self._dumped()
        entities = dumped[0]["entities"]
        centers = {tuple(entity["center"]) for entity in entities}
        radii = {entity["radius"] for entity in entities}
        self.assertEqual(len(centers), 1)
        self.assertEqual(len(radii), 1)
        center_x, center_y = centers.pop()
        radius = radii.pop()
        for entity in entities:
            for angle, requested in (
                (entity["start_angle"], [10.0, 0.0] if entity["name"] == "a1" else [-10.002, 0.0]),
                (entity["end_angle"], [-10.002, 0.0] if entity["name"] == "a1" else [10.0, 0.0]),
            ):
                actual = (
                    center_x + radius * math.cos(math.radians(angle)),
                    center_y + radius * math.sin(math.radians(angle)),
                )
                self.assertAlmostEqual(actual[0], requested[0], places=9)
                self.assertAlmostEqual(actual[1], requested[1], places=9)
        self.assertAlmostEqual(radius, 10.001, places=9)
        self.assertAlmostEqual(center_x, -0.001, places=9)
        receipt = dumped[0]["arc_reseat_receipt"]
        self.assertTrue(receipt["applied"])
        self.assertEqual(receipt["mode"], "fit_endpoints")
        self.assertAlmostEqual(receipt["max_center_shift_mm"], 0.001, places=9)
        self.assertAlmostEqual(receipt["max_radius_change_mm"], 0.001, places=9)
        a1 = next(entry for entry in receipt["arcs"] if entry["entity"] == "a1")
        self.assertAlmostEqual(a1["center_shift_direction_deg"], 180.0, places=9)
        self.assertEqual(a1["dir"], 1)
        self.assertEqual(a1["endpoint_move_mm"], 0.0)
        self.assertAlmostEqual(a1["sweep_before_deg"], 180.0, places=9)
        self.assertAlmostEqual(a1["sweep_after_deg"], 180.0, places=9)

    def test_a_bound_below_the_correction_is_refused_before_submission(self):
        with self.assertRaises(ValueError) as caught:
            self._dumped(bound=1e-4)
        message = str(caught.exception)
        self.assertIn("operations[0].arc_reseat", message)
        self.assertIn("max_reseat_exceeded", message)
        self.assertIn("centre shift 0.001000 mm", message)
        self.assertIn("towards 180.0 deg", message)
        self.assertIn("radius change 0.001000 mm", message)
        self.assertIn("max_arc_reseat_mm=0.0001", message)

    def test_reseat_requires_an_explicit_bound(self):
        with self.assertRaises(ValidationError) as caught:
            validate_operations(plan(mismatch_arcs(), arc_reseat="fit_endpoints"))
        message = str(caught.exception)
        self.assertIn("requires max_arc_reseat_mm", message)

    def test_reseat_stage_is_separate_from_solver_drift(self):
        dumped = self._dumped()
        receipt = dumped[0]["arc_reseat_receipt"]
        stage = geometry_deviation.arc_reseat_stage(receipt)
        self.assertTrue(stage["available"])
        self.assertAlmostEqual(stage["max_deviation_mm"], 0.001, places=9)
        self.assertEqual(
            sorted({sample["measurement"] for sample in stage["sample"]}),
            ["center_shift", "radius_change"],
        )
        record = {"op": "sketch", "index": 0, "succeeded": True}
        geometry_deviation.attach_python_stage_evidence({"operations": [record]}, dumped)
        stages = record["geometry_deviation"]["stages"]
        self.assertIn("arc_reseat", stages)
        self.assertNotIn("parse", stages)
        self.assertAlmostEqual(stages["arc_reseat"]["max_deviation_mm"], 0.001, places=9)

    def test_three_point_arc_is_not_re_seated(self):
        exact = {
            "type": "arc",
            "name": "cap",
            "three_points": [[10.0, 0.0], [0.0, 10.0], [-10.0, 0.0]],
        }
        base = {"type": "line", "name": "base", "start": [-10.0, 0.0], "end": [10.0, 0.0]}
        dumped = validate_operations(
            plan([base, exact], arc_reseat="fit_endpoints", max_arc_reseat_mm=0.01)
        )
        arc = next(entity for entity in dumped[0]["entities"] if entity["name"] == "cap")
        self.assertEqual(arc["center"], [0.0, 0.0])
        self.assertAlmostEqual(arc["radius"], 10.0, places=12)
        receipt = dumped[0]["arc_reseat_receipt"]
        self.assertFalse(receipt["applied"])
        self.assertEqual(receipt["reason"], arc_reseat.REASON_NO_ENDPOINTS)

    def test_angle_form_arcs_are_left_untouched(self):
        dumped = validate_operations(
            plan(weldable_seam(), arc_reseat="fit_endpoints", max_arc_reseat_mm=0.01)
        )
        receipt = dumped[0]["arc_reseat_receipt"]
        self.assertFalse(receipt["applied"])
        self.assertEqual(receipt["reason"], arc_reseat.REASON_NO_ENDPOINTS)


if __name__ == "__main__":
    unittest.main()
