"""Live experiments for the direct P10-01/P10-02 fixes (bend-end relief and save).

Each variant builds its own P10-shaped sheetmetal wall from scratch through
MCP_CREO_MechDog and records the exact receipt. This is a probe, not an
acceptance driver: it prints a table so the winning variant can be implemented
as the default/admission rule.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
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


def run_variant(name, operations, *, model_name, model_type="sheetmetal", template=None):
    arguments = {"model_name": model_name, "model_type": model_type}
    if template:
        arguments["template_name"] = template
    created = general.submit(operations, **arguments)
    record = wait_job(created["job_id"])
    native_path = ROOT / "jobs" / created["job_id"] / "native_result.json"
    native = json.loads(native_path.read_text("utf-8")) if native_path.exists() else {}
    return created, record, native


def make_part(tag, suffix):
    return run_variant(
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
        model_name=f"p10exp_{tag}_{suffix}",
        template="mmns_part_sheetmetal_abs.prt",
    )


def main():
    session = bridge.session_status(connect_timeout_seconds=15)
    assert session["connected"], session
    suffix = uuid.uuid4().hex[:6]
    results = []
    print(f"session={session.get('version')} suffix={suffix}")

    def edge_of(native):
        inspection = native.get("inspection") or {}
        return find_edge(inspection.get("edges"), y=BEND_Y, z=0.0, x_half=NOTCH_HALF)

    flange_variants = [
        ("none", None),
        ("rip", {"type": "rip", "ends": "both"}),
        ("rect_1", {"type": "rectangular", "ends": "both", "width": 1.0, "depth": 1.0}),
        ("rect_2", {"type": "rectangular", "ends": "both", "width": 2.0, "depth": 2.0}),
        ("rip_side1", {"type": "rip", "ends": "side1"}),
    ]
    for tag, relief in flange_variants:
        created, record, native = make_part(f"fl_{tag}", suffix)
        model_id = created["model_id"]
        edge = edge_of(native)
        if record["status"] != "succeeded" or edge is None:
            results.append(
                {
                    "experiment": f"flange_{tag}",
                    "status": "setup_failed",
                    "message": record.get("message"),
                }
            )
            continue
        operation = {
            "op": "sheetmetal_flange",
            "label": "lip",
            "edge": {"kind": "edge", "id": edge["id"]},
            "height": 30.0,
            "angle": 90.0,
            "radius": 0.5,
            "flip": False,
            "y_factor": 0.5,
        }
        if relief:
            operation["relief"] = relief
        flange_job = general.submit(
            [operation],
            model_id=model_id,
            expected_revision=int(general.model_info(model_id)["revision"]),
            model_type="sheetmetal",
        )
        flange_record = wait_job(flange_job["job_id"])
        native_path = ROOT / "jobs" / flange_job["job_id"] / "native_result.json"
        flange_native = json.loads(native_path.read_text("utf-8")) if native_path.exists() else {}
        alias = (flange_native.get("aliases") or {}).get("lip") or {}
        inspection = flange_native.get("inspection") or {}
        results.append(
            {
                "experiment": f"flange_{tag}",
                "relief": relief,
                "status": flange_record["status"],
                "message": flange_record.get("message"),
                "adjacent": alias.get("adjacent_material"),
                "volume_mm3": inspection.get("volume_mm3"),
                "box": inspection.get("bounding_box_mm"),
            }
        )
        print(
            f"flange_{tag}: {flange_record['status']} "
            f"{(alias.get('adjacent_material') or {}).get('status')}"
        )

    bend_variants = [
        ("nosave_none", False, None),
        ("save_none", True, None),
        ("nosave_rip", False, {"type": "rip", "ends": "both"}),
        ("save_rip", True, {"type": "rip", "ends": "both"}),
        ("save_rect", True, {"type": "rectangular", "ends": "both", "width": 1.0, "depth": 1.0}),
    ]
    for tag, save_first, relief in bend_variants:
        created, record, native = make_part(f"bd_{tag}", suffix)
        model_id = created["model_id"]
        inspection = native.get("inspection") or {}
        surface = top_surface(inspection.get("surfaces"))
        edge = edge_of(native)  # not used for bend, but ensures the same base
        if record["status"] != "succeeded" or surface is None or edge is None:
            results.append(
                {
                    "experiment": f"bend_{tag}",
                    "status": "setup_failed",
                    "message": record.get("message"),
                }
            )
            continue
        sketch_job = general.submit(
            [
                {
                    "op": "sketch",
                    "label": "line",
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
            expected_revision=int(general.model_info(model_id)["revision"]),
            model_type="sheetmetal",
        )
        sketch_record = wait_job(sketch_job["job_id"])
        if sketch_record["status"] != "succeeded":
            results.append(
                {
                    "experiment": f"bend_{tag}",
                    "status": "sketch_failed",
                    "message": sketch_record.get("message"),
                }
            )
            continue
        if save_first:
            save_job = general.submit(
                [{"op": "save"}],
                model_id=model_id,
                expected_revision=int(general.model_info(model_id)["revision"]),
                model_type="sheetmetal",
            )
            save_record = wait_job(save_job["job_id"])
            if save_record["status"] != "succeeded":
                results.append(
                    {
                        "experiment": f"bend_{tag}",
                        "status": "save_failed",
                        "message": save_record.get("message"),
                    }
                )
                continue
        operation = {
            "op": "sheetmetal_bend",
            "label": "fold",
            "sketch": "line",
            "surface": {"kind": "surface", "id": surface["id"]},
            "angle_deg": 90.0,
            "radius": 0.5,
        }
        if relief:
            operation["relief"] = relief
        bend_job = general.submit(
            [operation],
            model_id=model_id,
            expected_revision=int(general.model_info(model_id)["revision"]),
            model_type="sheetmetal",
        )
        bend_record = wait_job(bend_job["job_id"])
        native_path = ROOT / "jobs" / bend_job["job_id"] / "native_result.json"
        bend_native = json.loads(native_path.read_text("utf-8")) if native_path.exists() else {}
        results.append(
            {
                "experiment": f"bend_{tag}",
                "save_first": save_first,
                "relief": relief,
                "status": bend_record["status"],
                "message": bend_record.get("message"),
                "volume_mm3": (bend_native.get("inspection") or {}).get("volume_mm3"),
                "box": (bend_native.get("inspection") or {}).get("bounding_box_mm"),
            }
        )
        print(f"bend_{tag}: {bend_record['status']} {str(bend_record.get('message'))[:120]}")

    out = (
        ROOT
        / "build"
        / "p10_local_variants"
        / f"{time.strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(
        json.dumps(
            {"session": session, "variant_suffix": suffix, "results": results},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"report={out / 'report.json'}")


if __name__ == "__main__":
    main()
