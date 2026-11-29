"""Dispatch A (BUG-204): a read-only callback probe must not revoke modeling admission.

0.50.0-0.51.0 external reports (Creo 10): with the Toolkit session connected,
creo_callback_status answered unknown/-4, the next creo_new_part was refused with
"Creo is not ready (timeout)" and only creo_startup_status(retry=true) restored it.

The worker and the desktop launcher are doubles; no Creo, Toolkit or network is used.
Every scenario runs with bridge.ROOT patched to a private temporary tree.
"""

import contextlib
import hashlib
import inspect
import json
import subprocess
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import bridge
from creo_mechdog import blend_callback, creo_startup, desktop_worker, server

MINUS4_DIRECT = {"connected": False, "connection_state": "connection_failed", "toolkit_code": -4}
NOT_LOADED = {
    "connected": True,
    "disconnect_code": 0,
    "direct_blend_callback": {
        "readiness": "not_loaded",
        "reason": "recorded_application_not_active",
    },
}


def worker(payload: dict, exit_code: int = 0) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], exit_code, json.dumps(payload).encode())


class CallbackProbeReadOnly(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        patcher = patch.object(bridge, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        build = self.root / "build"
        build.mkdir()
        dll = build / "creo_blend_sync.dll"
        dll.write_bytes(b"fixture callback")
        (build / "creo_blend_loader.dll").write_bytes(b"fixture loader")
        blend_callback.prepare_callback(
            build, hashlib.sha256(dll.read_bytes()).hexdigest(), loader_fingerprint="a" * 64
        )
        (build / "creo_worker.exe").touch()
        self.build = build
        self.health_file = build / "toolkit_health.json"
        self.verified_channel()
        self.startup = creo_startup.CreoStartup()
        self.startup._publish("ready", "fixture", shared=False, verified_at=bridge.now())

    def verified_channel(self) -> None:
        """The channel as the coordinator's successful verification probe left it."""
        bridge.write_json(
            self.health_file,
            {"connected": True, "checked_at": bridge.now(), "connection_state": "connected"},
        )

    def health(self) -> dict:
        return bridge.read_json(self.health_file) if self.health_file.exists() else {}

    def probe(self, *results, desktop=None, mode="direct") -> tuple[dict, list, list]:
        queue = list(results)
        direct, launched = [], []

        def fake_run(command, **kwargs):
            direct.append({"command": list(command), "timeout": kwargs.get("timeout")})
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        def fake_desktop(command, cwd, env, timeout, parent):
            launched.append({"command": list(command), "timeout": timeout})
            if isinstance(desktop, Exception):
                raise desktop
            return desktop

        with (
            patch.object(bridge, "toolkit_lock", return_value=contextlib.nullcontext()),
            patch.object(bridge, "native_environment", return_value={}),
            patch.object(bridge, "worker_launch_mode", return_value=mode),
            patch.object(bridge.subprocess, "run", side_effect=fake_run),
            patch.object(desktop_worker, "run", side_effect=fake_desktop),
        ):
            value = bridge.callback_status()
        return value, direct, launched

    # --- the reported failure -------------------------------------------------

    def test_minus4_probe_keeps_channel_health_and_readiness(self):
        value, _, launched = self.probe(
            worker(MINUS4_DIRECT, 20), desktop=self.desktop_down(), mode="auto"
        )
        self.assertEqual((value["readiness"], value["reason"]), ("unknown", "connection_failed"))
        self.assertIs(value["modeling_admission_affected"], False)
        # The verified channel record is untouched: no connected=false, same checked_at.
        self.assertIs(self.health()["connected"], True)
        self.assertNotIn("job_id", self.health())
        status = self.startup.status()
        self.assertEqual((status["state"], status["connected"]), ("ready", True))
        self.startup.require_ready()  # the next modeling call needs no retry
        self.assertEqual(len(launched), 1)  # auto remedy attempted exactly once

    def desktop_down(self):
        return desktop_worker.DesktopUnavailable("Desktop worker did not publish a result")

    def test_probe_timeout_is_not_a_channel_failure(self):
        value, _, _ = self.probe(subprocess.TimeoutExpired("probe", 9), desktop=self.desktop_down())
        self.assertEqual((value["readiness"], value["reason"]), ("unknown", "probe_timeout"))
        self.assertIs(value["modeling_admission_affected"], False)
        self.assertIs(self.health()["connected"], True)
        self.assertEqual(self.startup.status()["state"], "ready")

    def test_invalid_worker_output_from_the_readonly_probe_writes_nothing(self):
        before = self.health_file.read_bytes()
        value, _, _ = self.probe(subprocess.CompletedProcess([], 31, b"bad"))
        self.assertEqual(value["reason"], "invalid_probe_result")
        self.assertEqual(self.health_file.read_bytes(), before)
        self.assertEqual(self.startup.status()["state"], "ready")

    # --- BUG-127 remedy: the same -4 session_status() retries through Explorer --

    def test_desktop_retry_turns_minus4_into_a_determinate_not_loaded(self):
        value, direct, launched = self.probe(
            worker(MINUS4_DIRECT, 20), desktop=worker(NOT_LOADED), mode="auto"
        )
        self.assertEqual((len(direct), len(launched)), (1, 1))
        self.assertEqual(direct[0]["command"][1:], ["callback-status", "2"])
        self.assertEqual(direct[0]["timeout"], 9)
        self.assertEqual(launched[0]["command"][1:], ["callback-status", "2"])
        self.assertEqual(launched[0]["timeout"], 9)
        self.assertEqual(
            (value["readiness"], value["reason"]),
            ("not_loaded", "recorded_application_not_active"),
        )
        self.assertEqual(value["worker_launch"], "desktop")
        self.assertEqual(value["session"]["worker_launch"], "desktop")
        self.assertIs(self.health()["connected"], True)
        self.assertEqual(self.health()["callback_runtime"]["readiness"], "not_loaded")
        self.assertEqual(self.startup.status()["state"], "ready")

    def test_direct_mode_never_launches_the_desktop_worker(self):
        _, direct, launched = self.probe(worker(MINUS4_DIRECT, 20), mode="direct")
        self.assertEqual((len(direct), len(launched)), (1, 0))

    def test_desktop_only_mode_skips_the_direct_worker(self):
        value, direct, launched = self.probe(desktop=worker(NOT_LOADED), mode="desktop")
        self.assertEqual((len(direct), len(launched)), (0, 1))
        self.assertEqual(value["readiness"], "not_loaded")
        self.assertEqual(value["worker_launch"], "desktop")

    # --- an unknown stays attributable and actionable --------------------------

    def test_unknown_keeps_observation_time_source_and_a_safe_next_step(self):
        value, _, _ = self.probe(
            worker(MINUS4_DIRECT, 20), desktop=self.desktop_down(), mode="auto"
        )
        observation = value["observation"]
        self.assertEqual(observation["source"], "creo_worker callback-status")
        self.assertEqual(observation["budget_seconds_per_launch"], 9)
        self.assertEqual(
            [launch["launch"] for launch in observation["launches"]], ["direct", "desktop"]
        )
        self.assertLessEqual(observation["started_at"], observation["finished_at"])
        self.assertLessEqual(observation["finished_at"], value["checked_at"])
        self.assertIn("creo_session_status", value["next_action"])
        self.assertIn("creo_session_status", value["instruction"])
        self.assertTrue(any("not blocked" in step for step in value["recovery_steps"]))
        self.assertIn("creo_startup_status(retry=true)", " ".join(value["recovery_steps"]))

    def test_multi_session_unknown_names_the_selection_step(self):
        value, _, _ = self.probe(
            worker({"connected": False, "connection_state": "ambiguous", "toolkit_code": -36}, 20)
        )
        self.assertTrue(
            any("session_id=" in step for step in value["recovery_steps"]), value["recovery_steps"]
        )

    def test_unreadable_config_falls_back_to_auto_and_cannot_fail_the_probe(self):
        # A fresh checkout has no config.json; the startup path may demand it,
        # a read-only probe must not.
        def missing() -> dict:
            raise ValueError("Missing config.json: run setup.ps1")

        with (
            patch.object(bridge, "toolkit_lock", return_value=contextlib.nullcontext()),
            patch.object(bridge, "native_environment", return_value={}),
            patch.object(bridge, "worker_launch_mode", side_effect=missing),
            patch.object(bridge.subprocess, "run", return_value=worker(NOT_LOADED)),
            patch.object(desktop_worker, "run") as desktop,
        ):
            value = bridge.callback_status()
        self.assertEqual(value["readiness"], "not_loaded")
        self.assertEqual(value["worker_launch"], "direct")
        desktop.assert_not_called()

    # --- existing behaviour kept ----------------------------------------------

    def test_connected_probe_still_records_the_channel_and_the_runtime(self):
        ready = {**NOT_LOADED, "direct_blend_callback": {"readiness": "ready"}}
        value, _, _ = self.probe(worker(ready))
        self.assertEqual(value["readiness"], "ready")
        health = self.health()
        self.assertIs(health["connected"], True)
        self.assertEqual(health["callback_runtime"]["readiness"], "ready")
        self.assertEqual(health["callback_runtime"]["checked_at"], value["checked_at"])
        self.assertEqual(health["observation_started_at"], value["observation"]["started_at"])


class ObservationOrdering(unittest.TestCase):
    """Only an observation made after the verification may revoke it."""

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        patcher = patch.object(bridge, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.root / "build").mkdir()
        self.startup = creo_startup.CreoStartup()
        self.startup._publish("ready", "fixture", shared=False, verified_at=bridge.now())

    def test_a_late_written_old_observation_does_not_revoke(self):
        time.sleep(0.01)
        old = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
        bridge.record_channel_health(
            False,
            connection_state="recheck_required",
            job_id="f" * 32,
            observation_started_at=old,
        )
        health = bridge.channel_health()
        self.assertGreaterEqual(health["checked_at"], self.startup._state["verified_at"])
        status = self.startup.status()
        self.assertEqual((status["state"], status["connected"]), ("ready", True))

    def test_a_job_that_failed_before_the_verification_does_not_revoke(self):
        time.sleep(0.01)
        old = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
        bridge.note_native_outcome(
            {
                "status": "failed",
                "job_id": "1ec302ea54b84d7e80d2b84664ebca8b",
                "finished_at": old,
                "result": {"connected": False},
                "message": "Toolkit call connect_creo(&process) failed with code -4 during connect",
            }
        )
        self.assertEqual(bridge.channel_health()["observation_started_at"], old)
        self.assertEqual(self.startup.status()["state"], "ready")

    def test_a_genuine_new_disconnect_still_revokes_and_names_its_source(self):
        time.sleep(0.01)
        bridge.record_channel_health(
            False,
            connection_state="recheck_required",
            job_id="1ec302ea54b84d7e80d2b84664ebca8b",
            toolkit_code=-4,
        )
        status = self.startup.status()
        self.assertEqual((status["state"], status["connected"]), ("timeout", False))
        with self.assertRaises(RuntimeError) as caught:
            self.startup.require_ready()
        message = str(caught.exception)
        self.assertIn("Creo is not ready (timeout)", message)
        self.assertIn("job_id=1ec302ea54b84d7e80d2b84664ebca8b", message)
        self.assertIn("connection_state=recheck_required", message)
        self.assertIn("creo_startup_status(retry=true)", message)
        self.assertIn("No modeling job was queued", message)

    def test_a_job_failing_after_the_verification_revokes(self):
        time.sleep(0.01)
        bridge.note_native_outcome(
            {
                "status": "failed",
                "job_id": "9" * 32,
                "finished_at": bridge.now(),
                "result": {"connected": False},
                "message": "connect failed",
            }
        )
        self.assertEqual(self.startup.status()["state"], "timeout")

    def test_records_without_an_observation_time_keep_the_previous_rule(self):
        time.sleep(0.01)
        bridge.record_channel_health(False, connection_state="recheck_required")
        self.assertEqual(self.startup.status()["state"], "timeout")

    def test_session_status_records_when_its_observation_started(self):
        (self.root / "build/creo_worker.exe").touch()
        with (
            patch.object(bridge, "build_native", return_value=self.root / "worker.exe"),
            patch.object(bridge, "toolkit_lock", return_value=contextlib.nullcontext()),
            patch.object(bridge, "native_environment", return_value={}),
            patch.object(bridge, "worker_launch_mode", return_value="direct"),
            patch.object(bridge.subprocess, "run", return_value=worker({"connected": True})),
        ):
            bridge.session_status(2)
        health = bridge.channel_health()
        self.assertIs(health["connected"], True)
        self.assertLessEqual(health["observation_started_at"], health["checked_at"])


class OneRefusalBranch(unittest.TestCase):
    def test_new_part_and_execute_plan_share_require_ready_and_its_recovery(self):
        # creo_new_part: `invoke(general.submit, [], None, model_name)`;
        # creo_execute_plan: the same call spread over several lines.
        self.assertRegex(inspect.getsource(server.creo_new_part), r"invoke\(\s*general\.submit\b")
        self.assertRegex(
            inspect.getsource(server.creo_execute_plan), r"invoke\(\s*general\.submit\b"
        )
        invoke = inspect.getsource(server.invoke)
        self.assertEqual(invoke.count("startup.require_ready()"), 1)
        ready = inspect.getsource(creo_startup.CreoStartup.require_ready)
        self.assertEqual(ready.count("Creo is not ready"), 1)
        self.assertIn("Recovery: call creo_startup_status(retry=true)", ready)
        # A new session is advised only when the session must be relaunched.
        self.assertIn("only when the session must be relaunched", ready)

    def test_tool_description_states_the_readonly_guarantee(self):
        doc = server.creo_callback_status.__doc__
        self.assertIn("A failed probe never changes channel health or startup readiness", doc)
        self.assertIn("modeling_admission_affected=false", doc)


if __name__ == "__main__":
    unittest.main()
