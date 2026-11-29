"""BUG-207 / BUG-101 / BUG-203 live acceptance for the 0.50 series dispatch (card C).

Developer evidence through the public stdio MCP tools of *this* checkout. The
server is started from this worktree with ``PYTHONPATH=src`` so the worker it
builds and the bridge it runs are the code under test; nothing here edits
``src/`` or ``native/``.

Cases (each one is a fresh ``creo_new_part`` + ``creo_execute_plan``):

* ``hull_*``  the report's hull-like contour (3 lines + 4 arcs, R16076 bow,
  R0.1 stern rounds, 81500 mm long) in four variants: exact/gap closure x
  coordinates/auto dimensioning.
* ``hull_r*`` single-variable controls: the same contour with the stern round
  radius changed only.
* ``s*``      small-scale mixed-arc controls: rectangle, slot, big+small arcs,
  reversed arc, point contact, open gap.
* ``gear10``  BUG-203 external positive control (explicit snap_endpoints).

Run:
    PYTHONPATH=src .venv/Scripts/python.exe -m tools.test_feedback0510_sketch_live --case hull
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__" and not __package__:
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "tools.test_feedback0510_sketch_live", *sys.argv[1:]], cwd=ROOT
        )
    )

from tools.test_feedback0490_live import Checks, Probe  # noqa: E402

OUT_DIR = ROOT / "build/evidence_0510_dispatch/c"
PLAN_DIR = OUT_DIR / "plans"

BOW_R = 16076.086957
TIP = (81500.0, 0.0)
HALF_BEAM = 6900.0
BOW_TAN_X = 79943.91896066496
STERN_X = -4100.0
TAN_DEG = 25.417367005008828


def line(name, start, end):
    return {"type": "line", "name": name, "start": list(start), "end": list(end)}


def arc(name, center, radius, start_angle, end_angle, direction):
    return {
        "type": "arc",
        "name": name,
        "center": list(center),
        "radius": radius,
        "start_angle": start_angle,
        "end_angle": end_angle,
        "dir": direction,
    }


def hull_entities(stern_r=0.1, tip_gap=0.0, stern_up_dir=1):
    """Report-five U1 contour; ``tip_gap`` moves the upper bow end off the tip.

    ``stern_up_dir`` is kept at the report's ``1`` by default: with the arc
    convention the other three arcs use, CCW from 180 to 90 sweeps 270 degrees
    through the plate interior (a notch), so the value is a controlled variable.
    """
    cx = TIP[0] - BOW_R
    tip_up = (TIP[0] + tip_gap, TIP[1])
    r = stern_r
    return [
        line("l_side_up", (STERN_X + r, HALF_BEAM), (BOW_TAN_X, HALF_BEAM)),
        arc(
            "a_bow_up", (cx, 0.0), BOW_R, TAN_DEG, math.degrees(math.atan2(0.0, tip_up[0] - cx)), -1
        ),
        arc("a_bow_lo", (cx, 0.0), BOW_R, 360.0 - TAN_DEG, 360.0, 1),
        line("l_side_lo", (BOW_TAN_X, -HALF_BEAM), (STERN_X + r, -HALF_BEAM)),
        arc("a_stern_lo", (STERN_X + r, -HALF_BEAM + r), r, 270.0, 180.0, -1),
        line("l_stern", (STERN_X, -HALF_BEAM + r), (STERN_X, HALF_BEAM - r)),
        arc("a_stern_up", (STERN_X + r, HALF_BEAM - r), r, 180.0, 90.0, stern_up_dir),
    ]


def polyline_area(points) -> float:
    total = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        total += x0 * y1 - x1 * y0
    return abs(total) / 2.0


def hull_area(stern_r, stern_up_dir, tip_gap=0.0, n=20000) -> float:
    """Analytic outline area of the hull sample (arcs sampled as fine chords)."""
    points: list[tuple[float, float]] = []
    for ent in hull_entities(stern_r, tip_gap, stern_up_dir):
        if ent["type"] == "line":
            seg = [tuple(ent["start"]), tuple(ent["end"])]
        else:
            (cx, cy), r = ent["center"], ent["radius"]
            a0, a1, d = ent["start_angle"], ent["end_angle"], ent["dir"]
            if d > 0 and a1 < a0:
                a1 += 360.0
            if d < 0 and a1 > a0:
                a1 -= 360.0
            seg = [
                (
                    cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                    cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
                )
                for i in range(n + 1)
            ]
        # Entities close a loop but are not guaranteed to be listed head-to-tail
        # (the report's a_bow_lo runs tip -> side while the loop arrives at the
        # tip), so each segment is flipped when its start is not the current end.
        if points and math.hypot(seg[0][0] - points[-1][0], seg[0][1] - points[-1][1]) > math.hypot(
            seg[-1][0] - points[-1][0], seg[-1][1] - points[-1][1]
        ):
            seg.reverse()
        points.extend(seg if not points else seg[1:])
    return polyline_area(points)


def hull_plan(label, dimensioning, **kwargs):
    return [
        {
            "op": "sketch",
            "label": f"{label}_sk",
            "plane": "XY",
            "dimensioning": dimensioning,
            "entities": hull_entities(**kwargs),
        },
        {
            "op": "extrude",
            "label": f"{label}_ex",
            "sketch": f"{label}_sk",
            "depth": 6600.0,
            "mode": "add",
            "direction": "positive",
            "depth_type": "blind",
        },
    ]


def small_plan(label, entities, depth=5.0, dimensioning="auto", **sketch_extra):
    sk = {
        "op": "sketch",
        "label": f"{label}_sk",
        "plane": "XY",
        "dimensioning": dimensioning,
        "entities": entities,
        **sketch_extra,
    }
    ex = {
        "op": "extrude",
        "label": f"{label}_ex",
        "sketch": f"{label}_sk",
        "depth": depth,
        "mode": "add",
        "direction": "positive",
        "depth_type": "blind",
    }
    return [sk, ex]


def mixed_entities(gap=0.0, reverse_big=False):
    """Closed 30x20 plate outline whose top edge is a big R50 sag and whose
    left corners carry R1.5 rounds (small arc next to a big arc next to lines).
    ``gap`` opens the upper-right tangent joint by ``gap`` mm.
    """
    r = 1.5
    ents = [
        line("l_bottom", (r, 0.0), (30.0 - r, 0.0)),
        arc("a_br", (30.0 - r, r), r, 270.0, 360.0, 1),
        line("l_right", (30.0, r), (30.0, 12.0)),
    ]
    cx, cy, R = 15.0, 12.0 - math.sqrt(50.0**2 - 15.0**2), 50.0
    a_right = math.degrees(math.atan2(12.0 - cy, 30.0 - cx))
    a_left = 180.0 - a_right
    ents.append(arc("a_top", (cx, cy), R, a_right, a_left, 1 if not reverse_big else -1))
    ents.append(line("l_left", (0.0 + gap, 12.0), (0.0, r)))
    ents.append(arc("a_tl", (r, r), r, 180.0, 270.0, -1))
    return ents


def slot_entities(length=30.0, radius=5.0):
    """Closed obround: top line, right half arc (CW), bottom line, left half arc (CW)."""
    c = (length - 2 * radius) / 2.0
    return [
        line("l_top", (-c, radius), (c, radius)),
        arc("a_right", (c, 0.0), radius, 90.0, 270.0, -1),
        line("l_bottom", (c, -radius), (-c, -radius)),
        arc("a_left", (-c, 0.0), radius, 270.0, 90.0, -1),
    ]


def rectangle_entities():
    return [
        line("l1", (0.0, 0.0), (10.0, 0.0)),
        line("l2", (10.0, 0.0), (10.0, 10.0)),
        line("l3", (10.0, 10.0), (0.0, 10.0)),
        line("l4", (0.0, 10.0), (0.0, 0.0)),
    ]


def point_contact_entities():
    """Two closed loops touching at one point (two circles at the origin)."""
    return [
        {"type": "circle", "name": "c1", "center": [-5.0, 0.0], "radius": 5.0},
        {"type": "circle", "name": "c2", "center": [5.0, 0.0], "radius": 5.0},
    ]


CASES: dict[str, dict] = {}


def case(name, plan, *, expect="succeeded", volume=None, note="", **extra):
    CASES[name] = {
        "plan": plan,
        "expect": expect,
        "volume": volume,
        "note": note,
        **extra,
    }


case(
    "hull_v1_exact_coordinates",
    hull_plan("hull_v1", "coordinates"),
    note="report U1, exact closure, coordinates",
)
case(
    "hull_v2_gap_coordinates",
    hull_plan("hull_v2", "coordinates", tip_gap=2.78e-7),
    note="tip gap 2.78e-7, coordinates",
)
case(
    "hull_v3_exact_auto",
    hull_plan("hull_v3", "auto"),
    note="report U1, exact closure, auto (default)",
)
case(
    "hull_v4_gap_auto", hull_plan("hull_v4", "auto", tip_gap=2.78e-7), note="tip gap 2.78e-7, auto"
)
case(
    "hull_r10_auto",
    hull_plan("hull_r10", "auto", stern_r=10.0),
    volume=hull_area(10.0, 1) * 6600.0,
    note="single variable: stern round R0.1 -> R10 (report's 270-degree a_stern_up kept)",
)
case(
    "hull_r100_auto",
    hull_plan("hull_r100", "auto", stern_r=100.0),
    volume=hull_area(100.0, 1) * 6600.0,
    note="single variable: stern round R0.1 -> R100 (a_stern_up kept)",
)
case(
    "hull_r1_auto",
    hull_plan("hull_r1", "auto", stern_r=1.0),
    volume=hull_area(1.0, 1) * 6600.0,
    note="single variable: stern round R0.1 -> R1 (a_stern_up kept)",
)
case(
    "hull_r100_coordinates",
    hull_plan("hull_r100c", "coordinates", stern_r=100.0),
    volume=hull_area(100.0, 1) * 6600.0,
    note="R100 control in coordinates mode",
)
case(
    "hull_v5_r01_dirfix_auto",
    hull_plan("hull_v5", "auto", stern_up_dir=-1),
    note="single variable: a_stern_up dir 1 -> -1 (true 90-degree round), R0.1, auto",
)
case(
    "hull_v6_r01_dirfix_coordinates",
    hull_plan("hull_v6", "coordinates", stern_up_dir=-1),
    note="a_stern_up dir -1, R0.1, coordinates",
)
case(
    "hull_v7_r01_dirfix_gap_auto",
    hull_plan("hull_v7", "auto", stern_up_dir=-1, tip_gap=2.78e-7),
    note="a_stern_up dir -1, R0.1, tip gap 2.78e-7, auto",
)

case("s1_rectangle", small_plan("s1", rectangle_entities(), depth=5.0), volume=500.0)
case("s2_slot", small_plan("s2", slot_entities(), depth=5.0), volume=5.0 * (200.0 + math.pi * 25.0))
case("s3_mixed_exact_auto", small_plan("s3", mixed_entities(), depth=5.0), volume=None)
case("s4_mixed_gap_auto", small_plan("s4", mixed_entities(gap=2.78e-7), depth=5.0))
case(
    "s5_mixed_gap_coordinates",
    small_plan("s5", mixed_entities(gap=2.78e-7), depth=5.0, dimensioning="coordinates"),
    expect=None,
    note="2.78e-7 gap in coordinates mode: recorded (admission or job), not asserted",
)
case(
    "s5a_mixed_gap_coordinates_snap",
    small_plan(
        "s5a",
        mixed_entities(gap=2.78e-7),
        depth=5.0,
        dimensioning="coordinates",
        snap_endpoints=True,
    ),
    volume=1990.7587110551456,
    note="same gap, coordinates + snap_endpoints",
)
case(
    "s5b_mixed_gap_coordinates_weld",
    small_plan(
        "s5b",
        mixed_entities(gap=2.78e-7),
        depth=5.0,
        dimensioning="coordinates",
        endpoint_policy="weld",
    ),
    expect=None,
    note="same gap, coordinates + endpoint_policy=weld: recorded",
)
case(
    "s6_mixed_arc_reversed",
    small_plan("s6", mixed_entities(reverse_big=True), depth=5.0),
    expect=None,
    note="big arc swept the long way (325 deg): still one closed lens-shaped contour, recorded",
)
case(
    "s7_point_contact",
    small_plan("s7", point_contact_entities(), depth=5.0),
    expect="admission_rejected",
    note="counter-example: two loops touching at one point is refused before a job",
)
case(
    "s8_gap_5e-4",
    small_plan("s8", mixed_entities(gap=5e-4), depth=5.0),
    expect=None,
    note="open gap 5e-4 mm: recorded",
)
# BUG-203 external positive control: the repository gear10 fixture (10 closed
# 4-arc contours, 8.215e-7 mm seam) with the explicit snap the report used.
from tools.test_feedback0490_live import weld_plan  # noqa: E402

case(
    "gear10_snap",
    weld_plan(gap_mm=8.215e-7, snap_endpoints=True, max_endpoint_move_mm=0.01),
    volume=184.9802956,
    note="BUG-203 external positive control (snap 40 pairs), volume from report f34b8788",
)
case(
    "gear10_nosnap",
    weld_plan(gap_mm=8.215e-7),
    volume=184.9802956,
    note="same contour without snap: the auto-mode 1e-4 mm epsilon closes the 8.215e-7 "
    "seam natively (measured 2026-11-29, identical volume)",
)

GROUPS = {
    "hull": [n for n in CASES if n.startswith("hull_")],
    "controls": [n for n in CASES if n.startswith(("hull_r", "hull_noround"))],
    "small": [n for n in CASES if n.startswith("s")],
    "gear10": [n for n in CASES if n.startswith("gear10")],
    "all": list(CASES),
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_state() -> dict:
    def run(*args):
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()

    return {
        "commit": run("rev-parse", "HEAD"),
        "branch": run("rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(run("status", "--porcelain")),
        "native_generic_cpp_sha256": sha256_text(
            (ROOT / "native/generic.cpp").read_bytes().decode("utf-8", "replace")
        ),
    }


def native_log(job_id: str) -> str:
    path = ROOT / "jobs" / job_id / "native.log"
    if not path.is_file():
        return ""
    return path.read_bytes()[-12000:].decode("utf-8", errors="replace")


def find_volumes(obj, depth=0):
    """Every numeric ``volume_mm3`` below ``obj`` (receipt layouts nest it)."""
    found: list[float] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key == "volume_mm3" and isinstance(value, (int, float)):
                found.append(float(value))
            elif isinstance(value, dict | list) and depth < 8:
                found.extend(find_volumes(value, depth + 1))
    elif isinstance(obj, list):
        for value in obj[:60]:
            if isinstance(value, dict | list) and depth < 8:
                found.extend(find_volumes(value, depth + 1))
    return found


async def run_case(probe: Probe, checks: Checks, report: dict, name: str, tag: str) -> None:
    spec = CASES[name]
    plan_path = PLAN_DIR / f"{name}.json"
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(spec["plan"], indent=1) + "\n", encoding="utf-8", newline="\n")
    state = await probe.wait_startup()
    if state.get("state") != "ready":
        raise RuntimeError(f"startup state {state.get('state')!r}: {state.get('message')}")
    # creo_new_part is itself an accepted job; poll it to a terminal state before
    # the plan, otherwise the plan is refused as toolkit_busy (recorded, not retried).
    # A model name that already exists in the Creo session is refused by the
    # native side (a failed plan leaves the empty part in the session), so every
    # run stamps its tag and the wall clock into the name.
    stamp = time.strftime("%H%M%S")
    part = await probe.job(
        "creo_new_part",
        {"model_name": f"{name[:15]}_{tag}_{stamp}"[:28]},
        f"{name}/new_part",
        allow_failure=True,
    )
    model_id = part.get("model_id")
    if part.get("status") != "succeeded":
        report.setdefault("cases", []).append(
            {
                "case": name,
                "note": spec["note"],
                "new_part": part.get("status"),
                "job_id": part.get("job_id"),
            }
        )
        probe.save()
        checks.add(f"{name}: creo_new_part succeeded", False, part.get("status"))
        return
    entry = await probe.job(
        "creo_execute_plan",
        {"plan_file": str(plan_path), "response_detail": "compact"},
        name,
        allow_failure=True,
    )
    if not entry.get("job_id"):
        # Refused before a job (plan validation); nothing was submitted.
        report.setdefault("cases", []).append(
            {
                "case": name,
                "note": spec["note"],
                "expect": spec["expect"],
                "job_id": None,
                "status": "admission_rejected",
                "admission_message": entry.get("error_text"),
            }
        )
        probe.save()
        refused_expected = spec["expect"] == "admission_rejected"
        checks.add(
            f"{name}: {'refused' if refused_expected else 'not refused'} at admission",
            refused_expected,
            (entry.get("error_text") or "")[:300],
        )
        return
    terminal = entry.get("terminal") or {}
    status = terminal.get("status")
    full = await probe.ok("creo_get_job", {"job_id": entry["job_id"], "detail": "full"})
    payload = full.get("result") or {}
    # ``operations`` at the top of the full view is the normalized input; the
    # per-operation receipts (solver, volumes, arc geometry) live under result.
    # Large results are paged out of the full view, so fall back to the native
    # result file of the same job (read-only).
    if not isinstance(payload.get("operations"), list) or not payload["operations"]:
        native_file = ROOT / "jobs" / entry["job_id"] / "native_result.json"
        if native_file.is_file():
            payload = json.loads(native_file.read_text(encoding="utf-8")) | {
                k: v for k, v in payload.items() if k in ("failed_operation", "failed_toolkit_call")
            }
    ops = payload.get("operations") or []
    failed = payload.get("failed_operation") or {}
    solver = failed.get("solver")
    if not solver:
        for op in ops:
            if op.get("op") == "sketch" and isinstance(op.get("solver"), dict):
                solver = op["solver"]
    volumes = []
    for op in ops:
        if op.get("op") == "extrude":
            delta = op.get("material_delta_mm3")
            volumes.append(
                delta if isinstance(delta, int | float) else (find_volumes(op) or [None])[-1]
            )
    if not volumes:
        volumes = find_volumes(payload)[-1:]
    log = native_log(entry["job_id"])
    (PLAN_DIR / f"{name}.native.log").write_text(log, encoding="utf-8", newline="\n")
    inspection = payload.get("inspection") or {}
    record = {
        "case": name,
        "note": spec["note"],
        "expect": spec["expect"],
        "job_id": entry["job_id"],
        "model_id": model_id,
        "status": status,
        "message": terminal.get("message"),
        "solver": solver,
        "failed_toolkit_call": payload.get("failed_toolkit_call"),
        "operation_status": [
            (op.get("op"), op.get("succeeded"), op.get("effect_status")) for op in ops
        ],
        "arc_geometry": [
            {
                "name": a.get("name"),
                "radius_mm": a.get("radius_mm"),
                "sweep_deg": a.get("sweep_deg"),
                "start_uv": a.get("start_uv"),
                "end_uv": a.get("end_uv"),
            }
            for op in ops
            if op.get("op") == "sketch"
            for a in (op.get("arc_geometry") or [])
        ],
        "bounding_box_mm": inspection.get("bounding_box_mm"),
        "volumes": volumes,
        "saved_file_reloaded_and_verified": terminal.get(
            "saved_file_reloaded_and_verified", payload.get("saved_file_reloaded_and_verified")
        ),
        "solver_log_lines": [
            ln
            for ln in log.splitlines()
            if (
                "SKETCH_" in ln
                or "SECTION_ERROR" in ln
                or "Autodimension" in ln
                or "CompleteFeature" in ln
                or "COORDINATE_" in ln
            )
        ],
    }
    report.setdefault("cases", []).append(record)
    probe.save()
    expect = spec["expect"]
    if expect == "succeeded":
        checks.add(f"{name}: succeeded", status == "succeeded", status)
    elif expect == "failed":
        checks.add(f"{name}: failed as designed", status == "failed", status)
    if spec.get("volume") is not None and status == "succeeded":
        got = volumes[0] if volumes else None
        checks.add(
            f"{name}: volume {spec['volume']}",
            got is not None and math.isclose(got, spec["volume"], rel_tol=1e-6, abs_tol=1e-6),
            got,
        )


async def main_async(args: argparse.Namespace) -> int:
    if args.tag == "run":
        args.tag = args.case
    names = GROUPS[args.case] if args.case in GROUPS else [args.case]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{args.tag}.json"
    report = {
        "source": git_state(),
        "cases": [],
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    checks = Checks(report)
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    # This driver owns its server for the whole run and waits for every terminal
    # state, so the runner may stay inside the driver's process tree instead of
    # being handed to Explorer (which would drop PYTHONPATH and import the
    # editable install of another checkout).
    env["MECHDOG_DISABLE_DESKTOP_DETACH"] = "1"
    report["server_env"] = {"PYTHONPATH": env["PYTHONPATH"], "MECHDOG_DISABLE_DESKTOP_DETACH": "1"}
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "server.py")], cwd=ROOT, env=env
    )
    status = "PASS"
    async with Client(params, read_timeout_seconds=180) as client:
        probe = Probe(client, report, out)
        try:
            for orphan in [item for item in (args.cancel_job or "").split(",") if item]:
                # Blocking record first, then the explicit cancel of a job this
                # driver abandoned (no runner, geometry_may_have_changed=false).
                state = await probe.ok("creo_get_job", {"job_id": orphan, "detail": "compact"})
                cancelled = await probe.ok("creo_cancel_job", {"job_id": orphan})
                report.setdefault("cancelled_jobs", []).append(
                    {"job_id": orphan, "status_before": state.get("status"), "cancel": cancelled}
                )
            for name in names:
                await run_case(probe, checks, report, name, args.tag)
                print(
                    json.dumps(
                        {
                            "case": name,
                            "status": report["cases"][-1]["status"],
                            "job": report["cases"][-1]["job_id"],
                        }
                    ),
                    flush=True,
                )
        except Exception as exc:  # noqa: BLE001 - evidence records the failure
            report["failure"] = repr(exc)
            print(json.dumps({"failure": repr(exc)[:500]}), flush=True)
            status = "ERROR"
    report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report["worker"] = {
        "path": str(ROOT / "build/creo_worker.exe"),
        "mtime": time.strftime(
            "%Y-%m-%dT%H:%M:%S", time.localtime((ROOT / "build/creo_worker.exe").stat().st_mtime)
        )
        if (ROOT / "build/creo_worker.exe").is_file()
        else None,
        "sha256": hashlib.sha256((ROOT / "build/creo_worker.exe").read_bytes()).hexdigest()
        if (ROOT / "build/creo_worker.exe").is_file()
        else None,
    }
    if status == "PASS":
        status = "PASS" if checks.passed() else "FAIL"
    report["status"] = status
    probe.save()
    print(
        json.dumps(
            {
                "status": status,
                "checks": [(c["check"], c["ok"]) for c in checks.items],
                "report": str(out),
            },
            ensure_ascii=False,
        ),
        flush=True,
    )
    return {"PASS": 0, "FAIL": 1, "ERROR": 2}[status]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case", default="hull", help="group name (hull/small/gear10/all) or one case name"
    )
    parser.add_argument(
        "--tag", default="run", help="evidence file tag (default: the case/group name)"
    )
    parser.add_argument(
        "--cancel-job", default="", help="comma separated job_ids abandoned by an earlier run"
    )
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main_async(parse_args())))
