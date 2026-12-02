"""Offline FEAT-086 endpoint topology, route boundaries and command line."""

import io
import itertools
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from creo_mechdog.loft_chain_preflight import example, main, preflight


def chain_plan(segments):
    plan = example()
    plan["geometry"] = [
        {"curve_id": i, "endpoints_mm": [list(a), list(b)]} for i, (a, b) in enumerate(segments)
    ] + [plan["geometry"][-1]]
    plan["sections"][0]["ids"] = list(range(len(segments)))
    return plan


def issues(report):
    return [finding["issue"] for finding in report["findings"]]


class LoftChainPreflightTests(unittest.TestCase):
    def test_reverse_and_edge_with_same_id(self):
        result = preflight(example())
        self.assertTrue(result["passed"])
        self.assertFalse(result["live_verified"])
        curve, edge = result["sections"]
        self.assertEqual(curve["input_form_routes"], [])
        self.assertEqual(edge["input_form_routes"], ["element_tree"])
        self.assertEqual([m["reversed"] for m in curve["members"]], [False, True])
        self.assertEqual(curve["junction_gaps_mm"], [0])
        self.assertEqual(curve["endpoint_relation"], "open")

    def test_closed_rectangle_and_split_polyline_all_member_directions(self):
        corners = [[0, 0, 0], [5, 0, 0], [5, 3, 0], [0, 3, 0]]
        sides = list(zip(corners, corners[1:] + corners[:1]))
        for flips in itertools.product((False, True), repeat=4):
            segments = [pair[::-1] if reverse else pair for pair, reverse in zip(sides, flips)]
            with self.subTest(flips=flips):
                report = preflight(chain_plan(segments))
                self.assertTrue(report["passed"])
                section = report["sections"][0]
                self.assertEqual(section["endpoint_relation"], "closed")
                self.assertEqual([m["reversed"] for m in section["members"]], list(flips))
                self.assertEqual(section["end_gap_mm"], 0)

    def test_line_and_spline_guide_and_nearest_edge_receipt(self):
        plan = example()
        plan["guides"] = [plan["sections"].pop(0), {"kind": "curve", "id": 11}]
        plan["sections"].insert(0, {"kind": "edge", "id": 44})
        plan["geometry"].extend(
            [
                {"curve_id": 11, "endpoints_mm": [[1, 0, 0], [1, 0, 1]]},
                {
                    "edge_id": 44,
                    "edge_type": "line",
                    "endpoints": [
                        {"parameter": 0, "point_mm": [0, 0, 0], "distance_mm": 7.1},
                        {"parameter": 1, "point_mm": [0, 0, 1], "distance_mm": 6.4},
                    ],
                },
            ]
        )
        plan["geometry"][0]["curve_type"] = "line"
        plan["geometry"][1]["curve_type"] = "spline"
        result = preflight(plan)
        self.assertTrue(result["passed"])
        self.assertEqual(result["measured_positions"], 4)
        self.assertEqual(result["guides"][0]["members"][1]["reversed"], True)
        self.assertEqual(result["guides"][1]["input_form_routes"], ["element_tree"])
        self.assertIn("curve_interior_and_section_guide_intersections", result["unchecked"])

    def test_open_or_closed_classification_uses_inclusive_mm_tolerance(self):
        for shift, ok in [(0.1249, True), (0.125, True), (0.1251, False)]:
            plan = chain_plan([([0, 0, 0], [3, 0, 0]), ([3 + shift, 0, 0], [5, 0, 0])])
            plan["tolerance_mm"] = 0.125
            with self.subTest(shift=shift):
                result = preflight(plan)
                self.assertEqual(result["passed"], ok)
                if ok:
                    self.assertAlmostEqual(result["sections"][0]["junction_gaps_mm"][0], shift)
                else:
                    self.assertAlmostEqual(result["findings"][0]["nearest_end_gap_mm"], shift)

    def test_branch_does_not_silently_choose_and_out_of_order_does_not_reorder(self):
        a, b, c, d = ([i, 0, 0] for i in range(4))
        cases = [
            ([(a, b), (c, b), (b, d)], "branch_or_ambiguous_match"),
            ([(a, b), (c, d), (b, c)], "ordered_members_disconnected"),
            ([(a, a), (a, b)], "member_endpoints_coincident"),
        ]
        for segments, issue in cases:
            with self.subTest(issue=issue):
                report = preflight(chain_plan(segments))
                self.assertFalse(report["passed"])
                self.assertEqual(issues(report), [issue])
                self.assertEqual(report["findings"][0]["position"], "sections[0]")

    def test_two_member_loop_allows_distinct_curves_with_same_endpoints(self):
        report = preflight(chain_plan([([0, 0, 0], [2, 0, 0]), ([0, 0, 0], [2, 0, 0])]))
        section = report["sections"][0]
        self.assertTrue(report["passed"])
        self.assertEqual(section["endpoint_relation"], "closed")
        self.assertEqual([m["reversed"] for m in section["members"]], [False, True])
        self.assertFalse(report["live_verified"])

    def test_snapshot_mixed_revision_or_model_and_ids_are_rejected(self):
        for changes in (
            {"model_id": "other"},
            {"revision": 2},
            {"revision": True},
            {"edge_id": 3},
            {"curve_id": 2147483648},
            {"curve_id": True},
        ):
            with self.subTest(changes=changes):
                plan = example()
                plan["geometry"][0].update(changes)
                with self.assertRaisesRegex(ValueError, r"geometry\[0\]"):
                    preflight(plan)
        plan = example()
        plan["geometry"].append(plan["geometry"][0])
        with self.assertRaisesRegex(ValueError, "duplicates curve 0"):
            preflight(plan)

    def test_missing_ref_reused_member_and_malformed_id(self):
        plan = example()
        plan["sections"][1] = {"kind": "curve", "id": 1}
        self.assertIn("repeated_member", issues(preflight(plan)))
        plan["sections"][0]["ids"] = [0, 0]
        self.assertIn("repeated_member", issues(preflight(plan)))
        plan["sections"][0]["ids"] = [0, 55]
        result = preflight(plan)
        self.assertIn("missing_snapshot_member", issues(result))
        plan["sections"][0]["ids"] = [0, True]
        with self.assertRaises(ValueError):
            preflight(plan)

    def test_typed_snapshot_rows_and_limits(self):
        from creo_mechdog.loft_chain_preflight import MAX_CHAIN_MEMBERS, MAX_SNAPSHOT_RECORDS

        plan = example()
        row = plan["geometry"][0]
        row["kind"], row["id"] = "curve", row.pop("curve_id")
        self.assertTrue(preflight(plan)["passed"])
        row["edge_id"] = 0
        with self.assertRaisesRegex(ValueError, "conflicting"):
            preflight(plan)
        plan = example()
        plan["geometry"] = [plan["geometry"][0]] * (MAX_SNAPSHOT_RECORDS + 1)
        with self.assertRaisesRegex(ValueError, "geometry"):
            preflight(plan)
        plan = example()
        plan["sections"][0]["ids"] = list(range(MAX_CHAIN_MEMBERS + 1))
        with self.assertRaisesRegex(ValueError, "sections"):
            preflight(plan)

    def test_sketch_assertion_never_supplies_measured_endpoints(self):
        plan = example()
        plan["sections"][1] = {"label": "end", "open_confirmed": True}
        result = preflight(plan)
        self.assertEqual(result["measured_positions"], 1)
        self.assertEqual(result["total_positions"], 2)
        self.assertEqual(result["status"], "incomplete")
        self.assertFalse(result["passed"])
        self.assertEqual(result["sections"][1]["endpoint_relation"], "unmeasured")
        plan["sections"][0] = {"label": "begin", "open_confirmed": True}
        self.assertIn("no_endpoint_evidence", issues(preflight(plan)))
        plan["sections"][0]["open_confirmed"] = False
        self.assertIn("sketch_open_unconfirmed", issues(preflight(plan)))

    def test_existing_sketch_and_convergence_references_report_missing_coverage(self):
        for reference in (
            "sk_end",
            7,
            "7",
            {"kind": "point", "id": 12},
            {"kind": "datum_point_feature", "label": "tip"},
        ):
            plan = example()
            plan["sections"][-1] = reference
            with self.subTest(reference=reference):
                result = preflight(plan)
                self.assertEqual(result["status"], "incomplete")
                self.assertEqual(result["measured_positions"], 1)
                self.assertEqual(result["sections"][-1]["endpoint_relation"], "unmeasured")
        plan["sections"] = [7, "7"]
        self.assertIn("repeated_member", issues(preflight(plan)))

    def test_points_only_at_one_convergence_end(self):
        plan = example()
        point = {"kind": "point", "id": 2}
        plan["sections"].insert(1, point)
        self.assertIn("invalid_convergence_point", issues(preflight(plan)))
        plan["sections"] = [point, {"kind": "datum_point_feature", "label": "tip"}]
        self.assertIn("invalid_convergence_point", issues(preflight(plan)))
        plan = example()
        plan["guides"] = [point, "guide_end"]
        self.assertIn("invalid_convergence_point", issues(preflight(plan)))

    def test_missing_and_nonfinite_endpoints_or_invalid_tolerance(self):
        for invalid in (
            None,
            [[0, 0, 0]],
            [[True, 0, 0], [1, 1, 1]],
            [[float("nan"), 0, 0], [1, 1, 1]],
        ):
            plan = example()
            plan["geometry"][0]["endpoints_mm"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                preflight(plan)
        for bad in (0, -1, True, "0.01", float("inf")):
            plan = example()
            plan["tolerance_mm"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                preflight(plan)

    def test_cli_example_file_stdin_and_failures(self):
        def command(*args, stdin=""):
            output = io.StringIO()
            with (
                patch.object(sys, "argv", ["preflight", *args]),
                patch.object(sys, "stdin", io.StringIO(stdin)),
                redirect_stdout(output),
            ):
                code = main()
            return code, json.loads(output.getvalue())

        code, payload = command("--example")
        self.assertEqual(code, 0)
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            source.write_text(json.dumps(payload), encoding="utf-8-sig")
            self.assertEqual(command(str(source))[1], command("-", stdin=json.dumps(payload))[1])
        payload["sections"][0]["ids"] = [0, 44]
        code, report = command("-", stdin=json.dumps(payload))
        self.assertEqual(code, 1)
        self.assertIn("missing_snapshot_member", issues(report))
        code, report = command("-", stdin="{}")
        self.assertEqual(code, 1)
        self.assertEqual(report["issue"], "invalid_input")
