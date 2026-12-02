"""BUG-193 & DEV-102: loft/surface_loft runtime_ready, before-job callback preflight, and capabilities clarity."""

from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from creo_mechdog import (
    bridge,
    capabilities,
    capability_pages,
    creo_startup,
    generic_bridge,
    server,
)
from tests.unit import test_toolkit_channel
from tests.unit.test_surface_loft_panel_admission import panel_op


def _creo10_identity() -> dict:
    return {
        "identity_status": "verified",
        "identity_source": "worker_self_report",
        "source_digest": "a" * 64,
        "worker_sha256": "b" * 64,
        "release_numeric": 42,
        "features": {
            "surface_loft": {"available": True, "state": "compiled"},
            "surface_loft_panel": {"available": True, "state": "ready"},
        },
    }


class LoftRuntimeReadinessTests(unittest.TestCase):
    def test_creo10_without_ready_callback_marks_surface_loft_and_loft_not_runtime_ready(self):
        projected = capabilities.project_worker_availability(
            capabilities.families(),
            _creo10_identity(),
            runtime=None,
            callback_runtime={
                "readiness": "not_loaded",
                "reason": "recorded_application_not_active",
            },
        )
        sl = projected["surface_loft"]
        self.assertTrue(sl["enabled"])
        self.assertFalse(sl["runtime_ready"])
        self.assertFalse(sl["routes"]["element_tree"]["runtime_ready"])
        self.assertEqual(
            sl["routes"]["element_tree"]["runtime_admission"]["status"],
            "known_release_extract_unsupported",
        )
        self.assertFalse(sl["routes"]["resident_panel"]["runtime_ready"])
        self.assertEqual(sl["routes"]["resident_panel"]["callback_readiness"], "not_loaded")
        self.assertEqual(sl["runtime_admission"]["status"], "not_ready")

        loft = projected["loft"]
        self.assertTrue(loft["enabled"])
        self.assertFalse(loft["runtime_ready"])
        self.assertEqual(loft["runtime_admission"]["callback_readiness"], "not_loaded")
        self.assertEqual(loft["runtime_admission"]["status"], "requires_ready_callback")

    def test_creo10_with_ready_callback_marks_panel_and_loft_runtime_ready(self):
        projected = capabilities.project_worker_availability(
            capabilities.families(),
            _creo10_identity(),
            runtime=None,
            callback_runtime={"readiness": "ready", "reason": None},
        )
        sl = projected["surface_loft"]
        self.assertTrue(sl["runtime_ready"])
        self.assertFalse(sl["routes"]["element_tree"]["runtime_ready"])
        self.assertTrue(sl["routes"]["resident_panel"]["runtime_ready"])
        self.assertTrue(projected["loft"]["runtime_ready"])
        self.assertEqual(projected["loft"]["runtime_admission"]["status"], "ready")

    def test_panel_profile_and_callback_recovery_are_independent(self):
        for release, matches in ((41, False), (42, True)):
            with self.subTest(release=release):
                identity = {**_creo10_identity(), "release_numeric": release}
                next_action = (
                    "creo_startup_status(retry=true, session_id=...) then creo_callback_status"
                )
                sl = capabilities.project_worker_availability(
                    capabilities.families(),
                    identity,
                    callback_runtime={
                        "readiness": "unknown",
                        "reason": "session_selection_required",
                        "next_action": next_action,
                    },
                )["surface_loft"]
                panel = sl["routes"]["resident_panel"]
                self.assertEqual(panel["profile"]["matches_host_release"], matches)
                self.assertFalse(panel["runtime_ready"])
                self.assertEqual(panel["callback_next_action"], next_action)
                self.assertEqual(sl["runtime_admission"]["resident_panel_profile_matches"], matches)
                if matches:
                    self.assertIn("session_id", panel["reason"])

    def test_compact_capabilities_exposes_runtime_ready_and_unavailable_operations_clarity(self):
        payload = server._capabilities_payload([])
        self.assertIn("registered_but_unavailable_operations", payload)
        self.assertEqual(
            set(payload["registered_but_unavailable_operations"]),
            set(capabilities.UNAVAILABLE_OPERATIONS),
        )
        self.assertIn("operations_note", payload)
        for op in payload["registered_but_unavailable_operations"]:
            self.assertNotIn(op, payload["operations"])
        capability_pages.reset_snapshot()
        compact = capability_pages.capabilities_response(lambda: payload, detail="compact")
        self.assertIn("runtime_ready", compact["families"]["loft"])
        self.assertIn("runtime_ready", compact["families"]["surface_loft"])


class LockFreeCallbackAdmission(unittest.TestCase):
    setUp = test_toolkit_channel.ToolkitChannel.setUp

    def prepare(self):
        build = self.root / "build"
        loader = build / "blend_loader" / "generation" / "loader.dll"
        loader.parent.mkdir(parents=True)
        (build / "creo_worker.exe").touch()
        artifacts = {
            "artifact_status": "prepared",
            "registry_file": "fixture.dat",
            "loader_file": str(loader),
            "module_file": "payload.dll",
            "loader_sha256": "loader",
            "dll_sha256": "payload",
            "protocol": 4,
            "contract": "panel",
            "command": "command",
            "resource_root": str(self.root),
            "loader_abi": 2,
        }
        hosts = [{"pid": 20, "created": 116444736000000000, "image": "xtop.exe", "matches": True}]
        self.enterContext(patch.object(bridge, "callback_setup_status", return_value=artifacts))
        self.enterContext(
            patch.object(
                creo_startup, "inventory", return_value={"processes": hosts, "uncertain": False}
            )
        )
        self.enterContext(
            patch.object(bridge, "surface_loft_admission_identity", return_value=_creo10_identity())
        )
        return artifacts, loader.parent / "callback_result.json", hosts

    def test_two_routes_reject_without_probing_locking_or_making_a_job(self):
        artifacts, record, _ = self.prepare()
        ops = [{"op": "loft", "label": "loft_one", "sections": [40, 49]}, panel_op()]
        with (
            patch.object(bridge, "toolkit_lock", side_effect=AssertionError("took Toolkit lock")),
            patch.object(bridge.subprocess, "run", side_effect=AssertionError("started a probe")),
        ):
            for identity, readiness in [
                (None, "not_loaded"),
                ({"terminated": True}, "not_loaded"),
                ({"terminated": False, "dll_sha256": "other"}, "version_mismatch"),
                ({"process_id": 999, "terminated": False}, "unknown"),
            ]:
                if identity is not None:
                    record.write_text(
                        json.dumps(
                            {**artifacts, "process_id": 20, "initialize_code": 0, **identity}
                        )
                    )
                for op in ops:
                    with self.subTest(op=op["op"], identity=identity):
                        with self.assertRaisesRegex(ValueError, "before-job preflight") as caught:
                            generic_bridge.submit([op])
                        message = str(caught.exception)
                        self.assertIn(readiness, message)
                        if op["op"] == "loft":
                            # Solid loft rejection offers the seeded new-part route.
                            self.assertIn("callback_free_route=creo_new_loft_part", message)
                        else:
                            # Panel rejection names the gap: no callback-free route on
                            # an existing part; creo_new_loft_part is cited only to be
                            # excluded (scope=new_part_only, no open surfaces) and the
                            # resident-panel retry path is spelled out (BUG-205 dispatch F).
                            self.assertIn("callback_free_route: none for surface_loft", message)
                            self.assertIn("creation_route='resident_panel'", message)
        self.assertFalse(bridge.JOBS.exists())
        self.assertFalse(generic_bridge.MODELS.exists())

    def test_observation_is_bound_to_lifecycle_deployment_and_target(self):
        artifacts, path, hosts = self.prepare()
        record = {**artifacts, "process_id": 20, "initialize_code": 0, "terminated": False}
        path.write_text(json.dumps(record))
        binding, _ = bridge._callback_context(self.root / "build", artifacts)
        bridge.record_channel_health(
            True, callback_runtime={"binding": binding, "readiness": "ready"}
        )
        self.assertEqual(bridge.callback_admission_status()["readiness"], "ready")
        path.write_text(json.dumps({**record, "terminated": True}))
        self.assertEqual(bridge.callback_admission_status()["readiness"], "not_loaded")
        path.write_text(json.dumps(record))
        current = bridge.callback_admission_status()
        self.assertTrue(current["admit_to_worker"])
        self.assertNotEqual(current["readiness"], "ready")
        with patch.object(bridge, "selected_session", return_value="other"):
            self.assertNotIn("admit_to_worker", bridge.callback_admission_status())
        hosts.append({**hosts[0], "pid": 21})
        self.assertNotIn("admit_to_worker", bridge.callback_admission_status())
        hosts.pop()
        hosts[0]["created"] = 150000000000000000
        self.assertNotIn("admit_to_worker", bridge.callback_admission_status())
        path.write_text("{")
        self.assertEqual(bridge.callback_admission_status()["readiness"], "unknown")
        self.assertEqual(bridge.callback_admission_status({}), {})

    def test_cold_connected_session_reports_local_state_without_a_live_probe(self):
        artifacts, _, _ = self.prepare()
        with (
            patch.object(creo_startup, "callback_setup_status", return_value=artifacts),
            patch.object(bridge, "toolkit_lock", side_effect=AssertionError("took Toolkit lock")),
            patch.object(bridge, "callback_status", side_effect=AssertionError("probed Creo")),
        ):
            advisory = creo_startup.CreoStartup._callback_advisory_status()
        self.assertEqual(advisory["readiness"], "not_loaded")
        self.assertEqual(advisory["next_action"], "start_or_register_application_manually")
        self.assertFalse(advisory["ready_for_direct_loft"])

    def test_empty_local_inventory_cannot_prove_an_unidentified_callback_is_unloaded(self):
        _, _, hosts = self.prepare()
        second = {**hosts[0], "pid": 21}
        single = list(hosts)
        for processes, target in ((single + [second], ""), (single, "remote"), ([], "")):
            with self.subTest(processes=processes, target=target):
                hosts[:] = processes
                with patch.object(bridge, "selected_session", return_value=target):
                    admission = bridge.callback_admission_status()
                self.assertEqual(admission["readiness"], "unknown")
                self.assertNotIn("admit_to_worker", admission)

    def test_latest_failed_connection_invalidates_ready_even_with_the_same_binding(self):
        artifacts, _, _ = self.prepare()
        binding, _ = bridge._callback_context(self.root / "build", artifacts)
        callback = {"binding": binding, "readiness": "ready", "checked_at": "2026-12-02T10:00:00Z"}
        for observed_at, connection_state, expected in (
            ("2026-12-02T09:59:00Z", "unreachable", "ready"),
            ("2026-12-02T11:59:00+02:00", "unreachable", "ready"),
            ("2026-12-02T09:01:00-01:00", "unreachable", "unknown"),
            ("2026-12-02T10:01:00Z", "ambiguous", "unknown"),
            ("2026-12-02T10:02:00Z", "unreachable", "unknown"),
        ):
            with self.subTest(observed_at=observed_at, state=connection_state):
                bridge.record_channel_health(
                    False,
                    observed_at=observed_at,
                    connection_state=connection_state,
                    callback_runtime=callback,
                )
                admission = bridge.callback_admission_status()
                self.assertEqual(admission["readiness"], expected)
                if expected == "unknown":
                    self.assertEqual(admission["connection_state"], connection_state)
                    self.assertIn(
                        "session_id" if connection_state == "ambiguous" else "creo_session_status",
                        admission["next_action"],
                    )


if __name__ == "__main__":
    unittest.main()
