"""Known-coordinate regressions for FEAT-101 sampled section/guide meshes."""

import unittest
from unittest.mock import patch

from creo_mechdog.loft_mesh_preflight import MAX_SEGMENT_PAIRS, measure_loft_mesh


def section(y):
    return [(-3, y, 0), (3, y, 0)]


def guide(x):
    return [(x, -1, 0), (x, 3, 0)]


def pair(section_points, guide_points, tolerance=0.01):
    return measure_loft_mesh([section_points], [guide_points], tolerance)["pairs"][0]


class LoftMeshPreflightTests(unittest.TestCase):
    def test_opposed_guides_and_requested_section_order(self):
        sections = [section(0), section(1), section(2)]
        guides = [guide(-1), list(reversed(guide(1)))]
        report = measure_loft_mesh(sections, guides, 0.01)
        self.assertEqual(report["status"], "passed")
        self.assertEqual([row["direction"] for row in report["orders"]], ["forward", "reverse"])
        self.assertEqual(report["orders"][1]["section_order"], [2, 1, 0])
        crossing = report["pairs"][2]
        self.assertEqual((crossing["section_index"], crossing["guide_index"]), (2, 0))
        self.assertEqual(crossing["section_point_mm"], [-1, 2, 0])
        self.assertEqual(crossing["minimum_distance_mm"], 0)
        self.assertAlmostEqual(crossing["section_t"], 1 / 3)
        self.assertAlmostEqual(crossing["guide_t"], 0.75)
        report = measure_loft_mesh([sections[0], sections[2], sections[1]], guides, 0.01)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["orders"][0]["direction"], "mixed")
        self.assertEqual(report["orders"][0]["section_order"], [0, 2, 1])

    def test_densification_and_duplicate_vertices_count_once(self):
        origin = (0, 0, 0)
        sampled = [(-2, 0, 0), (-0.001, 0, 0), origin, origin, (0.001, 0, 0), (2, 0, 0)]
        crossed = [(0, -1, 0), origin, (0, 1, 0)]
        result = pair(sampled, crossed)
        self.assertEqual((result["kind"], result["crossings"]), ("single", 1))
        self.assertAlmostEqual(result["section_t"], 0.5)
        self.assertAlmostEqual(result["guide_t"], 0.5)

    def test_ambiguous_tangency_and_overlap_but_unique_open_endpoints(self):
        origin = (0, 0, 0)
        for line in (
            [(-1, 1, 0), origin, (1, 1, 0)],
            [(-1, 0, 0), (1, 0, 0)],
        ):
            with self.subTest(line=line):
                result = pair(section(0), line)
                self.assertEqual(result["kind"], "ambiguous")
                self.assertIsNone(result["crossings"])
        for end in [(1, 0, 0), (1, 1, 1)]:
            with self.subTest(end=end):
                result = pair([(-1, 0, 0), origin], [origin, end])
                self.assertEqual((result["kind"], result["crossings"]), ("single", 1))
                self.assertEqual((result["section_t"], result["guide_t"]), (1, 0))

    def test_nonzero_skew_gaps_and_disjoint_near_region(self):
        for height, result_kind in ((0.01, "ambiguous"), (0.0101, "missed")):
            with self.subTest(height=height):
                result = pair(section(0), [(0, -1, height), (0, 1, height)])
                self.assertEqual(result["kind"], result_kind)
                self.assertAlmostEqual(result["minimum_distance_mm"], height)
                self.assertEqual(result["section_point_mm"], [0, 0, 0])
                self.assertEqual(result["guide_point_mm"], [0, 0, height])
        # Neighbouring guide segments touch the tolerance band in separate places.
        line = [(-1, -1, 0), (1, 1, 0), (2, 0.005, 0)]
        self.assertEqual(pair(section(0), line)["kind"], "ambiguous")

    def test_two_bends_use_the_circular_order_of_all_four_rays(self):
        origin = (0, 0, 0)
        bent_section = [(10, 0, 0), origin, (10, 3, 0)]
        for guide_end, kind, reason in (
            ((10, 5, 0), "single", None),
            ((10, 2, 0), "ambiguous", "vertex_tangency"),
            ((10, 2, 1), "ambiguous", "noncoplanar_vertex_contact"),
        ):
            bent_guide = [(10, 1, 0), origin, guide_end]
            for s in (bent_section, bent_section[::-1]):
                for g in (bent_guide, bent_guide[::-1]):
                    with self.subTest(section=s, guide=g):
                        result = pair(s, g)
                        self.assertEqual(result["kind"], kind)
                        self.assertEqual(result.get("reason"), reason)

    def test_distinct_certified_crossings_survive_an_additional_near_contact(self):
        line = [(-3, -1, 0), (-2, 1, 0), (-1, -1, 0), (0, -1, 0), (1, -1, 0), (2, -0.005, 0)]
        report = measure_loft_mesh([section(0)], [line], 0.01)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["pairs"][0]["kind"], "multi_crossing")
        self.assertEqual(report["pairs"][0]["crossings_at_least"], 2)
        self.assertIsNone(report["pairs"][0]["crossings"])
        # Retracing the same geometric point at a different guide station is also multi.
        line = [(0, -1, 0), (0, 1, 0), (1, 1, 0), (0, 1, 0), (0, -2, 0)]
        result = pair(section(0), line)
        self.assertEqual((result["kind"], result["crossings"]), ("multi_crossing", 2))

    def test_degenerate_missing_or_coincident_stations_preserve_partial_results(self):
        for unmeasured in (None, [], [(0, 0, 0)] * 3, [(0, 0, 0), (1, 0, 0), (0, 0, 0)]):
            with self.subTest(unmeasured=unmeasured):
                report = measure_loft_mesh([unmeasured, section(0)], [guide(0)], 0.01)
                self.assertEqual(report["status"], "incomplete")
                self.assertEqual([p["kind"] for p in report["pairs"]], ["unavailable", "single"])
                self.assertEqual(report["pairs"][1]["section_index"], 1)
        report = measure_loft_mesh([section(0), section(0)], [guide(0)], 0.01)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(report["orders"][0]["direction"], "unknown")
        report = measure_loft_mesh([None, section(0)], [guide(10)], 0.01)
        self.assertEqual(report["status"], "failed")

    def test_segment_budget_rejects_before_comparing_and_preserves_positions(self):
        line = [(i, 0, 0) for i in range(258)]
        with patch("creo_mechdog.loft_mesh_preflight._closest", side_effect=AssertionError):
            report = measure_loft_mesh([None, line], [line], 0.01)
        self.assertEqual(report["reason"], "segment_pair_budget_exceeded")
        self.assertEqual(report["budget"], {"segment_pairs": 257**2, "limit": MAX_SEGMENT_PAIRS})
        self.assertEqual([p["kind"] for p in report["pairs"]], ["unavailable", "unavailable"])
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(measure_loft_mesh([section(0)], [], 0.01)["reason"], "no_guides")

    def test_large_coordinates_and_small_gaps_keep_their_exact_input_values(self):
        base = 2**55
        result = pair([(base, 0, 0), (base + 2, 0, 0)], [(base + 1, -1, 0), (base + 1, 1, 0)])
        self.assertEqual(result["kind"], "single")
        self.assertEqual(result["section_t"], 0.5)
        result = pair([(base, 0, -2), (base, 0, 2)], [(base + 1, -2, 0), (base + 1, 2, 0)], 2)
        self.assertEqual(result["minimum_distance_mm"], 1)
        self.assertEqual(result["kind"], "ambiguous")

    def test_unrepresentable_segment_or_separation_reports_a_value_error(self):
        with self.assertRaisesRegex(ValueError, "finite mm range"):
            pair([(0, 0, 0), (1e308, 0, 0), (-1e308, 0, 0), (2, 0, 0)], guide(0))
        with self.assertRaisesRegex(ValueError, "finite mm range"):
            pair([(1e308, -1, 0), (1e308, 1, 0)], [(-1e308, -2, 0), (-1e308, 2, 0)])
