"""v0.51.0 review P1-1 / BUG-014 regression.

The 0.49.0 fix covered `inspection_summary` and the compact read, but the
whole-snapshot fast path in `inspect_page()` still returned the raw stored
`inspection`. A historical inline assembly snapshot with 29 components and
empty part-level arrays therefore still reported `counts.surfaces == 0` on a
`detail="full"` read without `section`, contradicting the same model's compact
view. These tests pin the whole `full` shape, both storage forms and the
"small snapshot without section" path the review called out.
"""

from __future__ import annotations

import copy
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from creo_mechdog import model_queries  # noqa: E402
from creo_mechdog.inspection_refs import make_ref  # noqa: E402


def components(n: int = 29) -> list[dict]:
    return [{"id": i, "label": f"c{i}"} for i in range(n)]


def assembly_inspection(n: int = 29) -> dict:
    return {
        "inspection_available": True,
        "model_type": "assembly",
        "has_solid": True,
        "counts": {
            "features": 0,
            "surfaces": 0,
            "edges": 0,
            "quilts": 0,
            "bodies": 0,
            "components": n,
        },
        "surfaces": [],
        "edges": [],
        "quilts": [],
        "bodies": [],
        "volume_mm3": 5162334.064,
        "total_surface_area_mm2": 905372.068,
        "bounding_box_mm": {"min": [0, 0, 0], "max": [10, 10, 10]},
        "bounding_box_source": "solid_surface_mesh",
        "components": components(n),
    }


def assembly_model(*, inline: bool = True, sidecars: Path | None = None) -> dict:
    model = {
        "model_id": "a" * 32,
        "model_name": "hist_asm29",
        "model_type": "assembly",
        "status": "ready",
        "revision": 3,
        "created_at": "2026-11-20T09:00:00Z",
        "updated_at": "2026-11-20T10:00:00Z",
        "part_file": "D:/tmp/hist_asm29.asm.3",
        "part_sha256": "b" * 64,
    }
    payload = assembly_inspection()
    if inline:
        model["inspection"] = payload
    else:
        assert sidecars is not None
        model["inspection_ref"] = make_ref(payload, sidecars, "bug014_asm29")
        # A stored legacy summary with the fake zero: normalization must win.
        model["inspection_summary"] = {
            "inspection_available": True,
            "model_type": "assembly",
            "has_solid": True,
            "counts": dict(payload["counts"]),
            "volume_mm3": payload["volume_mm3"],
            "total_surface_area_mm2": payload["total_surface_area_mm2"],
            "bounding_box_mm": payload["bounding_box_mm"],
            "bounding_box_source": payload["bounding_box_source"],
            "merged_counts": {"surfaces": 0, "edges": 0},
        }
    return model


class WholeFullReadbackTests(unittest.TestCase):
    def setUp(self):
        (ROOT / "build").mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(
            prefix="bug014_sidecars_", dir=str(ROOT / "build")
        )
        self.addCleanup(self.temp.cleanup)
        self.sidecars = Path(self.temp.name)

    def _assert_whole_full(self, whole: dict) -> None:
        inspection = whole["inspection"]
        counts = inspection["counts"]
        self.assertEqual(whole["detail"], "full")
        self.assertTrue(whole["complete"])
        self.assertIsNone(counts["surfaces"])
        self.assertIsNone(counts["edges"])
        self.assertIsNone(counts["quilts"])
        self.assertIsNone(counts["bodies"])
        self.assertEqual(counts["components"], 29)
        self.assertEqual(inspection["counts_applicability"], "not_applicable_for_assembly")
        self.assertIsNone(inspection["merged_counts"])
        # Full read still carries the physical evidence.
        self.assertEqual(inspection["volume_mm3"], 5162334.064)
        self.assertEqual(inspection["total_surface_area_mm2"], 905372.068)
        self.assertEqual(len(inspection["components"]), 29)
        self.assertEqual(inspection["surfaces"], [])
        # The accompanying summary agrees with compact/full paged reads.
        summary = whole["inspection_summary"]
        self.assertIsInstance(summary, dict)
        self.assertIsNone(summary["counts"]["surfaces"])
        self.assertEqual(summary["counts"]["components"], 29)
        self.assertEqual(summary["counts_applicability"], "not_applicable_for_assembly")

    def test_inline_assembly_whole_full_is_not_a_fake_zero(self):
        model = assembly_model(inline=True)
        before = copy.deepcopy(model)
        compact = model_queries.inspect_page(copy.deepcopy(model), detail="compact")
        whole = model_queries.inspect_page(copy.deepcopy(model), detail="full")
        self._assert_whole_full(whole)
        self.assertIsNone(compact["inspection"]["counts"]["surfaces"])
        self.assertEqual(
            whole["inspection"]["counts"]["surfaces"],
            compact["inspection"]["counts"]["surfaces"],
        )
        self.assertEqual(before, model, "read-back must not rewrite the persisted model")

    def test_split_assembly_whole_full_resolves_the_sidecar_and_normalizes(self):
        model = assembly_model(inline=False, sidecars=self.sidecars)
        before = copy.deepcopy(model)
        whole = model_queries.inspect_page(copy.deepcopy(model), detail="full")
        self._assert_whole_full(whole)
        self.assertIn("inspection_ref", whole)
        self.assertEqual(before, model)

    def test_components_pagination_covers_all_29_and_agrees_with_whole(self):
        model = assembly_model(inline=True)
        seen: list[dict] = []
        cursor = None
        while True:
            page = model_queries.inspect_page(
                copy.deepcopy(model), detail="full", section="components", limit=7, cursor=cursor
            )
            seen.extend(page["data"]["components"])
            self.assertIsNone(page["inspection"]["counts"]["surfaces"])
            cursor = page.get("next_cursor")
            if cursor is None:
                self.assertTrue(page["complete"])
                break
        self.assertEqual(len(seen), 29)
        whole = model_queries.inspect_page(copy.deepcopy(model), detail="full")
        self.assertEqual(len(whole["inspection"]["components"]), len(seen))

    def test_real_zero_part_keeps_zero_and_has_no_applicability_flag(self):
        inspection = assembly_inspection()
        inspection["model_type"] = "part"
        inspection["counts"] = {"surfaces": 0, "edges": 0, "bodies": 0, "components": 0}
        model = {
            "model_id": "c" * 32,
            "model_name": "real_zero_part",
            "model_type": "part",
            "status": "ready",
            "revision": 1,
            "created_at": "2026-11-20T09:00:00Z",
            "updated_at": "2026-11-20T10:00:00Z",
            "part_file": "D:/tmp/real_zero.prt.1",
            "part_sha256": "d" * 64,
            "inspection": inspection,
        }
        compact = model_queries.inspect_page(copy.deepcopy(model), detail="compact")
        whole = model_queries.inspect_page(copy.deepcopy(model), detail="full")
        self.assertEqual(compact["inspection"]["counts"]["surfaces"], 0)
        self.assertEqual(whole["inspection"]["counts"]["surfaces"], 0)
        self.assertNotIn("counts_applicability", whole["inspection"])
        self.assertEqual(whole["inspection_summary"]["counts"]["surfaces"], 0)

    def test_small_snapshot_without_section_stays_complete_and_normalized(self):
        model = assembly_model(inline=True)
        model["inspection"]["components"] = components(3)
        model["inspection"]["counts"]["components"] = 3
        before = copy.deepcopy(model)
        whole = model_queries.inspect_page(copy.deepcopy(model), detail="full")
        self.assertTrue(whole["complete"])
        self.assertIsNone(whole.get("next_cursor"))
        self.assertIsNone(whole["inspection"]["counts"]["surfaces"])
        self.assertEqual(whole["inspection"]["counts"]["components"], 3)
        self.assertEqual(before, model)


if __name__ == "__main__":
    unittest.main()
