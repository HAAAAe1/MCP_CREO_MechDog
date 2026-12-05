"""FEAT-119 live acceptance: the sketched bend (PRO_FEAT_BEND).

The 2026-12-04 TXT modelling feedback (5.1) named this as the core blocker: the
arm is drawn flat and then bent along a line, which ``sheetmetal_flange`` cannot
express because it needs a free edge. This driver builds the smallest shape
that proves the new ``sheetmetal_bend`` operation works end to end:

* sheetmetal part from Creo's own sheetmetal template, one native planar wall
  200 x 100 x 1 mm on XY;
* a bend line sketch on the wall's top face at u = 100 (middle of the length),
  then ``sheetmetal_bend`` 90 deg with R1;
* the assertions are geometric, not echoed: volume must be preserved, the
  envelope must fold (Z grows to the half-length, X shrinks to the half-length),
  the part must still be a sheetmetal body, and the saved file must reload.

Run only under the AGENTS.md standing authorization for this machine (live
Creo session, built worker). The report is written under
``build/feat119_sketched_bend/`` and is never overwritten.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bridge  # noqa: E402
from creo_mechdog import generic_bridge as general  # noqa: E402
from tools.test_feedback0358_pattern_scope import (  # noqa: E402
    git_commit_and_dirty,
    sha256_file,
    wait_job,
)

LENGTH_MM = 200.0
WIDTH_MM = 100.0
THICKNESS_MM = 1.0
BEND_ANGLE_DEG = 90.0
BEND_RADIUS_MM = 1.0
#: the bend line sits at the middle of the length, so one half folds up.
BEND_LINE_U_MM = LENGTH_MM / 2
VOLUME_TOLERANCE = 0.01
ENVELOPE_TOLERANCE_MM = 3.0


PLANE_SURFACE_TYPE = 34  # PRO_SRF_PLANE (ProSurfacedata.h)


def box_size(box: dict) -> list[float]:
    return [box["max"][axis] - box["min"][axis] for axis in range(3)]


def top_face(surfaces: list[dict]) -> dict | None:
    """The largest planar face whose normal is +Z and that sits at z=thickness."""
    best = None
    for surface in surfaces:
        if not isinstance(surface, dict):
            continue
        if surface.get("type") not in (PLANE_SURFACE_TYPE, "plane"):
            continue
        normal = surface.get("normal")
        if not isinstance(normal, list) or abs(normal[2]) < 0.999:
            continue
        box = surface.get("bbox")
        if not isinstance(box, list) or len(box) != 2:
            continue
        low, high = box[0], box[1]
        if (
            abs(min(low[2], high[2]) - THICKNESS_MM) > 1e-6
            or abs(max(low[2], high[2]) - THICKNESS_MM) > 1e-6
        ):
            continue
        area = abs(high[0] - low[0]) * abs(high[1] - low[1])
        if best is None or area > best[0]:
            best = (area, surface)
    return best[1] if best else None


def run(report_dir: Path) -> int:
    session = bridge.session_status(connect_timeout_seconds=15)
    assert session["connected"], session
    suffix = uuid.uuid4().hex[:6]
    report = {
        "session": session,
        "source": git_commit_and_dirty(),
        "worker_sha256": sha256_file(ROOT / "build/creo_worker.exe"),
        "worker_source_digest": (ROOT / "build/source.sha256").read_text().strip(),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "jobs": {},
        "checks": [],
    }
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object) -> None:
        report["checks"].append({"name": name, "passed": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)

    def job(key: str, operations: list[dict], **arguments) -> tuple[dict, dict]:
        created = general.submit(operations, **arguments)
        result = wait_job(created["job_id"])
        native = json.loads(
            (ROOT / "jobs" / created["job_id"] / "native_result.json").read_text("utf-8")
        )
        report["jobs"][key] = {
            "job_id": created["job_id"],
            "model_id": created["model_id"],
            "status": result["status"],
            "message": result["message"],
        }
        if result["status"] != "succeeded":
            report["failures"] = failures + [f"{key}_failed"]
            report_dir.mkdir(parents=True, exist_ok=True)
            (report_dir / "report.json").write_text(
                json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(json.dumps(report["failures"], ensure_ascii=False))
            raise SystemExit(1)
        return created, native

    part, native = job(
        "part",
        [
            {
                "op": "sheetmetal_planar_wall",
                "label": "wall_base",
                "plane": "XY",
                "length": LENGTH_MM,
                "width": WIDTH_MM,
                "thickness": THICKNESS_MM,
                "direction": "positive",
            }
        ],
        model_name=f"f119_bend_{suffix}",
        model_type="sheetmetal",
        template_name="mmns_part_sheetmetal_abs.prt",
    )

    inspection = native.get("inspection") or {}
    surface = top_face(inspection.get("surfaces") or [])
    check(
        "top_face_found",
        surface is not None,
        {"surface_count": len(inspection.get("surfaces") or [])},
    )
    if surface is None:
        report["failures"] = failures
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(failures, ensure_ascii=False))
        return 1
    wall_before = inspection.get("volume_mm3")
    envelope_before = inspection.get("bounding_box_mm")
    report["before"] = {"volume_mm3": wall_before, "envelope": envelope_before}
    check(
        "wall_volume_matches_plate",
        isinstance(wall_before, (int, float))
        and abs(wall_before - LENGTH_MM * WIDTH_MM * THICKNESS_MM)
        <= VOLUME_TOLERANCE * LENGTH_MM * WIDTH_MM * THICKNESS_MM,
        wall_before,
    )
    check(
        "wall_is_flat_before_bend",
        isinstance(envelope_before, dict)
        and abs(box_size(envelope_before)[2] - THICKNESS_MM) < 1e-3,
        envelope_before,
    )

    # The bend line is drawn and committed in its own job: Creo 10 creates a bend
    # over a same-job sketch but regenerates it as unregenerated, while the same
    # bend on the saved sketch regenerates correctly (see the native refusal and
    # the FEAT-119 card).
    _, native_sketch = job(
        "bend_line",
        [
            {
                "op": "sketch",
                "label": "bend_line",
                "plane": {
                    "reference": {"kind": "surface", "id": surface["id"]},
                    "origin": [0.0, 0.0, THICKNESS_MM],
                    "u_axis": [1.0, 0.0, 0.0],
                    "v_axis": [0.0, 1.0, 0.0],
                },
                "entities": [
                    {
                        "type": "line",
                        "name": "fold",
                        "start": [BEND_LINE_U_MM, 0.0],
                        "end": [BEND_LINE_U_MM, WIDTH_MM],
                    }
                ],
            }
        ],
        model_id=part["model_id"],
        expected_revision=int(general.model_info(part["model_id"]).get("revision") or 0),
        model_type="sheetmetal",
    )

    _, native_after = job(
        "bend",
        [
            {
                "op": "sheetmetal_bend",
                "label": "bend_90",
                "sketch": "bend_line",
                "surface": {"kind": "surface", "id": surface["id"]},
                "angle_deg": BEND_ANGLE_DEG,
                "radius": BEND_RADIUS_MM,
            }
        ],
        model_id=part["model_id"],
        expected_revision=int(general.model_info(part["model_id"]).get("revision") or 0),
        model_type="sheetmetal",
    )

    after = native_after.get("inspection") or {}
    envelope_after = after.get("bounding_box_mm")
    volume_after = after.get("volume_mm3")
    report["after"] = {"volume_mm3": volume_after, "envelope": envelope_after}
    check(
        "native_saved_and_reloaded",
        native_after.get("saved_file_reloaded_and_verified") is True,
        native_after.get("saved_file_reloaded_and_verified"),
    )
    check(
        "volume_preserved_by_bend",
        isinstance(volume_after, (int, float))
        and isinstance(wall_before, (int, float))
        and abs(volume_after - wall_before) <= VOLUME_TOLERANCE * wall_before,
        {"before": wall_before, "after": volume_after},
    )
    if isinstance(envelope_after, dict):
        size = box_size(envelope_after)
        # One half folds up: Z spans the half length plus the radius and sheet.
        check(
            "envelope_folded_in_z",
            abs(size[2] - (BEND_LINE_U_MM + BEND_RADIUS_MM + THICKNESS_MM))
            <= ENVELOPE_TOLERANCE_MM,
            {"z_size_mm": size[2], "expected_mm": BEND_LINE_U_MM + BEND_RADIUS_MM + THICKNESS_MM},
        )
        check(
            "envelope_shortened_in_x",
            abs(size[0] - (BEND_LINE_U_MM + BEND_RADIUS_MM + THICKNESS_MM))
            <= ENVELOPE_TOLERANCE_MM,
            {"x_size_mm": size[0]},
        )
        check(
            "envelope_width_untouched",
            abs(size[1] - WIDTH_MM) <= 0.5,
            {"y_size_mm": size[1]},
        )
    else:
        check("envelope_measured_after_bend", False, envelope_after)

    operations = native_after.get("operations") or []
    bend_record = next(
        (record for record in operations if record.get("op") == "sheetmetal_bend"), None
    )
    report["bend_record"] = bend_record
    check("bend_record_present", bend_record is not None, operations)
    if isinstance(bend_record, dict):
        receipt = bend_record.get("bend") or {}
        check(
            "bend_receipt_echoes_request",
            receipt.get("sketch") == "bend_line"
            and receipt.get("bend_line_type") == "curve"
            and receipt.get("curves_derived_from_sketch") is True
            and isinstance(receipt.get("curves"), list)
            and abs(float(receipt.get("angle_deg", 0)) - BEND_ANGLE_DEG) < 1e-9
            and abs(float(receipt.get("radius_mm", 0)) - BEND_RADIUS_MM) < 1e-9,
            receipt,
        )
        # Gap 5.1 (2026-12-04): the receipt itself carries the measured pre/post
        # envelope and the per-axis growth, so a caller does not need a second
        # inspection to assert the fold side.
        measured = receipt.get("envelope") or {}
        before_box = measured.get("before") or {}
        after_box = measured.get("after") or {}
        growth = measured.get("growth_mm") or {}
        check(
            "bend_receipt_measures_before_and_after",
            before_box.get("status") == "measured" and after_box.get("status") == "measured",
            {"before": before_box.get("status"), "after": after_box.get("status")},
        )
        if (
            before_box.get("status") == "measured"
            and after_box.get("status") == "measured"
            and isinstance(envelope_after, dict)
        ):
            check(
                "bend_receipt_after_matches_inspection",
                all(
                    abs(float(after_box[edge][axis]) - float(envelope_after[edge][axis])) <= 1e-3
                    for edge in ("min", "max")
                    for axis in range(3)
                ),
                {
                    "receipt": {"min": after_box["min"], "max": after_box["max"]},
                    "inspection": envelope_after,
                },
            )
            z_min_growth = (growth.get("z") or {}).get("min")
            z_max_growth = (growth.get("z") or {}).get("max")
            x_growth = (growth.get("x") or {}).get("max")
            # The fold can go up or down depending on the ProBendSide enum; the
            # assertion is that one Z side grows by the folded half length while
            # the X extent shrinks by the same half, i.e. the sheet really bent.
            z_span_growth = max(
                abs(float(z_min_growth)) if isinstance(z_min_growth, (int, float)) else 0.0,
                abs(float(z_max_growth)) if isinstance(z_max_growth, (int, float)) else 0.0,
            )
            check(
                "bend_receipt_growth_shows_the_fold",
                isinstance(x_growth, (int, float))
                and z_span_growth > BEND_LINE_U_MM * 0.9
                and x_growth < -BEND_LINE_U_MM * 0.9,
                {
                    "z_min_growth_mm": z_min_growth,
                    "z_max_growth_mm": z_max_growth,
                    "x_max_growth_mm": x_growth,
                },
            )
    bent_sheetmetal_faces = [
        surface
        for surface in after.get("surfaces") or []
        if isinstance(surface, dict) and int(surface.get("sheetmetal_type") or 0) >= 1
    ]
    check(
        "still_sheetmetal_body",
        len(bent_sheetmetal_faces) >= 2,
        {"sheetmetal_surface_count": len(bent_sheetmetal_faces)},
    )

    report["failures"] = failures
    report["passed"] = not failures
    report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps({"passed": not failures, "failures": failures}, ensure_ascii=False))
    return 0 if not failures else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    run_id = f"{time.strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    parser.add_argument(
        "--report-dir",
        type=Path,
        default=ROOT / "build" / "feat119_sketched_bend" / run_id,
    )
    return run(parser.parse_args().report_dir)


if __name__ == "__main__":
    raise SystemExit(main())
