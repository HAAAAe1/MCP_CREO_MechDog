import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from creo_mechdog import bridge, creo_startup, schema


class Bug244ForcedLaunchHungSessionTests(unittest.TestCase):
    def test_force_new_session_launches_on_hung_connection_failed_or_probe_timeout(self):
        cases = [
            (
                "connection_failed_38",
                {
                    "connected": False,
                    "toolkit_code": -38,
                    "connection_state": "connection_failed",
                    "toolkit_hint": "PRO_TK_COMM_ERROR",
                },
            ),
            (
                "probe_timeout",
                {
                    "connected": False,
                    "toolkit_code": None,
                    "connection_state": "probe_timeout",
                    "toolkit_hint": "probe timed out",
                },
            ),
        ]
        for label, bad_probe in cases:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                exe = root / "parametric.exe"
                psf = root / "parametric.psf"
                exe.write_text("", encoding="utf-8")
                psf.write_text("", encoding="utf-8")
                settings = creo_startup.Settings(
                    auto_start=True,
                    executable=exe,
                    psf=psf,
                    args=[],
                    timeout=1,
                    probe_timeout=1,
                    total_budget=10,
                    selected=False,
                )
                alive_inv = {
                    "processes": [
                        {"pid": 5940, "created": 100, "image": str(exe), "matches": True},
                    ],
                    "uncertain": False,
                }
                good_probe = {"connected": True, "toolkit_code": 0}
                fake_now = 100.0

                def advance_clock(timeout: float) -> bool:
                    nonlocal fake_now
                    fake_now += timeout
                    return False

                with (
                    patch.object(creo_startup, "time", wraps=creo_startup.time) as startup_time,
                    patch.object(creo_startup, "inventory", return_value=alive_inv),
                    patch.object(
                        creo_startup,
                        "process_snapshot",
                        return_value={"available": True, "processes": alive_inv["processes"]},
                    ),
                    patch.object(bridge, "ROOT", root),
                    patch.object(bridge, "toolkit_lock"),
                    patch.object(bridge, "build_native", return_value=exe),
                ):
                    startup_time.monotonic.side_effect = lambda: fake_now
                    for force_new_session in (False, True):
                        with self.subTest(case=label, force_new_session=force_new_session):
                            directory = root / f"{label}_{force_new_session}"
                            directory.mkdir()
                            coord = creo_startup.CreoStartup(directory=directory)
                            coord._directory = directory
                            with (
                                patch.object(coord._stop, "wait", side_effect=advance_clock),
                                patch.object(
                                    bridge,
                                    "session_status",
                                    return_value=bad_probe,
                                    side_effect=[bad_probe, good_probe]
                                    if force_new_session
                                    else None,
                                ),
                                patch.object(
                                    creo_startup,
                                    "launch_creo",
                                    return_value=creo_startup.DesktopLaunch(),
                                ) as launcher,
                            ):
                                coord._drive(
                                    settings,
                                    True,
                                    fake_now + settings.total_budget,
                                    force_new_session=force_new_session,
                                )
                            status = coord.status()
                            if force_new_session:
                                launcher.assert_called_once()
                                self.assertEqual(status["state"], "ready")
                                self.assertTrue(status["connected"])
                            else:
                                launcher.assert_not_called()
                                self.assertEqual(status["state"], "timeout")


class Bug244SnapEndpointsValidationTests(unittest.TestCase):
    def test_p07_swing_arm_arc_with_snap_endpoints_and_tolerance_validates(self):
        ops = [
            {
                "op": "sketch",
                "label": "sk_arm",
                "plane": "XZ",
                "offset": 0,
                "dimensioning": "coordinates",
                "snap_endpoints": True,
                "max_endpoint_move_mm": 0.001,
                "closure_tolerance_mm": 0.001,
                "entities": [
                    {"type": "line", "name": "l1", "start": [-5, 0], "end": [-5, 15]},
                    {
                        "type": "arc",
                        "name": "a1",
                        "center": [0, 15],
                        "radius": 5,
                        "start": [-5, 15],
                        "end": [0, 20],
                        "dir": -1,
                    },
                    {"type": "line", "name": "l2", "start": [0, 20], "end": [50, 20]},
                    {
                        "type": "arc",
                        "name": "a2a",
                        "center": [50, 15],
                        "radius": 5,
                        "start": [50, 20],
                        "end": [55, 15],
                        "dir": -1,
                    },
                    {
                        "type": "arc",
                        "name": "a2b",
                        "center": [50, 15],
                        "radius": 5,
                        "start": [55, 15],
                        "end": [50, 10],
                        "dir": -1,
                    },
                    {"type": "line", "name": "l3", "start": [50, 10], "end": [5.05, 10]},
                    {
                        "type": "arc",
                        "name": "a4",
                        "center": [10, 9.293],
                        "radius": 5,
                        "start": [5.05, 10],
                        "end": [5, 9.293],
                        "dir": 1,
                    },
                    {"type": "line", "name": "l4", "start": [5, 9.293], "end": [5, 0]},
                    {
                        "type": "arc",
                        "name": "a5a",
                        "center": [0, 0],
                        "radius": 5,
                        "start": [5, 0],
                        "end": [0, -5],
                        "dir": -1,
                    },
                    {
                        "type": "arc",
                        "name": "a5b",
                        "center": [0, 0],
                        "radius": 5,
                        "start": [0, -5],
                        "end": [-5, 0],
                        "dir": -1,
                    },
                ],
            },
            {
                "op": "extrude",
                "label": "ex_arm",
                "sketch": "sk_arm",
                "mode": "add",
                "depth_type": "blind",
                "direction": "negative",
                "depth": 5.0,
            },
        ]
        validated = schema.validate_operations(ops)
        self.assertEqual(len(validated), 2)


if __name__ == "__main__":
    unittest.main()
