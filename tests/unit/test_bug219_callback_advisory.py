import unittest
from unittest.mock import patch

from creo_mechdog import creo_startup


class TestBug219CallbackAdvisory(unittest.TestCase):
    def test_stale_connected_snapshot_does_not_advertise_current_loft_readiness(self):
        startup = creo_startup.CreoStartup()
        startup._publish("ready", "fixture", shared=False, verified_at="2000-01-01T00:00:00+00:00")
        with (
            patch.object(creo_startup.bridge, "channel_health", return_value={}),
            patch.object(startup, "_callback_advisory_status") as callback,
        ):
            status = startup.status()
        callback.assert_not_called()
        self.assertIsNone(status["current_connected"])
        self.assertNotIn("callback_advisory", status)

    def test_stale_cached_callback_runtime_is_not_reported_ready(self) -> None:
        """BUG-219: session_status/startup must validate binding via callback_admission_status."""
        artifacts = {"artifact_status": "prepared", "registry_file": "x"}
        admission = {
            "readiness": "unknown",
            "reason": "callback_observation_required",
            "next_action": "query creo_callback_status",
            "registry_file": "x",
        }
        with (
            patch.object(
                creo_startup.bridge,
                "channel_health",
                return_value={"callback_runtime": {"readiness": "ready", "binding": "stale"}},
            ),
            patch.object(
                creo_startup, "callback_setup_status", return_value=artifacts
            ) as mock_setup,
            patch.object(
                creo_startup.bridge, "callback_admission_status", return_value=admission
            ) as mock_admission,
        ):
            advisory = creo_startup.CreoStartup._callback_advisory_status()

        self.assertIsNotNone(advisory)
        assert advisory is not None
        self.assertEqual(advisory["readiness"], "unknown")
        self.assertFalse(advisory["ready_for_direct_loft"])
        self.assertEqual(advisory["reason"], "callback_observation_required")
        mock_setup.assert_called_once()
        mock_admission.assert_called_once_with(artifacts)


if __name__ == "__main__":
    unittest.main()
