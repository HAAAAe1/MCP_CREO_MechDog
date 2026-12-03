"""Whole-seam sampled G1 on current and historical bilateral receipts."""

import json
import subprocess
import sys
import unittest

from creo_mechdog.operation_results import surface_quality_readout
from creo_mechdog.seam_g1 import assess_seam


def seam():
    ids = [10, 20]
    return {
        "edge_ids": ids,
        "state": "joined",
        "samples_per_edge": 5,
        "samples_total": 10,
        "evaluated_samples": 10,
        "paired_samples": 10,
        "angle_samples": 10,
        "angle_failures": 0,
        "status": dict.fromkeys(
            ("available", "scale_to_mm_known", "gap_available", "angle_available"), True
        ),
        "max_gap_mm": 0.01,
        "tolerance_mm": 0.01,
        "gap_search_mm": 1,
        "max_normal_angle_deg": 0.5,
        "angle_tolerance_deg": 0.5,
        "coverage": [
            {
                "edge_id": i,
                "paired_samples": 5,
                "evaluated_samples": 5,
                "edge_length_mm": 10,
                "coverage_ratio": 0.9998,
                "ranges": [{"t_start": 0, "t_end": 1, "samples": 5, "length_mm": 9.998}],
            }
            for i in ids
        ],
        "samples": [
            {"edge_id": i, "t_self": t / 4, "paired": True, "gap_mm": 0.01, "angle_deg": 0.5}
            for i in ids
            for t in range(5)
        ],
    }


class SampledSeamTests(unittest.TestCase):
    def test_inclusive_thresholds_curved_edges_and_compact_replay(self):
        s = seam()
        for include in (False, True):
            public = surface_quality_readout({"seam": s}, include)
            self.assertEqual(public["seam"]["sampled_g1"]["status"], "passed")
            self.assertEqual(assess_seam(public["seam"])["status"], "passed")

    def test_missing_endpoint_located_and_fold_failure_takes_precedence(self):
        s = seam()
        s.update(angle_samples=9, angle_failures=1)
        s["samples"][-1]["angle_deg"] = None
        r = assess_seam(s)
        self.assertEqual(r["status"], "incomplete")
        self.assertEqual(r["first_unmeasured_by_edge"], {"20": 1.0})
        for key, field, value, reason in (
            ("angle_deg", "max_normal_angle_deg", 179.9, "angle_exceeds_tolerance"),
            ("gap_mm", "max_gap_mm", 0.02, "gap_exceeds_tolerance"),
        ):
            with self.subTest(reason=reason):
                snapshot = {
                    **s,
                    field: value,
                    "samples": [{**s["samples"][0], key: value}, *s["samples"][1:]],
                }
                result = assess_seam(snapshot)
                self.assertEqual(result["status"], "failed")
                self.assertIn(reason, result["reasons"])

    def test_partial_overlap_vs_failed_evaluation(self):
        s = seam()
        s.pop("samples")
        s.update(paired_samples=8, angle_samples=8)
        side = s["coverage"][1]
        side.update(paired_samples=3, ranges=[{"t_start": 0, "t_end": 0.5, "samples": 3}])
        self.assertIn("unpaired_evaluated_stations", assess_seam(s)["reasons"])
        self.assertEqual(assess_seam(s)["status"], "failed")
        side["evaluated_samples"] = 3
        s["evaluated_samples"] = 8
        self.assertEqual(assess_seam(s)["status"], "incomplete")

    def test_missing_legacy_fields_and_contradictory_or_duplicate_evidence(self):
        self.assertEqual(assess_seam({"state": "joined"})["status"], "incomplete")
        for mutate in (
            lambda s: s["status"].update(scale_to_mm_known=False),
            lambda s: s.update(angle_samples=True),
            lambda s: s.update(max_normal_angle_deg=float("nan")),
            lambda s: s["coverage"][0].update(edge_id=20),
            lambda s: s["coverage"][0].update(edge_length_mm=0),
            lambda s: s["coverage"][0]["ranges"][0].update(t_end=0.75),
            lambda s: s["samples"][-1].update(t_self=0.5),
            lambda s: s["samples"][-1].update(angle_deg=30),
        ):
            s = seam()
            mutate(s)
            self.assertNotEqual(assess_seam(s)["status"], "passed")

    def test_cli_native_public_and_ambiguous_receipts(self):
        rec = {"op": "surface_quality_inspect", "seam": seam()}
        for data, code, status in (
            (rec, 0, "passed"),
            ({"operations": [rec]}, 0, "passed"),
            ({"seam": {}}, 1, "incomplete"),
            ({"operations": [rec, rec]}, 2, "invalid_input"),
        ):
            proc = subprocess.run(
                [sys.executable, "-m", "creo_mechdog.seam_g1", "-"],
                input=json.dumps(data),
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(proc.returncode, code, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["status"], status)
