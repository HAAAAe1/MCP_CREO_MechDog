"""FEAT-101 3A: the surface_loft precheck block survives the projections.

The native block (native/loft_precheck_sdk.h) carries a per-pair table; a
compact creo_get_job view and a failed status keep the verdict that names the
blocked curve and drop the table, while the panel receipt keeps the whole block.
The rules themselves are proven without Creo by tests/native/test_loft_precheck_core.cpp
(also tools/test_loft_precheck.py).
"""

from __future__ import annotations

import json
import os
import subprocess
import unittest
from pathlib import Path

from creo_mechdog.job_projection import SURFACE_LOFT_KEYS, compact_operation
from creo_mechdog.operation_results import (
    FAILED_EVIDENCE_KEYS,
    _status_core,
    compact_loft_precheck,
)
from creo_mechdog.panel_receipt import annotate

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tests" / "native" / "test_loft_precheck_core.cpp"


def sample_precheck() -> dict:
    """The shape native/loft_precheck_sdk.h publishes for one missed guide."""
    return {
        "contract": "loft-precheck-v1",
        "method": "polylines",
        "tolerance_mm": 0.5,
        "tolerance_native": 0.5,
        "unit_scale_to_mm": 1.0,
        "samples": {"section": 96, "guide": 192},
        "status": "checked",
        "blocking": True,
        "blocking_reason": "missed / multi_crossing / mixed / reversed findings block",
        "summary": {
            "sections": 3,
            "guides": 2,
            "pairs": 6,
            "ok_pairs": 5,
            "missed_pairs": 1,
            "multi_crossing_pairs": 0,
            "closed_unchecked_pairs": 0,
            "unverified_pairs": 0,
            "findings": 1,
            "suggested_reverse": 0,
        },
        "pairs": [
            {
                "guide_index": 1,
                "guide_number": 2,
                "section_index": 1,
                "section_number": 2,
                "kind": "missed",
                "measured": True,
                "crossings": 0,
                "min_gap_mm": 5.0,
                "hits": [],
            }
        ]
        * 6,
        "orders": [
            {
                "guide_index": 0,
                "guide_number": 1,
                "available": True,
                "consistent": True,
                "direction": "forward",
                "guide_parameters": [0.25, 0.5, 0.75],
                "section_numbers": [1, 2, 3],
                "section_order": [1, 2, 3],
                "reason": None,
            }
        ],
        "findings": [
            {
                "kind": "missed",
                "blocking": True,
                "guide_number": 2,
                "guide_label": "guide_b",
                "section_number": 2,
                "section_label": "sec_b",
                "curve_id": 301,
                "feature_id": 41,
                "crossings": 0,
                "min_gap_mm": 5.0,
                "message": "第 2 条导线漏过第 2 个截面（最近距离 5.00 mm）",
            }
        ],
        "suggested_reverse": [],
        "closed_unchecked": [],
        "unverified": [],
    }


class LoftPrecheckProjectionTests(unittest.TestCase):
    def test_compact_operation_keeps_the_verdict_and_drops_the_pair_table(self):
        record = {
            "op": "surface_loft",
            "label": "loft_a",
            "status": "failed",
            "error": "SURFACE_LOFT_PRECHECK_REJECTED: ...",
            "precheck": sample_precheck(),
            "not_published": "x",
        }
        compact = compact_operation(record)
        self.assertNotIn("not_published", compact)
        precheck = compact["precheck"]
        self.assertNotIn("pairs", precheck)
        self.assertEqual(precheck["summary"]["missed_pairs"], 1)
        self.assertEqual(
            precheck["findings"][0]["message"], "第 2 条导线漏过第 2 个截面（最近距离 5.00 mm）"
        )
        self.assertEqual(precheck["orders"][0]["direction"], "forward")
        self.assertTrue(precheck["blocking"])

    def test_surface_loft_keys_and_failed_evidence_keep_precheck(self):
        self.assertIn("precheck", SURFACE_LOFT_KEYS)
        self.assertIn("precheck", FAILED_EVIDENCE_KEYS)

    def test_failed_status_core_keeps_the_trimmed_precheck(self):
        record = {
            "op": "surface_loft",
            "label": "loft_a",
            "status": "failed",
            "error": "SURFACE_LOFT_PRECHECK_REJECTED: ...",
            "precheck": sample_precheck(),
        }
        core = _status_core(record, failed=True)
        self.assertIn("precheck", core)
        self.assertNotIn("pairs", core["precheck"])
        self.assertEqual(core["precheck"]["summary"]["findings"], 1)

    def test_passed_status_core_keeps_the_trimmed_precheck_for_surface_loft_only(self):
        record = {
            "op": "surface_loft",
            "label": "loft_a",
            "status": "succeeded",
            "quilt_id": 12,
            "precheck": {**sample_precheck(), "blocking": False},
        }
        core = _status_core(record, failed=False)
        self.assertIn("precheck", core)
        self.assertNotIn("pairs", core["precheck"])
        self.assertIs(core["precheck"]["blocking"], False)
        # 其他操作成功时不附带 precheck，避免把失败证据带进成功记录。
        other = _status_core({"op": "sketch", "precheck": {"status": "checked"}}, failed=False)
        self.assertNotIn("precheck", other)

    def test_compact_precheck_passes_non_dicts_through(self):
        self.assertIsNone(compact_loft_precheck(None))
        self.assertEqual(compact_loft_precheck([1, 2]), [1, 2])
        self.assertEqual(compact_loft_precheck({"status": "skipped"}), {"status": "skipped"})

    def test_panel_receipt_keeps_the_whole_precheck(self):
        record = {
            "op": "surface_loft",
            "label": "loft_a",
            "status": "succeeded",
            "creation_route": "resident_panel",
            "precheck": sample_precheck(),
        }
        result = {"operations": [record]}
        annotated = annotate(result)
        receipt = annotated["panel_receipt"]
        self.assertEqual(len(receipt["precheck"]["pairs"]), 6)
        self.assertEqual(receipt["precheck"]["findings"][0]["curve_id"], 301)


class LoftPrecheckCoreNativeTests(unittest.TestCase):
    def test_offline_mesh_rules_pass_all_specimens(self):
        if os.name != "nt" or not (ROOT / "config.json").exists():
            self.skipTest("local Windows compiler configuration not available")
        from creo_mechdog.build_support import compiler_setup_script

        directory = ROOT / "build" / "loft_precheck_core_test"
        directory.mkdir(parents=True, exist_ok=True)
        settings = json.loads((ROOT / "config.json").read_text(encoding="utf-8-sig"))
        exe = directory / "loft_precheck_core.exe"
        batch = directory / "build.cmd"
        batch.write_text(
            "@echo off\n"
            + compiler_setup_script(settings)
            + f'\ncl /nologo /std:c++17 /EHsc /W3 /utf-8 /I "{ROOT / "native"}" '
            + f'/Fo:"{directory / "loft_precheck_core.obj"}" /Fe:"{exe}" "{HARNESS}"\n'
            + "exit /b %errorlevel%\n",
            encoding="utf-8",
        )
        built = subprocess.run(
            ["cmd.exe", "/d", "/c", str(batch)],
            cwd=directory,
            capture_output=True,
            timeout=300,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.assertEqual(
            built.returncode, 0, (built.stdout + built.stderr).decode(errors="replace")
        )
        ran = subprocess.run(
            [str(exe)], capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW
        )
        self.assertEqual(
            ran.returncode,
            0,
            (ran.stdout + ran.stderr).decode("utf-8", errors="replace"),
        )


if __name__ == "__main__":
    unittest.main()
