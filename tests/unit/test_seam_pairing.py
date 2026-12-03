"""FEAT-101 geometric seam correspondence, independently known cubic specimens."""

import json
import math
import unittest

from creo_mechdog.seam_g2 import analyze_snapshot
from creo_mechdog.seam_pairing import _project
from tests.unit.test_seam_g2 import EXAMPLE


def strips(left=(0, 1, 2, 3), right=(0, 1, 2, 3), curved=False):
    data = json.loads(EXAMPLE.read_text())
    for side, abscissas in zip(data["patches"], (left, right)):
        for row, x in zip(side["control_points_mm"], abscissas):
            for pt in row:
                pt[0] = x
                if not curved:
                    pt[2] = 0
    return data


class SeamPairingTests(unittest.TestCase):
    def test_speed_and_direction_changes_on_either_side(self):
        for left, right in (
            ((0, 1, 2, 3), (0, 0.3, 2.7, 3)),
            ((0, 0.7, 2.8, 3), (3, 2.7, 0.3, 0)),
            ((3, 1.8, 0.2, 0), (0, 0.4, 2.5, 3)),
            ((3, 3, 0, 0), (3, 2, 0.2, 0)),
            ((0, 3, 0, 3), (3, 0, 3, 0)),
        ):
            for curved, tol, status in (
                (False, 0.001, "passed"),
                (True, 0.001, "failed"),
                (True, 0.05, "passed"),
            ):
                with self.subTest(left=left, right=right, curved=curved, tol=tol):
                    r = analyze_snapshot(strips(left, right, curved), tol)
                    self.assertEqual(
                        (r["g1_status"], r["status"], r["measured_stations"]),
                        ("passed", status, 17),
                        r,
                    )
                    self.assertAlmostEqual(r["max_jump_per_mm"], 0.05 if curved else 0)
                    self.assertEqual(r["worst_station"]["point_mm"], [0, 0, 0])
                    self.assertLess(r["pairing"]["max_sample_gap_mm"], 1e-12)
                    self.assertEqual(
                        r["pairing"]["direction"], "forward" if left[0] == right[0] else "reverse"
                    )

    def test_geometric_hotspot_independent_of_first_patch_speed(self):
        for left in ((0, 1, 2, 3), (0, 0.1, 1.4, 3), (3, 1.4, 0.1, 0)):
            d = strips(left=left, curved=True)
            for row, scale in zip(d["patches"][1]["control_points_mm"], (0, 4 / 3, 4 / 3, 0)):
                for p in row:
                    p[2] *= scale
            r = analyze_snapshot(d, 0.001)
            self.assertAlmostEqual(r["worst_station"]["point_mm"][0], 1.5)
            self.assertAlmostEqual(r["worst_station"]["t_other"], 0.5)
            self.assertAlmostEqual(r["max_jump_per_mm"], 0.05)

    def test_warped_3d_boundary_and_transposed_uv(self):
        d = strips()
        for side in d["patches"]:
            for row, shift in zip(side["control_points_mm"], (0, 0.625, -1.125, 0.4)):
                for p in row:
                    p[2] += shift
        b = d["patches"][1]
        b["control_points_mm"] = list(map(list, zip(*reversed(b["control_points_mm"]))))
        b["boundary"] = "u0"
        for flip in (False, True):
            b["reverse"] = flip
            r = analyze_snapshot(d, 0.001)
            self.assertEqual(r["status"], "passed", r)
            self.assertAlmostEqual(r["max_jump_per_mm"], 0)

    def test_interior_gap_partial_overlap_and_ambiguous_retracing(self):
        d = strips()
        for row, dy in zip(d["patches"][1]["control_points_mm"], (0, 0.5, 0.5, 0)):
            for p in row:
                p[1] += dy
        r = analyze_snapshot(d, 0.001)
        self.assertEqual(r["status"], "failed")
        self.assertGreater(r["pairing"]["max_sample_gap_mm"], 0.37)
        self.assertEqual(r["pairing"]["endpoint_gap_mm"], 0)
        r = analyze_snapshot(strips(right=(0, 1, 2, 4)), 0.001)
        self.assertEqual(r["status"], "failed")
        self.assertEqual(r["pairing"]["worst_gap"]["patch_index"], 1)
        self.assertAlmostEqual(r["pairing"]["max_sample_gap_mm"], 1)
        r = analyze_snapshot(strips(right=(0, 4, -1, 3)), 0.001)
        self.assertEqual(r["status"], "incomplete")
        self.assertIn("ambiguous_projection", r["pairing"]["issues"])

    def test_quintic_projection_finds_both_symmetric_minima_and_unique_endpoint(self):
        # Parabola x=2t-1, y=x². From (0,1) the two nearest x values are ±sqrt(1/2).
        edge = [(-1.0, 1.0, 0.0), (-1 / 3, -1 / 3, 0.0), (1 / 3, -1 / 3, 0.0), (1.0, 1.0, 0.0)]
        t, gap, ambiguous = _project((0.0, 1.0, 0.0), edge, 0.9)
        self.assertTrue(ambiguous)
        self.assertAlmostEqual(abs(2 * t - 1), math.sqrt(0.5))
        self.assertAlmostEqual(gap, math.sqrt(0.75))
        self.assertEqual(_project((-2.0, 1.0, 0.0), edge, 1.01), (0.0, 1.0, False))
