"""BUG-242/#6: explicit lightweight job polling (``detail="poll"``).

The 2026-12-03 feedback asked for a polling view that stops repeating the
operator-only overhead on every call. This module freezes the contract:

* ``detail="compact"`` keeps its historical shape, including
  ``runner_identity``, ``budgets.watch_files`` and ``full_detail_hint``;
* ``detail="poll"`` is the same compact projection minus those fields (and
  ``omitted_sections`` when ``sections`` was explicit), while ``budgets``
  keeps the timeout/stall values;
* the same job record is measurably smaller in poll for every status;
* revision, failure coordinates, recovery, rollback and saved-reload evidence
  are never removed;
* ``section``/``cursor`` remain full-only.
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import bridge

JOB_ID = "a" * 32


def _result(*, success: bool) -> dict:
    return {
        "success": success,
        "message": "ok" if success else "Extrude failed",
        "code": 0 if success else 940,
        "toolkit_code": 0 if success else -1,
        "part_file": r"E:\jobs\model.prt.1",
        "sha256": "b" * 64,
        "saved_file_reloaded_and_verified": success,
        "rollback_succeeded": None if success else True,
        "rollback_status": "not_attempted" if success else "succeeded",
        "volume_mm3": 6000.0,
        "inspection_summary": {
            "inspection_available": True,
            "health": "healthy",
            "volume_mm3": 6000.0,
            "counts": {"components": 1},
        },
        "operations": [
            {
                "index": 0,
                "op": "extrude",
                "label": "body",
                "execution_status": "succeeded" if success else "failed",
                "effect_status": "committed" if success else "rolled_back",
                "message": "ok" if success else "profile open",
                "native_section": {"available": True, "entities": 4},
            }
        ],
        "failed_operation_index": 0,
        "failed_stage": "execute_extrude",
        "failed_operation": {
            "index": 0,
            "op": "extrude",
            "label": "body",
            "stage": "execute_extrude",
        },
    }


def _manifest(job_id: str, status: str) -> dict:
    base = {
        "job_id": job_id,
        "kind": "generic",
        "model_id": "c" * 32,
        "status": status,
        "stage": "executing",
        "revision": 7,
        "readonly": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "finished_at": None,
        "message": "working",
        "operations": [{"op": "extrude", "label": "body"}],
        "runner_identity": {"pid": 999999, "created": "2026-12-05T00:00:00Z", "alive": False},
        "timeout_seconds": 600,
        "timeout_source": "server",
        "stall_watchdog_seconds": 600,
        "stall_watchdog_source": "config:generic_stall_seconds",
        "watch_files": ["worker.log", "native.log"],
    }
    if status == "running":
        return base
    base["finished_at"] = datetime.now(timezone.utc).isoformat()
    if status == "succeeded":
        base["result"] = _result(success=True)
        base["revision"] = 8
        base["message"] = "Native PRT saved, reloaded and verified"
    elif status == "failed":
        base["result"] = _result(success=False)
        base["message"] = "Extrude failed; rolled back"
    elif status == "unknown_outcome":
        base["result"] = _result(success=True)
        base["recovery_required"] = True
        base["message"] = "Outcome is unconfirmed"
    return base


def _bytes(value) -> int:
    return len(json.dumps(value, ensure_ascii=False).encode("utf-8"))


class PollViewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.jobs = Path(self.temporary.name) / "jobs"
        self.jobs.mkdir()
        self.enterContext(mock.patch.object(bridge, "JOBS", self.jobs))

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _write(self, manifest: dict) -> str:
        directory = self.jobs / manifest["job_id"]
        directory.mkdir(exist_ok=True)
        bridge.write_json(directory / "job.json", copy.deepcopy(manifest))
        return manifest["job_id"]

    def test_poll_shrinks_every_status_and_keeps_evidence(self):
        for status in ("running", "succeeded", "failed", "unknown_outcome"):
            with self.subTest(status=status):
                job_id = self._write(_manifest(JOB_ID, status))
                compact = bridge.get_job(job_id, detail="compact")
                compact_sections = bridge.get_job(
                    job_id, detail="compact", sections=["inspection_summary"]
                )
                poll = bridge.get_job(job_id, detail="poll")
                poll_sections = bridge.get_job(
                    job_id, detail="poll", sections=["inspection_summary"]
                )
                self.assertLess(_bytes(poll), _bytes(compact))
                self.assertLess(_bytes(poll_sections), _bytes(compact_sections))
                self.assertEqual(poll["detail"], "poll")
                for key in (
                    "runner_identity",
                    "full_detail_hint",
                    "omitted_sections",
                ):
                    self.assertNotIn(key, poll)
                self.assertEqual(
                    poll["budgets"],
                    {
                        "job_timeout_seconds": 600,
                        "timeout_source": "server",
                        "stall_watchdog_seconds": 600,
                        "stall_watchdog_source": "config:generic_stall_seconds",
                    },
                )
                self.assertEqual(poll.get("revision"), compact.get("revision"))
                self.assertEqual(poll.get("status"), status)
                if status == "succeeded":
                    self.assertTrue(poll["result"]["saved_file_reloaded_and_verified"])
                    self.assertEqual(poll["result"]["rollback_status"], "not_attempted")
                if status == "failed":
                    self.assertEqual(poll["failed_stage"], compact["failed_stage"])
                    self.assertEqual(
                        poll["failed_operation_index"], compact["failed_operation_index"]
                    )
                    self.assertEqual(
                        poll["result"]["failed_operation"], compact["result"]["failed_operation"]
                    )
                    self.assertEqual(poll["result"]["rollback_status"], "succeeded")
                if status == "unknown_outcome":
                    self.assertTrue(poll["recovery_required"])
                    self.assertEqual(poll["recovery"], compact["recovery"])
                if status != "running":
                    self.assertEqual(poll_sections["sections_applied"], ["inspection_summary"])
                    self.assertIn("inspection_summary", poll_sections["result"])

    def test_compact_and_full_keep_operator_fields(self):
        job_id = self._write(_manifest(JOB_ID, "succeeded"))
        compact = bridge.get_job(job_id, detail="compact")
        self.assertIn("runner_identity", compact)
        self.assertIn("watch_files", compact["budgets"])
        self.assertIn("full_detail_hint", compact)
        full = bridge.get_job(job_id, detail="full")
        self.assertIn("runner_identity", full)
        self.assertIn("watch_files", full["budgets"])

    def test_section_and_cursor_stay_full_only(self):
        job_id = self._write(_manifest(JOB_ID, "succeeded"))
        with self.assertRaisesRegex(ValueError, "section/cursor require detail=full"):
            bridge.get_job(job_id, detail="poll", cursor="opaque")
        with self.assertRaisesRegex(ValueError, "section/cursor require detail=full"):
            bridge.get_job(job_id, detail="poll", section="operations_result")

    def test_inspect_model_points_component_poses_at_the_paging_entry(self):
        import server

        docstring = server.creo_inspect_model.__doc__ or ""
        self.assertIn("creo_list_components", docstring)
        self.assertIn("fields=['label','source_model_id','feature_id','transform']", docstring)
        self.assertIn("next_cursor", docstring)


if __name__ == "__main__":
    unittest.main()
