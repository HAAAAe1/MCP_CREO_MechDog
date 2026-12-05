"""Try every bend-side combination on the P10 local line before deciding a fix.

A fresh P10-shaped sheetmetal wall and line sketch are built for each variant so
a successful Bend cannot block the next label.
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

HALF_X, HALF_Y, BEND_Y, NOTCH_HALF, THICK = 22.325, 20.5, 14.15, 10.0, 2.0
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


def wait(created):
    record = wait_job(created["job_id"])
    path = ROOT / "jobs" / created["job_id"] / "native_result.json"
    native = json.loads(path.read_text("utf-8")) if path.exists() else {}
    return record, native


def model_revision(model_id):
    return int(general.model_info(model_id)["revision"])


def prepare(tag, suffix):
    created = general.submit(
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
        model_name=f"p10bend_{tag}_{suffix}",
        model_type="sheetmetal",
        template_name="mmns_part_sheetmetal_abs.prt",
    )
    wall_record, wall_native = wait(created)
    if wall_record["status"] != "succeeded":
        return None, wall_record, {}
    model_id = created["model_id"]
    inspection = wall_native.get("inspection") or {}
    surfaces = [
        s
        for s in inspection.get("surfaces") or []
        if isinstance(s.get("normal"), list)
        and s["normal"][2] > 0.999
        and isinstance(s.get("bbox"), list)
        and abs(s["bbox"][0][2]) < 1e-3
        and abs(s["bbox"][1][2]) < 1e-3
    ]
    surface = max(surfaces, key=lambda s: s.get("area_mm2") or 0.0)
    sketch = general.submit(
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
        expected_revision=model_revision(model_id),
        model_type="sheetmetal",
    )
    sketch_record, _ = wait(sketch)
    return model_id, sketch_record, {"surface": surface}


def main():
    assert bridge.session_status(connect_timeout_seconds=15)["connected"]
    suffix = uuid.uuid4().hex[:6]
    results = []
    variants = [
        (location, fixed, direction)
        for location in ("one", "two")
        for fixed in ("one", "two")
        for direction in ("one", "two")
    ]
    variants.append(("two", "one", "one", 1.0, 0.7853981633974483, None))
    for index, variant in enumerate(variants):
        location, fixed, direction = variant[:3]
        radius = variant[3] if len(variant) > 3 else 0.5
        y_factor = variant[4] if len(variant) > 4 else 0.5
        tag = f"{location}{fixed}{direction}{index}"
        model_id, setup, extra = prepare(tag, suffix)
        if model_id is None:
            results.append(
                {"variant": tag, "status": "setup_failed", "message": setup.get("message")}
            )
            continue
        if setup["status"] != "succeeded":
            results.append(
                {"variant": tag, "status": "sketch_failed", "message": setup.get("message")}
            )
            continue
        operation = {
            "op": "sheetmetal_bend",
            "label": "fold",
            "sketch": "line",
            "surface": {"kind": "surface", "id": extra["surface"]["id"]},
            "angle_deg": 90.0,
            "radius": radius,
            "y_factor": y_factor,
            "bend_location": location,
            "fixed_side": fixed,
            "direction": direction,
        }
        job = general.submit(
            [operation],
            model_id=model_id,
            expected_revision=model_revision(model_id),
            model_type="sheetmetal",
        )
        record, native = wait(job)
        results.append(
            {
                "variant": tag,
                "location": location,
                "fixed": fixed,
                "direction": direction,
                "radius": radius,
                "y_factor": y_factor,
                "status": record["status"],
                "message": record.get("message"),
                "volume_mm3": (native.get("inspection") or {}).get("volume_mm3"),
                "box": (native.get("inspection") or {}).get("bounding_box_mm"),
            }
        )
        print(tag, location, fixed, direction, radius, record["status"])

    out = (
        ROOT
        / "build"
        / "p10_bend_matrix"
        / f"{time.strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")
    print(out / "report.json")


if __name__ == "__main__":
    main()
