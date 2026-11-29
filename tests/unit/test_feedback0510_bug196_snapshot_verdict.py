"""v0.51.0 review P1-2 / BUG-196 regression.

Two distinct omissions survived the 0.49.0 closeout:

* `creo_get_job(detail="compact", sections=["inspection_summary"])` published
  no block at all when the result only inlined `inspection`, and let a flagless
  legacy summary override complete inline per-surface data with `unknown`.
* `snapshot` on a model carrying only `updated_at` (no verified inspection,
  no saved file) still claimed `measured_at == updated_at` and
  `measured_at_source == "save"` while `source == "unavailable"`.

Both the job entry and the model entry must reach the same three-state verdict,
and the backfill path must keep revision / file / SHA256 untouched.
"""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from creo_mechdog import bridge, model_queries  # noqa: E402


def full_part_inspection(areas) -> dict:
    return {
        "inspection_available": True,
        "model_type": "part",
        "has_solid": True,
        "counts": {"surfaces": len(areas), "edges": 4},
        "total_surface_area_mm2": 200.0,
        "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
        "bounding_box_source": "solid_surface_mesh",
        "surfaces": [{"id": i, "area_mm2": a} for i, a in enumerate(areas)],
        "edges": [{"id": 1}],
        "bodies": [{"id": 1}],
    }


def legacy_summary() -> dict:
    """Old summary: no per-surface flag, no usable per-surface detail."""
    return {
        "inspection_available": True,
        "model_type": "part",
        "has_solid": True,
        "counts": {"surfaces": 6, "edges": 4},
        "total_surface_area_mm2": 20535.512,
        "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
        "bounding_box_source": "solid_surface_mesh",
    }


def job(result: dict) -> dict:
    return {
        "job_id": "j" * 32,
        "kind": "generic",
        "model_id": "m" * 32,
        "status": "succeeded",
        "created_at": "2026-11-20T09:00:00Z",
        "result": {"success": True, **result},
    }


def job_verdict(result: dict) -> dict:
    compact = bridge.compact_job(job(result), sections=["inspection_summary"])
    block = (compact.get("result") or {}).get("inspection_summary", "MISSING")
    assert isinstance(block, dict), f"inspection_summary block missing: {compact['result']}"
    return {
        "surface_areas_available": block.get("surface_areas_available", "MISSING"),
        "surface_areas_state": block.get("surface_areas_state", "MISSING"),
        "sections_applied": compact.get("sections_applied"),
    }


def model_verdict(inspection, stored) -> dict:
    model = {
        "model_id": "n" * 32,
        "model_name": "same_snapshot",
        "model_type": "part",
        "status": "ready",
        "revision": 2,
        "created_at": "2026-11-20T09:00:00Z",
        "updated_at": "2026-11-20T10:00:00Z",
        "part_file": "D:/tmp/same_snapshot.prt.2",
        "part_sha256": "e" * 64,
    }
    if inspection is not None:
        model["inspection"] = inspection
    if stored is not None:
        model["inspection_summary"] = stored
    summary = model_queries.model_summary(model)["inspection"]
    return {
        "surface_areas_available": summary.get("surface_areas_available", "MISSING"),
        "surface_areas_state": summary.get("surface_areas_state", "MISSING"),
    }


class ExplicitSummarySectionTests(unittest.TestCase):
    def test_inline_only_job_publishes_a_readable_summary(self):
        verdict = job_verdict({"inspection": full_part_inspection([100.0] * 6)})
        self.assertTrue(verdict["surface_areas_available"])
        self.assertEqual(verdict["surface_areas_state"], "complete")
        self.assertIn("inspection_summary", verdict["sections_applied"])

    def test_legacy_summary_only_answers_unknown(self):
        verdict = job_verdict({"inspection_summary": legacy_summary()})
        self.assertIsNone(verdict["surface_areas_available"])
        self.assertEqual(verdict["surface_areas_state"], "unknown")

    def test_complete_inline_data_wins_over_a_flagless_legacy_summary(self):
        verdict = job_verdict(
            {
                "inspection": full_part_inspection([100.0] * 6),
                "inspection_summary": legacy_summary(),
            }
        )
        self.assertTrue(verdict["surface_areas_available"])
        self.assertEqual(verdict["surface_areas_state"], "complete")

    def test_one_missing_area_is_partial_not_unknown(self):
        verdict = job_verdict({"inspection": full_part_inspection([100.0] * 5 + [None])})
        self.assertFalse(verdict["surface_areas_available"])
        self.assertEqual(verdict["surface_areas_state"], "partial")

    def test_job_and_model_entries_agree_for_all_storage_shapes(self):
        complete = full_part_inspection([100.0] * 6)
        partial = full_part_inspection([100.0] * 5 + [None])
        cases = (
            ("inline_only", {"inspection": complete}, complete, None),
            (
                "inline_plus_legacy",
                {"inspection": complete, "inspection_summary": legacy_summary()},
                complete,
                legacy_summary(),
            ),
            ("partial", {"inspection": partial}, partial, None),
        )
        for label, result, inspection, stored in cases:
            with self.subTest(case=label):
                from_job = job_verdict(result)
                from_model = model_verdict(inspection, stored)
                for field in ("surface_areas_available", "surface_areas_state"):
                    self.assertEqual(from_job[field], from_model[field], field)


class SnapshotTimeSemanticsTests(unittest.TestCase):
    def test_no_verified_snapshot_never_invents_a_measurement_time(self):
        model = {
            "model_id": "f" * 32,
            "model_name": "no_verified_snapshot",
            "model_type": "part",
            "status": "ready",
            "revision": 2,
            "created_at": "2026-11-20T09:00:00Z",
            "updated_at": "2026-11-20T10:00:00Z",
        }
        before = copy.deepcopy(model)
        snapshot = model_queries.model_summary(copy.deepcopy(model))["snapshot"]
        self.assertEqual(snapshot["source"], "unavailable")
        self.assertIsNone(snapshot["measured_at"])
        self.assertEqual(snapshot["measured_at_source"], "unavailable")
        self.assertEqual(before, model, "read must not rewrite the persisted model")

    def test_saved_snapshot_reports_save_as_measurement_source(self):
        model = {
            "model_id": "f" * 32,
            "model_name": "saved_snapshot",
            "model_type": "part",
            "status": "ready",
            "revision": 2,
            "created_at": "2026-11-20T09:00:00Z",
            "updated_at": "2026-11-20T10:00:00Z",
            "part_file": "D:/tmp/saved.prt.2",
            "part_sha256": "1" * 64,
            "inspection": full_part_inspection([100.0, 100.0]),
        }
        snapshot = model_queries.model_summary(copy.deepcopy(model))["snapshot"]
        self.assertEqual(snapshot["source"], "saved_verified")
        self.assertEqual(snapshot["measured_at"], "2026-11-20T10:00:00Z")
        self.assertEqual(snapshot["measured_at_source"], "save")

    def test_read_only_backfill_keeps_revision_file_and_sha256(self):
        model = {
            "model_id": "f" * 32,
            "model_name": "refreshed_snapshot",
            "model_type": "part",
            "status": "ready",
            "revision": 2,
            "created_at": "2026-11-20T09:00:00Z",
            "updated_at": "2026-11-20T10:00:00Z",
            "part_file": "D:/tmp/saved.prt.2",
            "part_sha256": "1" * 64,
            "inspection": full_part_inspection([100.0, 100.0]),
            "snapshot_source": "refresh_verified",
            "snapshot_refreshed_at": "2026-11-28T15:35:29Z",
        }
        before = copy.deepcopy(model)
        snapshot = model_queries.model_summary(copy.deepcopy(model))["snapshot"]
        self.assertEqual(snapshot["source"], "refresh_verified")
        self.assertEqual(snapshot["measured_at"], "2026-11-28T15:35:29Z")
        self.assertEqual(snapshot["measured_at_source"], "refresh")
        self.assertEqual(snapshot["at"], "2026-11-20T10:00:00Z")
        self.assertEqual(before, model)
        self.assertEqual(before["revision"], model["revision"])
        self.assertEqual(before["part_file"], model["part_file"])
        self.assertEqual(before["part_sha256"], model["part_sha256"])


class CompactShapeContractTests(unittest.TestCase):
    """BUG-196 follow-up: the fix must not widen the default compact payload.

    Always publishing a derived ``inspection_summary`` for an inline-only
    result changed ``sections=[]`` ``omitted_sections`` from four blocks to
    five and broke the exact pre-feature compact shape frozen by FEAT-023 /
    test_compact_sections. The six P1 regression modules did not cover that
    contract; a full ``dev_check.py`` run exposed it. The block is now
    materialised only when the stored result already carries one (split /
    legacy storage) or when the caller explicitly selects the section.
    """

    @staticmethod
    def _inline_only_manifest() -> dict:
        return job(
            {
                "inspection": full_part_inspection([100.0] * 6),
                "preview": {"path": "p.jpg"},
                "geometry_deviation": {"available": True},
                "operations": [{"op": "extrude", "index": 0}],
            }
        )

    def test_default_compact_does_not_inject_inspection_summary(self):
        result = bridge.compact_job(self._inline_only_manifest())["result"]
        self.assertNotIn("inspection_summary", result)
        self.assertIn("inspection", result)

    def test_empty_sections_keeps_the_exact_omitted_set(self):
        projected = bridge.compact_job(self._inline_only_manifest(), sections=[])
        self.assertEqual(projected["sections_applied"], [])
        self.assertEqual(
            projected["omitted_sections"],
            sorted({"preview", "inspection", "geometry_deviation", "operations"}),
        )

    def test_explicit_request_still_gets_a_readable_block(self):
        projected = bridge.compact_job(
            self._inline_only_manifest(), sections=["inspection_summary"]
        )
        block = projected["result"]["inspection_summary"]
        self.assertTrue(block["surface_areas_available"])
        self.assertEqual(block["surface_areas_state"], "complete")
        self.assertEqual(projected["sections_applied"], ["inspection_summary"])

    def test_stored_summary_stays_in_the_default_compact(self):
        # split/legacy storage keeps publishing the block without a selector
        result = bridge.compact_job(job({"inspection_summary": legacy_summary()}))["result"]
        self.assertIn("inspection_summary", result)


if __name__ == "__main__":
    unittest.main()
