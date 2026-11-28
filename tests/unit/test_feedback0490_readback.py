"""0.49.0 feedback: assembly counts applicability and snapshot read-back contracts.

Covers BUG-014 (assembly part-level counts must not read as a measured zero) and
BUG-196 (surface_areas_available and the measured/refresh timestamps must agree
across the compact job and inspect_model entries).
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from creo_mechdog import bridge, model_queries  # noqa: E402


def assembly_inspection() -> dict:
    return {
        "inspection_available": True,
        "model_type": "assembly",
        "has_solid": True,
        "volume_mm3": 5162334.064,
        "total_surface_area_mm2": 905372.068,
        "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
        "bounding_box_source": "solid_surface_mesh",
        "bounding_box_status": {
            "state": "measured",
            "basis": "tessellated_solid_union",
            "query_code": 0,
        },
        "surfaces": [],
        "edges": [],
        "bodies": [],
        "components": [{"label": f"c{i}", "transform": [[1, 0, 0, 0]] * 4} for i in range(29)],
    }


def part_inspection(surfaces=None) -> dict:
    return {
        "inspection_available": True,
        "model_type": "part",
        "has_solid": True,
        "counts": {"surfaces": 2, "edges": 4},
        "total_surface_area_mm2": 200.0,
        "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
        "bounding_box_source": "solid_surface_mesh",
        "bounding_box_status": {"basis": "tessellated_solid_union", "query_code": 0},
        "surfaces": (
            [{"id": 1, "area_mm2": 100.0}, {"id": 2, "area_mm2": 100.0}]
            if surfaces is None
            else surfaces
        ),
        "edges": [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}],
        "bodies": [{"id": 1}],
    }


class AssemblyCountApplicabilityTests(unittest.TestCase):
    def test_assembly_empty_arrays_are_not_a_measured_zero(self):
        summary = model_queries.inspection_summary(assembly_inspection())
        self.assertEqual(summary["counts"]["surfaces"], None)
        self.assertEqual(summary["counts"]["edges"], None)
        self.assertEqual(summary["counts"]["bodies"], None)
        self.assertEqual(summary["counts"]["components"], 29)
        self.assertEqual(summary["counts_applicability"], "not_applicable_for_assembly")
        self.assertIsNone(summary["merged_counts"])
        self.assertIsNone(summary["body_counts"])
        self.assertEqual(summary["body_counts_reason"], "not_applicable_for_assembly")
        self.assertIsNone(summary["surface_areas_available"])
        self.assertEqual(summary["surface_areas_state"], "not_applicable")
        # Real assembly measurements stay untouched.
        self.assertTrue(summary["has_solid"])
        self.assertEqual(summary["total_surface_area_mm2"], 905372.068)

    def test_part_with_no_surfaces_keeps_the_measured_zero(self):
        inspection = part_inspection(surfaces=[])
        inspection["counts"] = {"surfaces": 0, "edges": 0}
        inspection["edges"] = []
        inspection["total_surface_area_mm2"] = 0.0
        summary = model_queries.inspection_summary(inspection)
        self.assertEqual(summary["counts"]["surfaces"], 0)
        self.assertEqual(summary["counts"]["edges"], 0)
        self.assertEqual(summary["counts"]["bodies"], 1)
        self.assertNotIn("counts_applicability", summary)
        self.assertTrue(summary["surface_areas_available"])
        self.assertEqual(summary["surface_areas_state"], "complete")

    def test_stored_assembly_summary_is_normalized_on_read(self):
        stored = {
            "model_id": "7" * 32,
            "model_name": "assem2",
            "model_type": "assembly",
            "status": "ready",
            "revision": 4,
            "part_file": "D:/tmp/assem2.asm.4",
            "part_sha256": "a" * 64,
            "inspection_summary": {
                "inspection_available": True,
                "model_type": "assembly",
                "has_solid": True,
                "counts": {"surfaces": 0, "edges": 0, "bodies": 0, "components": 29},
                "total_surface_area_mm2": 905372.068,
                "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
                "bounding_box_source": "solid_surface_mesh",
                "merged_counts": {"surfaces": 0, "edges": 0},
            },
        }
        summary = model_queries.model_summary(stored)
        counts = summary["inspection"]["counts"]
        self.assertIsNone(counts["surfaces"])
        self.assertIsNone(counts["edges"])
        self.assertIsNone(counts["bodies"])
        self.assertEqual(counts["components"], 29)
        self.assertIsNone(summary["inspection"]["merged_counts"])
        self.assertEqual(
            summary["inspection"]["counts_applicability"], "not_applicable_for_assembly"
        )
        self.assertNotIn("stale_fields", summary["snapshot"])


class SurfaceAreaVerdictTests(unittest.TestCase):
    def test_inline_surfaces_report_complete_partial_and_unknown(self):
        complete = model_queries.inspection_summary(part_inspection())
        self.assertTrue(complete["surface_areas_available"])
        self.assertEqual(complete["surface_areas_state"], "complete")

        partial = model_queries.inspection_summary(
            part_inspection(surfaces=[{"id": 1, "area_mm2": 100.0}, {"id": 2}])
        )
        self.assertFalse(partial["surface_areas_available"])
        self.assertEqual(partial["surface_areas_state"], "partial")

        legacy = model_queries.inspection_summary(
            {"inspection_available": True, "model_type": "part", "counts": {"surfaces": 2}}
        )
        self.assertIsNone(legacy["surface_areas_available"])
        self.assertEqual(legacy["surface_areas_state"], "unknown")

    def test_compact_job_uses_the_same_verdict_for_inline_inspection(self):
        manifest = {
            "job_id": "j" * 32,
            "kind": "generic",
            "model_id": "m" * 32,
            "status": "succeeded",
            "result": {"success": True, "inspection": part_inspection()},
        }
        compact = bridge.compact_job(manifest)
        self.assertTrue(compact["result"]["inspection"]["surface_areas_available"])
        self.assertEqual(compact["result"]["inspection"]["surface_areas_state"], "complete")

    def test_compact_job_normalizes_a_stored_summary_missing_the_flag(self):
        manifest = {
            "job_id": "j" * 32,
            "kind": "generic",
            "model_id": "m" * 32,
            "status": "succeeded",
            "result": {
                "success": True,
                "inspection_summary": {
                    "inspection_available": True,
                    "model_type": "part",
                    "counts": {"surfaces": 16, "edges": 46},
                    "total_surface_area_mm2": 20535.512,
                },
                "inspection_ref": {"file": "D:/tmp/ins.json", "sha256": "a" * 64, "bytes": 10},
            },
        }
        compact = bridge.compact_job(manifest)
        stored = compact["result"]["inspection_summary"]
        self.assertIn("surface_areas_available", stored)
        self.assertIsNone(stored["surface_areas_available"])
        self.assertEqual(stored["surface_areas_state"], "unknown")
        # The normalized summary is also the fallback inspection block.
        self.assertIsNone(compact["result"]["inspection"]["surface_areas_available"])

    def test_compact_job_assembly_summary_is_not_a_false_zero(self):
        manifest = {
            "job_id": "j" * 32,
            "kind": "generic",
            "model_id": "m" * 32,
            "status": "succeeded",
            "result": {"success": True, "inspection": assembly_inspection()},
        }
        compact = bridge.compact_job(manifest)
        inspection = compact["result"]["inspection"]
        self.assertIsNone(inspection["counts"]["surfaces"])
        self.assertIsNone(inspection["counts"]["edges"])
        self.assertIsNone(inspection["counts"]["bodies"])
        self.assertEqual(inspection["counts"]["components"], 29)


class SnapshotFreshnessContractTests(unittest.TestCase):
    def _record(self, **overrides):
        record = {
            "model_id": "a" * 32,
            "model_name": "p01_piston",
            "model_type": "part",
            "status": "ready",
            "revision": 5,
            "updated_at": "2026-11-23T15:29:07Z",
            "part_file": "D:/tmp/p01.prt.5",
            "part_sha256": "b" * 64,
            "inspection_ref": {"file": "D:/tmp/p01-ins.json", "sha256": "c" * 64, "bytes": 10},
            "inspection_summary": {
                "inspection_available": True,
                "model_type": "part",
                "has_solid": True,
                "counts": {"surfaces": 2, "edges": 4},
                "total_surface_area_mm2": 200.0,
                "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
                "bounding_box_source": "solid_surface_mesh",
                "merged_counts": {"surfaces": 2, "edges": 4},
                "surface_areas_available": True,
                "surface_areas_state": "complete",
            },
        }
        record.update(overrides)
        return record

    def test_saved_snapshot_reports_its_measurement_time(self):
        snapshot = model_queries.model_summary(self._record())["snapshot"]
        self.assertEqual(snapshot["source"], "saved_verified")
        self.assertEqual(snapshot["at"], "2026-11-23T15:29:07Z")
        self.assertEqual(snapshot["saved_at"], "2026-11-23T15:29:07Z")
        self.assertEqual(snapshot["measured_at"], "2026-11-23T15:29:07Z")
        self.assertEqual(snapshot["measured_at_source"], "save")
        self.assertNotIn("refreshed_at", snapshot)

    def test_read_only_backfill_keeps_at_and_reports_measured_at(self):
        snapshot = model_queries.model_summary(
            self._record(
                snapshot_source="refresh_verified",
                snapshot_refreshed_at="2026-11-28T10:49:46Z",
            )
        )["snapshot"]
        self.assertEqual(snapshot["source"], "refresh_verified")
        # The file/revision timestamp is preserved; freshness comes from measured_at.
        self.assertEqual(snapshot["at"], "2026-11-23T15:29:07Z")
        self.assertEqual(snapshot["saved_at"], "2026-11-23T15:29:07Z")
        self.assertEqual(snapshot["measured_at"], "2026-11-28T10:49:46Z")
        self.assertEqual(snapshot["measured_at_source"], "refresh")
        self.assertEqual(snapshot["refreshed_at"], "2026-11-28T10:49:46Z")


if __name__ == "__main__":
    unittest.main()
