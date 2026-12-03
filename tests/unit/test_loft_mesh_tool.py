"""FEAT-101 guide mesh reports through the standalone JSON CLI."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "examples" / "loft_preflight"


class LoftMeshCliTests(unittest.TestCase):
    def run_cli(self, source, expected_code, *, plan=None):
        proc = subprocess.run(
            [sys.executable, "-m", "creo_mechdog.loft_chain_preflight", str(source)],
            cwd=ROOT,
            input=json.dumps(plan) if plan is not None else None,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        self.assertEqual(proc.returncode, expected_code, proc.stderr or proc.stdout)
        report = json.loads(proc.stdout)
        self.assertIs(report.get("live_verified"), False, report)
        return report

    def test_cover_examples_locate_the_missed_section(self):
        for case, status, code in (("cover_pass", "passed", 0), ("cover_missed", "failed", 1)):
            with self.subTest(case=case):
                report = self.run_cli(FIXTURES / f"{case}.json", code)
                mesh = report["guide_mesh"]
                self.assertEqual(report["status"], status)
                self.assertEqual(mesh["status"], status)
                self.assertEqual(report["passed"], code == 0)
                pairs = {(p["section_index"], p["guide_index"]): p for p in mesh["pairs"]}
                self.assertEqual(len(mesh["pairs"]), 4)
                self.assertEqual(set(pairs), {(0, 0), (0, 1), (1, 0), (1, 1)})
                for position, pair in pairs.items():
                    if case == "cover_missed" and position == (1, 1):
                        self.assertEqual(pair["kind"], "missed")
                        self.assertAlmostEqual(pair["minimum_distance_mm"], 0.837, places=2)
                    else:
                        self.assertEqual(pair["kind"], "single")
                        self.assertAlmostEqual(pair["minimum_distance_mm"], 0)

    def test_missing_polyline_and_default_endpoint_only_mode(self):
        plan = json.loads((FIXTURES / "cover_pass.json").read_text(encoding="utf-8"))
        del plan["geometry"][0]["polyline_mm"]
        checked = self.run_cli("-", 1, plan=plan)
        self.assertEqual(checked["guide_mesh"]["status"], "incomplete")
        self.assertEqual(checked["status"], "incomplete")
        self.assertFalse(checked["passed"])

        plan = json.loads((FIXTURES / "cover_missed.json").read_text(encoding="utf-8"))
        del plan["check_guide_intersections"]
        checked = self.run_cli("-", 0, plan=plan)
        self.assertEqual(checked["status"], "passed")
        self.assertNotIn("guide_mesh", checked)
