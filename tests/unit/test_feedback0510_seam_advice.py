"""BUG-207 / 0.50 series dispatch card C: admission advice for sub-coincidence seams.

Live measurement 2026-11-29 (Creo 10, ``tools/test_feedback0510_sketch_live.py --case small``):
a 30x20 outline with a 2.78e-7 mm line/arc seam closes with ``snap_endpoints=true`` but is
refused in ``coordinates`` dimensioning, and the refusal claimed the contour was
"structurally open or wider than the 1e-04 mm diagnostic scale" although the gap is
360x smaller than that scale. The seam is simply below the endpoint welding
coincidence tolerance, which the advice must say.
"""

from __future__ import annotations

import math
import unittest

from creo_mechdog import endpoint_welding, profile_diagnostics


def line(name, start, end):
    return {"type": "line", "name": name, "start": list(start), "end": list(end)}


def arc(name, center, radius, start_angle, end_angle, direction):
    return {
        "type": "arc",
        "name": name,
        "center": list(center),
        "radius": radius,
        "start_angle": start_angle,
        "end_angle": end_angle,
        "dir": direction,
    }


def mixed_entities(gap=0.0):
    """Same outline as the live sample: R1.5 corners, shallow R50 top arc, line/arc seam."""
    r = 1.5
    cx, cy, big = 15.0, 12.0 - math.sqrt(50.0**2 - 15.0**2), 50.0
    a_right = math.degrees(math.atan2(12.0 - cy, 30.0 - cx))
    return [
        line("l_bottom", (r, 0.0), (30.0 - r, 0.0)),
        arc("a_br", (30.0 - r, r), r, 270.0, 360.0, 1),
        line("l_right", (30.0, r), (30.0, 12.0)),
        arc("a_top", (cx, cy), big, a_right, 180.0 - a_right, 1),
        line("l_left", (0.0 + gap, 12.0), (0.0, r)),
        arc("a_tl", (r, r), r, 180.0, 270.0, -1),
    ]


class SubCoincidenceSeamAdvice(unittest.TestCase):
    def test_weld_has_no_candidate_below_the_coincidence_tolerance(self):
        eligibility = endpoint_welding.weld_eligibility(mixed_entities(gap=2.78e-7))
        self.assertEqual(eligibility["verdict"], "not_needed")
        self.assertEqual(eligibility["candidate_pairs"], 0)

    def test_coordinates_refusal_names_the_real_situation(self):
        with self.assertRaises(ValueError) as caught:
            profile_diagnostics.validate_solid_profile(
                mixed_entities(gap=2.78e-7), dimensioning="coordinates"
            )
        message = str(caught.exception)
        self.assertIn("[near_tolerance]", message)
        self.assertIn("2.780e-07 mm", message)
        self.assertIn("below the 1e-06 mm endpoint coincidence tolerance", message)
        self.assertIn("snap_endpoints=true", message)
        # The old sentence contradicted the measured gap; it must not come back.
        self.assertNotIn("structurally open", message)
        self.assertNotIn("wider than the diagnostic scale", message)

    def test_auto_dimensioning_keeps_the_near_tolerance_pair_and_is_admitted(self):
        report = profile_diagnostics.validate_solid_profile(mixed_entities(gap=2.78e-7))
        self.assertEqual(report["closed_contour_count"], 1)
        near = report["categories"]["near_tolerance"]
        self.assertEqual(near["count"], 1)
        self.assertEqual(near["items"][0]["entities"], ["a_top", "l_left"])
        self.assertTrue(math.isclose(near["items"][0]["gap_mm"], 2.78e-7, rel_tol=1e-3))

    def test_snap_endpoints_closes_the_seam_before_the_coordinates_gate(self):
        prepared = endpoint_welding.prepare_operations(
            [
                {
                    "op": "sketch",
                    "label": "s_sk",
                    "plane": "XY",
                    "dimensioning": "coordinates",
                    "snap_endpoints": True,
                    "max_endpoint_move_mm": 0.01,
                    "entities": mixed_entities(gap=2.78e-7),
                }
            ]
        )
        report = profile_diagnostics.validate_solid_profile(
            prepared[0]["entities"], dimensioning="coordinates"
        )
        self.assertEqual(report["closed_contour_count"], 1)
        self.assertEqual(report["open_contour_count"], 0)

    def test_generic_verdict_is_kept_when_no_seam_is_reported(self):
        eligibility = endpoint_welding.weld_eligibility(mixed_entities())
        self.assertEqual(eligibility["verdict"], "not_needed")
        text = profile_diagnostics._weld_verdict(
            mixed_entities(),
            tolerance=1e-4,
            report=profile_diagnostics.analyze_profile(mixed_entities()),
        )
        self.assertIn("No candidate join exists", text)


if __name__ == "__main__":
    unittest.main()
