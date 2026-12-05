"""Live acceptance probe for the direct P10-01/P10-02/P10-03 fixes.

Builds the P10 sheetmetal shape from the 2026-12-05 validation report through
MCP_CREO_MechDog and checks the three new routes:

* P10-01: a flange without an explicit relief keeps the adjacent same-side strip
  because the native default is the bend-end rip relief.
* P10-02: ``sheetmetal_bend`` with ``height`` turns the local free-edge line into
  the flange geometry in one call instead of leaving an unregenerated Bend.
* P10-03: ``sheetmetal_attached_wall`` merges the 5.5 x 6.35 x 2 boss into the
  existing sheetmetal body (same body count, measured volume delta).

This is a probe, not a release driver: it prints and stores one report for the
evidence log.
"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bridge  # noqa: E402
from creo_mechdog import generic_bridge as general  # noqa: E402
from tools.test_feedback0358_pattern_scope import wait_job  # noqa: E402

HALF_X = 22.325
HALF_Y = 20.5
BEND_Y = 14.15
NOTCH_HALF = 10.0
THICK = 2.0
BASE_PROFILE = [
    [-HALF_X, -HALF_Y],
    [HALF_X, -HALF_Y],
    [HALF_X, HALF_Y],
    [NOTCH_HALF, HALF_Y],
    [NOTCH_HALF, BEND_Y],
    [-NOTCH_HALF, BEND_Y],
    [-NOTCH_HALF, HALF_Y],
    [-HALF_X, HALF_Y],
]


def find_edge(edges, *, y, z, x_half):
    for edge in edges or []:
        start, end = edge.get("start"), edge.get("end")
        if not (isinstance(start, list) and isinstance(end, list)):
            continue
        if abs(start[1] - y) > 1e-3 or abs(end[1] - y) > 1e-3:
            continue
        if abs(start[2] - z) > 1e-3 or abs(end[2] - z) > 1e-3:
            continue
        if abs(abs(start[0] - end[0]) - 2 * x_half) > 1e-3:
            continue
        return edge
    return None


def top_surface(surfaces):
    candidates = []
    for surface in surfaces or []:
        normal, bbox = surface.get("normal"), surface.get("bbox")
        if not (isinstance(normal, list) and isinstance(bbox, list) and len(bbox) == 2):
            continue
        if abs(normal[0]) > 1e-6 or abs(normal[1]) > 1e-6 or abs(normal[2] - 1.0) > 1e-6:
            continue
        if abs(bbox[0][2]) > 1e-3 or abs(bbox[1][2]) > 1e-3:
            continue
        candidates.append(surface)
    return max(candidates, key=lambda s: s.get("area_mm2") or 0.0) if candidates else None


def native_of(job_id):
    path = ROOT / "jobs" / job_id / "native_result.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def run(tag, operations, *, model_name=None, model_id=None, model_type="sheetmetal", template=None):
    arguments = {}
    if model_id:
        arguments["model_id"] = model_id
        arguments["expected_revision"] = int(general.model_info(model_id)["revision"])
        arguments["model_type"] = model_type
    else:
        arguments["model_name"] = model_name
        arguments["model_type"] = model_type
        if template:
            arguments["template_name"] = template
    created = general.submit(operations, **arguments)
    record = wait_job(created["job_id"])
    return created, record, native_of(created["job_id"])


def make_base(tag, suffix):
    return run(
        tag,
        [
            {
                "op": "sheetmetal_planar_wall",
                "label": "base",
                "plane": "XY",
                "thickness": THICK,
                "direction": "negative",
                "profile": BASE_PROFILE,
            }
        ],
        model_name=f"p10fix_{tag}_{suffix}",
        template="mmns_part_sheetmetal_abs.prt",
    )


def main():
    session = bridge.session_status(connect_timeout_seconds=15)
    assert session["connected"], session
    suffix = uuid.uuid4().hex[:6]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    report_dir = ROOT / "build" / "p10_direct_fixes" / f"{stamp}_{suffix}"
    report_dir.mkdir(parents=True, exist_ok=True)
    report = {"suffix": suffix, "checks": []}
    print(f"session={session.get('version')} suffix={suffix}")

    def check(name, passed, detail, evidence=None):
        entry = {"name": name, "passed": bool(passed), "detail": detail}
        if evidence is not None:
            entry["evidence"] = evidence
        report["checks"].append(entry)
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")
        return passed

    # P10-01: the notch-bottom flange with the default relief.
    created, record, native = make_base("p1001", suffix)
    model_id = created["model_id"]
    edge = find_edge(
        (native.get("inspection") or {}).get("edges"), y=BEND_Y, z=0.0, x_half=NOTCH_HALF
    )
    p1001 = {"status": record["status"], "message": record.get("message"), "edge": edge}
    if record["status"] == "succeeded" and edge:
        _, flange_record, flange_native = run(
            "p1001_flange",
            [
                {
                    "op": "sheetmetal_flange",
                    "label": "lip",
                    "edge": {"kind": "edge", "id": edge["id"]},
                    "height": 30.0,
                    "angle": 90.0,
                    "radius": 0.5,
                    "flip": False,
                    "y_factor": 0.5,
                }
            ],
            model_id=model_id,
        )
        alias = (flange_native.get("aliases") or {}).get("lip") or {}
        adjacent = alias.get("adjacent_material") or {}
        box = (flange_native.get("inspection") or {}).get("bounding_box_mm") or {}
        size = box.get("size") or []
        p1001.update(
            {
                "flange_status": flange_record["status"],
                "flange_message": flange_record.get("message"),
                "auto_relief": alias.get("auto_relief"),
                "relief": alias.get("relief"),
                "adjacent_material": adjacent,
                "box_size": size,
                "volume_mm3": (flange_native.get("inspection") or {}).get("volume_mm3"),
            }
        )
        check(
            "p10_01_flange_succeeded",
            flange_record["status"] == "succeeded",
            flange_record.get("message"),
            p1001,
        )
        check(
            "p10_01_auto_relief_rip",
            alias.get("auto_relief") == {"type": "rip", "ends": "both"},
            alias.get("auto_relief"),
            p1001,
        )
        check(
            "p10_01_adjacent_material_kept",
            adjacent.get("status") == "none",
            adjacent.get("status"),
            p1001,
        )
        check("p10_01_y_envelope_kept", len(size) == 3 and abs(size[1] - 41.0) < 0.01, size, p1001)
    report["p10_01"] = p1001

    # P10-02: the same local line through sheetmetal_bend height=30.
    created, record, native = make_base("p1002", suffix)
    model_id = created["model_id"]
    surface = top_surface((native.get("inspection") or {}).get("surfaces"))
    edge = find_edge(
        (native.get("inspection") or {}).get("edges"), y=BEND_Y, z=0.0, x_half=NOTCH_HALF
    )
    p1002 = {
        "status": record["status"],
        "message": record.get("message"),
        "surface": surface,
        "edge": edge,
    }
    if record["status"] == "succeeded" and surface and edge:
        _, sketch_record, _ = run(
            "p1002_sketch",
            [
                {
                    "op": "sketch",
                    "label": f"bendline_{suffix}",
                    "plane": {
                        "reference": {"kind": "surface", "id": surface["id"]},
                        "origin": [0.0, 0.0, 0.0],
                        "u_axis": [1.0, 0.0, 0.0],
                        "v_axis": [0.0, 1.0, 0.0],
                    },
                    "entities": [
                        {
                            "type": "line",
                            "name": "fold",
                            "start": [-NOTCH_HALF, BEND_Y],
                            "end": [NOTCH_HALF, BEND_Y],
                        }
                    ],
                }
            ],
            model_id=model_id,
        )
        p1002["sketch_status"] = sketch_record["status"]
        if sketch_record["status"] == "succeeded":
            _, bend_record, bend_native = run(
                "p1002_bend",
                [
                    {
                        "op": "sheetmetal_bend",
                        "label": "ear",
                        "sketch": f"bendline_{suffix}",
                        "surface": {"kind": "surface", "id": surface["id"]},
                        "angle_deg": 90.0,
                        "radius": 0.5,
                        "height": 30.0,
                    }
                ],
                model_id=model_id,
            )
            operation = (bend_native.get("operations") or [{}])[0]
            alias = (bend_native.get("aliases") or {}).get("ear") or {}
            box = (bend_native.get("inspection") or {}).get("bounding_box_mm") or {}
            size = box.get("size") or []
            p1002.update(
                {
                    "bend_status": bend_record["status"],
                    "bend_message": bend_record.get("message"),
                    "operation": operation,
                    "alias_op": alias.get("op"),
                    "adjacent_material": alias.get("adjacent_material"),
                    "box_size": size,
                    "volume_mm3": (bend_native.get("inspection") or {}).get("volume_mm3"),
                }
            )
            check(
                "p10_02_bend_succeeded",
                bend_record["status"] == "succeeded",
                bend_record.get("message"),
                p1002,
            )
            check(
                "p10_02_route_flange_on_free_edge",
                operation.get("route") == "flange_on_free_edge",
                operation.get("route"),
                p1002,
            )
            check(
                "p10_02_flange_alias",
                alias.get("op") == "sheetmetal_flange",
                alias.get("op"),
                p1002,
            )
            check(
                "p10_02_y_envelope_kept", len(size) == 3 and abs(size[1] - 41.0) < 0.01, size, p1002
            )
    report["p10_02"] = p1002

    # P10-03: the 5.5 x 6.35 x 2 backfill boss on top of the plate (Z 0..2).
    created, record, native = make_base("p1003", suffix)
    model_id = created["model_id"]
    before_volume = (native.get("inspection") or {}).get("volume_mm3")
    p1003 = {
        "status": record["status"],
        "message": record.get("message"),
        "volume_before": before_volume,
        "bodies_before": (native.get("inspection") or {}).get("bodies"),
    }
    if record["status"] == "succeeded":
        _, boss_record, boss_native = run(
            "p1003_boss",
            [
                {
                    "op": "sheetmetal_attached_wall",
                    "label": "refill",
                    "length": 5.5,
                    "width": 6.35,
                    "thickness": 2.0,
                    "plane": "XY",
                    "direction": "positive",
                    "origin": [-2.75, -20.5],
                }
            ],
            model_id=model_id,
        )
        operation = (boss_native.get("operations") or [{}])[0]
        inspection = boss_native.get("inspection") or {}
        p1003.update(
            {
                "boss_status": boss_record["status"],
                "boss_message": boss_record.get("message"),
                "operation": operation,
                "volume_after": inspection.get("volume_mm3"),
                "bodies_after": inspection.get("bodies"),
                "box": inspection.get("bounding_box_mm"),
            }
        )
        added = operation.get("volume_added_mm3")
        check(
            "p10_03_attached_wall_succeeded",
            boss_record["status"] == "succeeded",
            boss_record.get("message"),
            p1003,
        )
        check(
            "p10_03_volume_added",
            isinstance(added, (int, float)) and abs(float(added) - 5.5 * 6.35 * 2.0) < 0.01,
            added,
            p1003,
        )
        check(
            "p10_03_volume_status",
            operation.get("volume_status") == "verified",
            operation.get("volume_status"),
            p1003,
        )
        check(
            "p10_03_body_count_unchanged",
            operation.get("body_count_after") == operation.get("body_count_before"),
            [operation.get("body_count_before"), operation.get("body_count_after")],
            p1003,
        )
        check(
            "p10_03_single_material_body",
            operation.get("material_bodies") == 1,
            operation.get("material_bodies"),
            p1003,
        )
    report["p10_03"] = p1003

    report["passed"] = all(item["passed"] for item in report["checks"])
    (report_dir / "report.json").write_text(json.dumps(report, indent=2), "utf-8")
    print(f"report={report_dir / 'report.json'}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
