"""FEAT-102: surface_trim keep_near_point on the local Creo.

Offline: validates the operation schemas this driver submits and checks that the
native source wires the point into the side decision (no Creo, no claims about
geometry).

Live (``--live --confirm-session-usable``), step 1+2: one 40 x 20 mm fill is cut
by the datum plane x = 10, which leaves two regions of different size (200 mm2
on the -x side, 600 mm2 on the +x side). Only the reference point changes
between the two cuts, so a sign written backwards shows up as the wrong area:

  normal group   point (5, 10, 0)  -> 200 mm2     point (30, 10, 0) -> 600 mm2
  flipped group  plane flip=true, same points -> the same regions again
  on-cut group   point on x = 10 (+-0.0005 mm)   -> refused, revision unchanged

Step 3a (``--step 3a``): a single-face cylinder quilt cuts the fill; the
retained strip is judged by area and by projection_kept.

Usage:
  .venv\\Scripts\\python.exe tools\\test_feat102_trim_keep_point.py
  .venv\\Scripts\\python.exe tools\\test_feat102_trim_keep_point.py --live --confirm-session-usable
  .venv\\Scripts\\python.exe tools\\test_feat102_trim_keep_point.py --live --confirm-session-usable --step 3a
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(__file__).resolve().parent
for entry in (str(ROOT), str(TOOLS)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import test_surface_loft_multisection as harness  # noqa: E402

WIDTH_MM = 40.0
HEIGHT_MM = 20.0
CUT_X_MM = 10.0
AREA_SMALL_MM2 = CUT_X_MM * HEIGHT_MM  # 200
AREA_LARGE_MM2 = (WIDTH_MM - CUT_X_MM) * HEIGHT_MM  # 600
AREA_TOLERANCE_MM2 = 1.0
SIDE_TOLERANCE_MM = 1e-3
POINT_SMALL = [CUT_X_MM / 2.0, HEIGHT_MM / 2.0, 0.0]  # (5, 10, 0) -> x < 10
POINT_LARGE = [CUT_X_MM + (WIDTH_MM - CUT_X_MM) / 2.0, HEIGHT_MM / 2.0, 0.0]  # (30, 10, 0)
POINT_ON_CUT = [CUT_X_MM, HEIGHT_MM / 2.0, 0.0]
POINT_NEAR_CUT = [CUT_X_MM + SIDE_TOLERANCE_MM / 2.0, HEIGHT_MM / 2.0, 0.0]
PLANE_LABEL = "keep_cut_plane"
TARGET_LABEL = "keep_target"
CYLINDER_LABEL = "keep_cut_cylinder"
CYLINDER_RADIUS_MM = 5.0
CYLINDER_AXIS_X_MM = 20.0
CYLINDER_AXIS_Z_MM = 15.0
#: Step 3a: the cylinder axis runs along y at (x = 20, z = 15). The fill is
#: lifted to z = 15 (the axis height) so the cylinder cuts it along the two
#: straight lines x = 15 and x = 25: a 10 mm strip between them (200 mm2) and
#: 15 mm strips outside (300 mm2 each), so the regions differ in size.
CYL_INSIDE_AREA_MM2 = 2.0 * CYLINDER_RADIUS_MM * HEIGHT_MM  # 200
CYL_OUTSIDE_AREA_MM2 = (CYLINDER_AXIS_X_MM - CYLINDER_RADIUS_MM) * HEIGHT_MM  # 300 (x < 15)
CYL_POINT_INSIDE = [CYLINDER_AXIS_X_MM, HEIGHT_MM / 2.0, CYLINDER_AXIS_Z_MM]  # (20, 10, 15)
CYL_POINT_OUTSIDE = [
    CYLINDER_AXIS_X_MM - CYLINDER_RADIUS_MM - 2.5,
    HEIGHT_MM / 2.0,
    CYLINDER_AXIS_Z_MM,
]  # (12.5, 10, 15)


def base_plan(plane_flip: bool = False) -> list[dict]:
    """40x20 fill on the default sketch plane plus the datum plane x = 10."""
    return [
        {
            "op": "sketch",
            "label": "keep_profile",
            "entities": [
                {"type": "rectangle", "name": "rect", "min": [0, 0], "max": [WIDTH_MM, HEIGHT_MM]}
            ],
        },
        {"op": "surface_fill", "label": TARGET_LABEL, "sketch": "keep_profile"},
        {
            "op": "datum_plane",
            "label": PLANE_LABEL,
            "reference": {"kind": "datum_plane", "axis": "x", "offset": 0},
            "offset": CUT_X_MM,
            "flip": plane_flip,
        },
    ]


def trim_op(point: list[float], label: str = "keep_trim", tool: dict | None = None) -> dict:
    return {
        "op": "surface_trim",
        "label": label,
        "target": {"kind": "quilt_feature", "label": TARGET_LABEL},
        "tool": tool or {"kind": "datum_plane", "label": PLANE_LABEL},
        "keep_near_point": point,
    }


def plane_plan(point: list[float], plane_flip: bool = False) -> list[dict]:
    return [*base_plan(plane_flip), trim_op(point)]


def cylinder_plan(point: list[float]) -> list[dict]:
    """Step 3a: a single-face cylinder quilt cuts the fill along x = 15 / x = 25.

    The two section sketches lie on YZ planes at y = 0 and y = 20, so the loft
    axis is parallel to y and the cylinder crosses the fill at z = 15 as two
    straight lines. A point at x = 20 is between them; a point at x = 12.5 is
    in the x < 15 strip.
    """

    def section(label: str, y_mm: float) -> dict:
        return {
            "op": "sketch",
            "label": label,
            "plane": "YZ",
            "offset": y_mm,
            "entities": [
                {
                    "type": "circle",
                    "name": "circle",
                    "center": [CYLINDER_AXIS_Z_MM, CYLINDER_AXIS_X_MM],
                    "radius": CYLINDER_RADIUS_MM,
                }
            ],
        }

    return [
        {
            "op": "sketch",
            "label": "keep_cyl_profile",
            "plane": "XY",
            "offset": CYLINDER_AXIS_Z_MM,
            "entities": [
                {"type": "rectangle", "name": "rect", "min": [0, 0], "max": [WIDTH_MM, HEIGHT_MM]}
            ],
        },
        {"op": "surface_fill", "label": TARGET_LABEL, "sketch": "keep_cyl_profile"},
        section("keep_cyl_section_a", 0.0),
        section("keep_cyl_section_b", HEIGHT_MM),
        {
            "op": "surface_loft",
            "label": CYLINDER_LABEL,
            "sections": ["keep_cyl_section_a", "keep_cyl_section_b"],
        },
        trim_op(point, tool={"kind": "quilt_feature", "label": CYLINDER_LABEL}),
    ]


def case_offline() -> dict:
    from creo_mechdog.job_projection import SURFACE_TRIM_KEYS
    from creo_mechdog.schema import validate_operations

    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: dict | None = None) -> None:
        checks.append({"check": name, "ok": bool(ok), **({"detail": detail} if detail else {})})

    validate_operations(plane_plan(POINT_SMALL))
    validate_operations(plane_plan(POINT_LARGE, plane_flip=True))
    validate_operations(cylinder_plan(CYL_POINT_INSIDE))
    check("offline_plans_validate", True)
    both = dict(trim_op(POINT_SMALL), keep_side="one")
    try:
        validate_operations([*base_plan(), both])
        refused = False
    except ValueError:
        refused = True
    check("offline_both_side_and_point_refused", refused)
    for key in ("keep_near_point", "retained_area_mm2", "retained_area_status"):
        check(f"offline_projection_keeps_{key}", key in SURFACE_TRIM_KEYS)
    source = (ROOT / "native" / "surface_trim.cpp").read_text(encoding="utf-8")
    check("offline_native_decides_side_from_point", "mechdog::keep_side_for" in source)
    check("offline_native_refuses_on_cut_point", "无法判断保留侧" in source)
    check("offline_native_verifies_projection_kept", "kept the opposite side" in source)
    passed = all(item["ok"] for item in checks)
    return {"mode": "offline", "passed": passed, "checks": checks}


async def submit_with_wait(client, plan: list[dict], budget_seconds: int = 180) -> dict:
    """Submit, retrying only while the channel answers busy (FEAT-101 pattern)."""
    deadline = time.monotonic() + budget_seconds
    while True:
        state = await harness.submit(client, plan)
        if state.get("status") != "refused" or "busy" not in str(state.get("message")):
            return state
        if time.monotonic() >= deadline:
            return state
        await asyncio.sleep(2)


def area_of(state: dict) -> float | None:
    value = harness.operation_of(state, "surface_trim").get("retained_area_mm2")
    return float(value) if isinstance(value, (int, float)) else None


def block_of(state: dict) -> dict:
    return harness.operation_of(state, "surface_trim").get("keep_near_point") or {}


def within(value: float | None, expected: float) -> bool:
    return value is not None and abs(value - expected) <= AREA_TOLERANCE_MM2


async def case_live(step: str) -> dict:
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    checks: list[dict[str, Any]] = []
    jobs: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: dict | None = None) -> None:
        checks.append({"check": name, "ok": bool(ok), **({"detail": detail} if detail else {})})

    def remember(state: dict) -> None:
        jobs.append(
            {
                "job_id": state.get("job_id"),
                "status": state.get("status"),
                "model_id": state.get("model_id"),
                "revision": state.get("revision"),
                "message": str(state.get("message"))[:300],
            }
        )

    async with Client(
        StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")], cwd=str(ROOT))
    ) as client:
        started = await harness.wait_ready(client)
        check("session_ready", bool(started.get("connected")), {"state": started.get("state")})
        if not started.get("connected"):
            return {"mode": "live", "step": step, "passed": False, "checks": checks, "jobs": jobs}

        capabilities = await harness.call_tool(client, "creo_capabilities", {})
        check(
            "surface_trim_published",
            "surface_trim" in (capabilities.get("operations") or []),
            {"operations_sample": sorted(capabilities.get("operations") or [])[:5]},
        )
        server_info = await harness.call_tool(client, "creo_server_info", {})
        runtime = await harness.call_tool(
            client, "creo_capabilities", {"detail": "full", "section": "runtime"}
        )
        # The runtime section is paged as {key, value} entries.
        runtime_info = {
            str(entry.get("key")): entry.get("value")
            for entry in (runtime.get("entries") or [])
            if isinstance(entry, dict)
        }
        check(
            "native_source_current",
            str(runtime_info.get("code_root") or "").lower() == str(ROOT).lower()
            and runtime_info.get("source_changed_since_startup") in (False, "false", "False", None),
            {
                "code_root": runtime_info.get("code_root"),
                "source_changed_since_startup": runtime_info.get("source_changed_since_startup"),
            },
        )

        if step in ("1", "all"):
            # Normal group: the same board, the same knife, only the point moves.
            small = await submit_with_wait(client, plane_plan(POINT_SMALL))
            remember(small)
            check(
                "small_job_succeeded",
                small.get("status") == "succeeded",
                {"status": small.get("status"), "message": str(small.get("message"))[:400]},
            )
            block = block_of(small)
            check(
                "small_keeps_the_x_lt_10_side",
                within(area_of(small), AREA_SMALL_MM2) and block.get("projection_kept") is True,
                {"retained_area_mm2": area_of(small), "block": block},
            )
            check("small_saved_reloaded_and_verified", harness.saved_verified(small))

            large = await submit_with_wait(client, plane_plan(POINT_LARGE))
            remember(large)
            check(
                "large_job_succeeded",
                large.get("status") == "succeeded",
                {"status": large.get("status"), "message": str(large.get("message"))[:400]},
            )
            block_large = block_of(large)
            check(
                "large_keeps_the_x_gt_10_side",
                within(area_of(large), AREA_LARGE_MM2)
                and block_large.get("projection_kept") is True,
                {"retained_area_mm2": area_of(large), "block": block_large},
            )
            check("large_saved_reloaded_and_verified", harness.saved_verified(large))

            # Flipped group: the plane normal reverses, the point does not move,
            # so the region must not move either.
            flipped = await submit_with_wait(client, plane_plan(POINT_SMALL, plane_flip=True))
            remember(flipped)
            check(
                "flipped_job_succeeded",
                flipped.get("status") == "succeeded",
                {"status": flipped.get("status"), "message": str(flipped.get("message"))[:400]},
            )
            block_flipped = block_of(flipped)
            check(
                "flipped_keeps_the_same_region",
                within(area_of(flipped), AREA_SMALL_MM2)
                and block_flipped.get("projection_kept") is True,
                {"retained_area_mm2": area_of(flipped), "block": block_flipped},
            )
            check(
                "flipped_decision_is_the_other_flag",
                block_flipped.get("decided_keep_side") in ("one", "two")
                and block_flipped.get("decided_keep_side") != block.get("decided_keep_side"),
                {
                    "normal": block.get("decided_keep_side"),
                    "flipped": block_flipped.get("decided_keep_side"),
                },
            )
            check("flipped_saved_reloaded_and_verified", harness.saved_verified(flipped))

            # On-cut group: a projection on the cut line names no side. The
            # refusal must leave the model untouched.
            for name, point in (("on_cut", POINT_ON_CUT), ("near_cut", POINT_NEAR_CUT)):
                before = await harness.call_tool(
                    client, "creo_inspect_model", {"model_id": "default", "detail": "compact"}
                )
                refused = await submit_with_wait(client, plane_plan(point))
                remember(refused)
                message = str(refused.get("message"))
                check(
                    f"{name}_refused",
                    refused.get("status") == "failed" and "无法判断保留侧" in message,
                    {"status": refused.get("status"), "message": message[:500]},
                )
                after_job = (
                    await harness.call_tool(
                        client,
                        "creo_get_job",
                        {"job_id": refused.get("job_id"), "detail": "compact"},
                    )
                    if refused.get("job_id")
                    else {}
                )
                after_model = await harness.call_tool(
                    client, "creo_inspect_model", {"model_id": "default", "detail": "compact"}
                )
                check(
                    f"{name}_model_untouched",
                    (
                        before.get("revision") is not None
                        and after_model.get("revision") == before.get("revision")
                    )
                    or (after_job.get("revision") == before.get("revision")),
                    {
                        "before": before.get("revision"),
                        "after_model": after_model.get("revision"),
                        "after_job": after_job.get("revision"),
                    },
                )

        if step in ("3a", "all"):
            inside = await submit_with_wait(client, cylinder_plan(CYL_POINT_INSIDE))
            remember(inside)
            check(
                "cylinder_inside_job_succeeded",
                inside.get("status") == "succeeded",
                {"status": inside.get("status"), "message": str(inside.get("message"))[:400]},
            )
            block = block_of(inside)
            check(
                "cylinder_inside_keeps_between_the_lines",
                within(area_of(inside), CYL_INSIDE_AREA_MM2)
                and block.get("projection_kept") is True
                and block.get("side_basis") == "tool_quilt_face_normal",
                {"retained_area_mm2": area_of(inside), "block": block},
            )
            check("cylinder_inside_saved_reloaded_and_verified", harness.saved_verified(inside))

            outside = await submit_with_wait(client, cylinder_plan(CYL_POINT_OUTSIDE))
            remember(outside)
            check(
                "cylinder_outside_job_succeeded",
                outside.get("status") == "succeeded",
                {"status": outside.get("status"), "message": str(outside.get("message"))[:400]},
            )
            block = block_of(outside)
            check(
                "cylinder_outside_keeps_the_x_lt_15_strip",
                within(area_of(outside), CYL_OUTSIDE_AREA_MM2)
                and block.get("projection_kept") is True,
                {"retained_area_mm2": area_of(outside), "block": block},
            )
            check("cylinder_outside_saved_reloaded_and_verified", harness.saved_verified(outside))

        passed = all(item["ok"] for item in checks)
        return {
            "mode": "live",
            "step": step,
            "passed": passed,
            "checks": checks,
            "jobs": jobs,
            "environment": {
                "server_version": server_info.get("version"),
                "creo_root": server_info.get("creo_root"),
                "creo_version": runtime_info.get("creo_version"),
                "code_root": runtime_info.get("code_root"),
                "server_entry": runtime_info.get("server_entry"),
                "python_executable": runtime_info.get("python_executable"),
            },
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-session-usable", action="store_true")
    parser.add_argument("--step", default="1", choices=["1", "3a", "all"])
    args = parser.parse_args(argv)
    if args.live and not args.confirm_session_usable:
        parser.error("--live requires --confirm-session-usable")
    result = asyncio.run(case_live(args.step)) if args.live else case_offline()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    out = ROOT / "build" / "evidence" / f"feat102_{args.step}_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {"mode": result["mode"], "passed": result["passed"], "report": str(out)},
            ensure_ascii=False,
        )
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
