"""Check whether rip bend-end relief changes a flange on a fully free outer edge."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bridge  # noqa: E402
from creo_mechdog import generic_bridge as general  # noqa: E402
from tools.test_feedback0358_pattern_scope import wait_job  # noqa: E402


def wait(created):
    record = wait_job(created["job_id"])
    path = ROOT / "jobs" / created["job_id"] / "native_result.json"
    native = json.loads(path.read_text("utf-8")) if path.exists() else {}
    return record, native


def main():
    assert bridge.session_status(connect_timeout_seconds=15)["connected"]
    suffix = uuid.uuid4().hex[:6]
    results = []
    for tag, relief in (
        ("none", None),
        ("rip", {"type": "rip", "ends": "both"}),
        ("rect", {"type": "rectangular", "ends": "both", "width": 1.0, "depth": 1.0}),
    ):
        created = general.submit(
            [
                {
                    "op": "sheetmetal_planar_wall",
                    "label": "base",
                    "plane": "XY",
                    "thickness": 2.0,
                    "direction": "negative",
                    "length": 40.0,
                    "width": 30.0,
                }
            ],
            model_name=f"freerlf_{tag}_{suffix}",
            model_type="sheetmetal",
            template_name="mmns_part_sheetmetal_abs.prt",
        )
        wall_record, wall_native = wait(created)
        model_id = created["model_id"]
        edges = (wall_native.get("inspection") or {}).get("edges") or []
        edge = next(
            e
            for e in edges
            if abs(e["start"][1] - 30.0) < 1e-3
            and abs(e["end"][1] - 30.0) < 1e-3
            and abs(e["start"][2]) < 1e-3
            and abs(e["end"][2]) < 1e-3
        )
        operation = {
            "op": "sheetmetal_flange",
            "label": "lip",
            "edge": {"kind": "edge", "id": edge["id"]},
            "height": 10.0,
            "angle": 90.0,
            "radius": 0.5,
            "flip": False,
        }
        if relief:
            operation["relief"] = relief
        job = general.submit(
            [operation],
            model_id=model_id,
            expected_revision=int(general.model_info(model_id)["revision"]),
            model_type="sheetmetal",
        )
        record, native = wait(job)
        inspection = native.get("inspection") or {}
        alias = (native.get("aliases") or {}).get("lip") or {}
        results.append(
            {
                "relief": tag,
                "wall_status": wall_record["status"],
                "status": record["status"],
                "message": record.get("message"),
                "volume_mm3": inspection.get("volume_mm3"),
                "box": inspection.get("bounding_box_mm"),
                "adjacent": (alias.get("adjacent_material") or {}).get("status"),
                "relief_echo": alias.get("relief_element_echo"),
            }
        )
        print(
            tag, record["status"], inspection.get("volume_mm3"), inspection.get("bounding_box_mm")
        )
    out = ROOT / "build" / "p10_free_edge_relief" / uuid.uuid4().hex[:8]
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(out / "report.json")


if __name__ == "__main__":
    main()
