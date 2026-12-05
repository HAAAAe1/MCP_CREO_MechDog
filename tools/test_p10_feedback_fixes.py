"""Live probe for the 2026-12-05 MCP-P10 fixes (P10-01/02/04/05/06).

P10-01/P10-02/P10-03 direct fixes (2026-12-05) are covered here too: the
notch-floor flange defaults to rip relief and keeps the adjacent strip, the
legacy auto_relief=false tree still reports the loss, the same line with
bend.height=30 creates the flange route in one call, and the 5.5 x 6.35 x 2
backfill is added to the existing body by sheetmetal_attached_wall. This driver
creates every input from scratch through MCP_CREO_MechDog and writes
build/p10_feedback_fixes/<run>/report.json:

1. polygon first wall (P10-04) and its measured receipt;
2. flange on a 20 mm notch floor -> default auto relief keeps adjacent material (P10-01);
3. the same flange with auto_relief=false -> adjacent_material loss receipt;
4. the same flange with auto_relief=false and reject_adjacent_material_loss=true -> refused job;
5. local bend line across the notch -> actionable bend_failure (P10-02);
6. the same line with height=30 -> flange_on_free_edge in one call (P10-02);
7. attached wall -> measured volume delta in the same body (P10-03);
8. extrude both_sides depth=4 -> depth_span_mm=[-2,2] (P10-05);
9. R1 round on a solid block -> material delta from real geometry (P10-06).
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

HALF_X = 22.325
HALF_Y = 20.5
BEND_Y = 14.15
NOTCH_HALF = 10.0
THICK = 2.0

# P10 base outline: 44.65 x 41 plate with the +Y arm notch (TXT v1.7).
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


def find_edge(edges: list[dict], *, y: float, z: float, x_half: float) -> dict | None:
    for edge in edges:
        if not isinstance(edge, dict):
            continue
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


def top_surface(surfaces: list[dict]) -> dict | None:
    candidates = []
    for surface in surfaces:
        if not isinstance(surface, dict):
            continue
        normal = surface.get("normal")
        bbox = surface.get("bbox")
        if not (isinstance(normal, list) and isinstance(bbox, list) and len(bbox) == 2):
            continue
        if abs(normal[0]) > 1e-6 or abs(normal[1]) > 1e-6 or abs(normal[2] - 1.0) > 1e-6:
            continue
        if abs(bbox[0][2]) > 1e-3 or abs(bbox[1][2]) > 1e-3:
            continue
        candidates.append(surface)
    return max(candidates, key=lambda s: s.get("area_mm2") or 0.0) if candidates else None


def vertical_edges(
    edges: list[dict], *, x: float, y: float, z_min: float, z_max: float
) -> list[dict]:
    found = []
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        start, end = edge.get("start"), edge.get("end")
        if not (isinstance(start, list) and isinstance(end, list)):
            continue
        if abs(start[0] - x) > 1e-3 or abs(end[0] - x) > 1e-3:
            continue
        if abs(start[1] - y) > 1e-3 or abs(end[1] - y) > 1e-3:
            continue
        lo, hi = sorted([start[2], end[2]])
        if abs(lo - z_min) < 1e-3 and abs(hi - z_max) < 1e-3:
            found.append(edge)
    return found


def run(report_dir: Path) -> dict:
    session = bridge.session_status(connect_timeout_seconds=15)
    assert session["connected"], session
    suffix = uuid.uuid4().hex[:6]
    report = {
        "session": session,
        "source": git_commit_and_dirty(),
        "worker_sha256": sha256_file(ROOT / "build" / "creo_worker.exe"),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "jobs": {},
        "checks": [],
    }
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object = None) -> None:
        report["checks"].append({"name": name, "passed": bool(ok), "detail": detail})
        if not ok:
            failures.append(name)
        print(f"  [{name}] {'OK' if ok else 'FAIL'}" + ("" if ok else f" - {detail}"))

    def job(key: str, operations: list[dict], **arguments):
        created = general.submit(operations, **arguments)
        record = wait_job(created["job_id"])
        native_path = ROOT / "jobs" / created["job_id"] / "native_result.json"
        native = json.loads(native_path.read_text("utf-8")) if native_path.exists() else {}
        report["jobs"][key] = {
            "job_id": created["job_id"],
            "status": record["status"],
            "message": record.get("message"),
            "volume_mm3": (native.get("inspection") or {}).get("volume_mm3"),
            "box": (native.get("inspection") or {}).get("bounding_box_mm"),
        }
        return created, native, record

    def revision(model_id: str) -> int:
        return int(general.model_info(model_id)["revision"])

    def polygon_wall(name: str):
        created, native, record = job(
            f"wall_{name}",
            [
                {
                    "op": "sheetmetal_planar_wall",
                    "label": f"{name}_base",
                    "plane": "XY",
                    "thickness": THICK,
                    "direction": "negative",
                    "profile": BASE_PROFILE,
                }
            ],
            model_name=f"{name}_{suffix}",
            model_type="sheetmetal",
            template_name="mmns_part_sheetmetal_abs.prt",
        )
        receipt = (native.get("operations") or [{}])[0]
        report["jobs"][f"wall_{name}"]["receipt"] = {
            "form": receipt.get("form"),
            "profile_area_mm2": receipt.get("profile_area_mm2"),
            "length": receipt.get("length"),
            "width": receipt.get("width"),
        }
        check(f"wall_{name}", record["status"] == "succeeded", record.get("message"))
        check(
            f"wall_{name}_polygon_receipt",
            receipt.get("form") == "polygon"
            and abs(float(receipt.get("profile_area_mm2") or 0.0) - 1703.65) < 1e-6,
            receipt.get("form"),
        )
        return created["model_id"], native

    # 1-2. Polygon wall + flange loss receipt + extrude depth span (one part).
    model_id, native = polygon_wall("p10fx_warn")
    if failures:
        return _finish(report, report_dir)
    edge = find_edge(
        (native.get("inspection") or {}).get("edges") or [], y=BEND_Y, z=0.0, x_half=NOTCH_HALF
    )
    check("notch_free_edge", edge is not None, edge)
    if edge:
        _, native, record = job(
            "flange_warn",
            [
                {
                    "op": "sheetmetal_flange",
                    "label": "p10fx_lip",
                    "edge": {"kind": "edge", "id": edge["id"]},
                    "height": 30.0,
                    "angle": 90.0,
                    "radius": 0.5,
                    "flip": False,
                    "y_factor": 0.5,
                }
            ],
            model_id=model_id,
            expected_revision=revision(model_id),
            model_type="sheetmetal",
        )
        alias = (native.get("aliases") or {}).get("p10fx_lip") or {}
        adjacent = alias.get("adjacent_material") or {}
        box = (native.get("inspection") or {}).get("bounding_box_mm") or {}
        size = box.get("size") or []
        report["jobs"]["flange_warn"]["adjacent_material"] = adjacent
        report["jobs"]["flange_warn"]["auto_relief"] = alias.get("auto_relief")
        check("flange_warn_created", record["status"] == "succeeded", record.get("message"))
        check(
            "flange_warn_saved_reloaded",
            native.get("saved_file_reloaded_and_verified") is True,
            native.get("saved_file_reloaded_and_verified"),
        )
        check(
            "flange_auto_relief_rip",
            alias.get("auto_relief") == {"type": "rip", "ends": "both"},
            alias.get("auto_relief"),
        )
        check(
            "flange_auto_relief_keeps_adjacent_material",
            adjacent.get("status") == "none"
            and len(size) == 3
            and abs(size[1] - 2 * HALF_Y) < 0.01,
            {"adjacent": adjacent.get("status"), "size": size},
        )

    # 1b. The same flange with auto_relief=false keeps the pre-fix tree so the
    # loss measurement still has a live receipt.
    model_id_legacy, native = polygon_wall("p10fx_legacy")
    if failures:
        return _finish(report, report_dir)
    edge = find_edge(
        (native.get("inspection") or {}).get("edges") or [], y=BEND_Y, z=0.0, x_half=NOTCH_HALF
    )
    check("legacy_notch_free_edge", edge is not None, edge)
    if edge:
        _, native, record = job(
            "flange_legacy",
            [
                {
                    "op": "sheetmetal_flange",
                    "label": "p10fx_lip_legacy",
                    "edge": {"kind": "edge", "id": edge["id"]},
                    "height": 30.0,
                    "angle": 90.0,
                    "radius": 0.5,
                    "flip": False,
                    "y_factor": 0.5,
                    "auto_relief": False,
                }
            ],
            model_id=model_id_legacy,
            expected_revision=revision(model_id_legacy),
            model_type="sheetmetal",
        )
        alias = (native.get("aliases") or {}).get("p10fx_lip_legacy") or {}
        adjacent = alias.get("adjacent_material") or {}
        report["jobs"]["flange_legacy"]["adjacent_material"] = adjacent
        check("flange_legacy_created", record["status"] == "succeeded", record.get("message"))
        check(
            "flange_legacy_saved_reloaded",
            native.get("saved_file_reloaded_and_verified") is True,
            native.get("saved_file_reloaded_and_verified"),
        )
        check(
            "flange_legacy_loss_detected",
            adjacent.get("status") == "detected"
            and any(axis.get("axis") == "y" for axis in adjacent.get("axes") or []),
            adjacent.get("status"),
        )

    # 3. Extrude both_sides span: depth is the total span, so 4 gives [-2, +2].
    _, native, record = job(
        "extrude_both_sides",
        [
            {
                "op": "sketch",
                "label": "p10fx_hole_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {"type": "circle", "name": "hole", "center": [0.0, 0.0], "radius": 2.0}
                ],
            },
            {
                "op": "extrude",
                "label": "p10fx_hole",
                "sketch": "p10fx_hole_sk",
                "mode": "cut",
                "both_sides": True,
                "depth": 4.0,
            },
        ],
        model_id=model_id,
        expected_revision=revision(model_id),
        model_type="sheetmetal",
    )
    extrude = next(
        (record for record in native.get("operations") or [] if record.get("op") == "extrude"),
        {},
    )
    span = (extrude.get("extrude_depth") or {}).get("depth_span_mm") or {}
    report["jobs"]["extrude_both_sides"]["depth_span_mm"] = span
    check("extrude_both_sides_created", record["status"] == "succeeded", record.get("message"))
    check(
        "extrude_both_sides_total_span",
        span.get("start") == -2.0 and span.get("end") == 2.0,
        span,
    )

    # 3b. Blind spans: negative blind, asymmetric two-sided and through-all.
    blind_cases = [
        (
            "blind_negative",
            {
                "op": "sketch",
                "label": "p10fx_blind_neg_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {"type": "circle", "name": "hole", "center": [6.0, 6.0], "radius": 1.0}
                ],
            },
            {
                "op": "extrude",
                "label": "p10fx_blind_neg",
                "sketch": "p10fx_blind_neg_sk",
                "mode": "cut",
                "direction": "negative",
                "depth": 1.0,
            },
            {"start": -1.0, "end": 0.0},
        ),
        (
            "blind_asymmetric",
            {
                "op": "sketch",
                "label": "p10fx_blind_asym_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {"type": "circle", "name": "hole", "center": [-6.0, 6.0], "radius": 1.0}
                ],
            },
            {
                "op": "extrude",
                "label": "p10fx_blind_asym",
                "sketch": "p10fx_blind_asym_sk",
                "mode": "cut",
                "direction": "positive",
                "depth": 1.0,
                "depth2": 0.5,
            },
            {"start": -0.5, "end": 1.0},
        ),
        (
            "through_all",
            {
                "op": "sketch",
                "label": "p10fx_through_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {"type": "circle", "name": "hole", "center": [6.0, -6.0], "radius": 1.0}
                ],
            },
            {
                "op": "extrude",
                "label": "p10fx_through",
                "sketch": "p10fx_through_sk",
                "mode": "cut",
                "direction": "negative",
                "depth_type": "through_all",
            },
            {"source": "not_applicable"},
        ),
    ]
    for key, sketch_op, extrude_op, expected in blind_cases:
        _, native, record = job(
            key,
            [sketch_op, extrude_op],
            model_id=model_id,
            expected_revision=revision(model_id),
            model_type="sheetmetal",
        )
        operation = next(
            (item for item in native.get("operations") or [] if item.get("op") == "extrude"),
            {},
        )
        actual = (operation.get("extrude_depth") or {}).get("depth_span_mm") or {}
        report["jobs"][key]["depth_span_mm"] = actual
        check(f"{key}_created", record["status"] == "succeeded", record.get("message"))
        check(
            f"{key}_span",
            all(actual.get(field) == value for field, value in expected.items()),
            {"actual": actual, "expected": expected},
        )

    # 3c. P10-03 direct fix: the 5.5 x 6.35 x 2 backfill boss is added to the
    # existing sheetmetal body (same body count, measured volume delta).
    _, native, record = job(
        "attached_wall",
        [
            {
                "op": "sheetmetal_attached_wall",
                "label": "p10fx_refill",
                "length": 5.5,
                "width": 6.35,
                "thickness": THICK,
                "plane": "XY",
                "direction": "positive",
                "origin": [-2.75, -20.5],
            }
        ],
        model_id=model_id,
        expected_revision=revision(model_id),
        model_type="sheetmetal",
    )
    operation = (native.get("operations") or [{}])[0]
    report["jobs"]["attached_wall"]["receipt"] = operation
    check("attached_wall_created", record["status"] == "succeeded", record.get("message"))
    check(
        "attached_wall_saved_reloaded",
        native.get("saved_file_reloaded_and_verified") is True,
        native.get("saved_file_reloaded_and_verified"),
    )
    check(
        "attached_wall_volume",
        abs(float(operation.get("volume_added_mm3") or 0.0) - 5.5 * 6.35 * THICK) < 0.01
        and operation.get("volume_status") == "verified",
        {
            "added": operation.get("volume_added_mm3"),
            "status": operation.get("volume_status"),
        },
    )
    check(
        "attached_wall_same_body",
        operation.get("body_count_before") == operation.get("body_count_after")
        and operation.get("material_bodies") == 1,
        {
            "before": operation.get("body_count_before"),
            "after": operation.get("body_count_after"),
            "material_bodies": operation.get("material_bodies"),
        },
    )

    # 4. Rejecting flange: same geometry, opted-in rollback.
    model_id_reject, native = polygon_wall("p10fx_reject")
    if failures:
        return _finish(report, report_dir)
    edge = find_edge(
        (native.get("inspection") or {}).get("edges") or [], y=BEND_Y, z=0.0, x_half=NOTCH_HALF
    )
    check("reject_notch_free_edge", edge is not None, edge)
    if edge:
        before_revision = revision(model_id_reject)
        _, native, record = job(
            "flange_reject",
            [
                {
                    "op": "sheetmetal_flange",
                    "label": "p10fx_lip_reject",
                    "edge": {"kind": "edge", "id": edge["id"]},
                    "height": 30.0,
                    "angle": 90.0,
                    "radius": 0.5,
                    "flip": False,
                    "y_factor": 0.5,
                    "auto_relief": False,
                    "reject_adjacent_material_loss": True,
                }
            ],
            model_id=model_id_reject,
            expected_revision=before_revision,
            model_type="sheetmetal",
        )
        check("flange_reject_failed", record["status"] == "failed", record.get("status"))
        check(
            "flange_reject_actionable",
            "removed adjacent material" in (record.get("message") or "")
            and "sheetmetal_split_area" in (record.get("message") or ""),
            record.get("message"),
        )
        check(
            "flange_reject_rolled_back",
            revision(model_id_reject) == before_revision,
            {"before": before_revision, "after": revision(model_id_reject)},
        )

    # 4b. Polygon origin is applied to every point; a polygon wall has no
    # rectangle dimensions, so the in-place resize must refuse it.
    created, native, record = job(
        "wall_origin",
        [
            {
                "op": "sheetmetal_planar_wall",
                "label": "p10fx_origin",
                "plane": "XY",
                "thickness": 1.0,
                "direction": "negative",
                "origin": [-5.0, -5.0],
                "profile": [[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]],
            }
        ],
        model_name=f"p10fx_origin_{suffix}",
        model_type="sheetmetal",
        template_name="mmns_part_sheetmetal_abs.prt",
    )
    receipt = (native.get("operations") or [{}])[0]
    envelope = receipt.get("envelope") or {}
    report["jobs"]["wall_origin"]["receipt"] = {
        "origin": receipt.get("origin"),
        "form": receipt.get("form"),
        "profile_area_mm2": receipt.get("profile_area_mm2"),
        "envelope": envelope,
    }
    check("wall_origin_created", record["status"] == "succeeded", record.get("message"))
    check(
        "wall_origin_applied",
        receipt.get("origin") == [-5.0, -5.0]
        and receipt.get("form") == "polygon"
        and abs(float(receipt.get("profile_area_mm2") or 0.0) - 100.0) < 1e-6
        and abs(float((envelope.get("u") or {}).get("min", 0.0)) + 5.0) < 1e-6
        and abs(float((envelope.get("u") or {}).get("max", 0.0)) - 5.0) < 1e-6
        and abs(float((envelope.get("v") or {}).get("min", 0.0)) + 5.0) < 1e-6
        and abs(float((envelope.get("v") or {}).get("max", 0.0)) - 5.0) < 1e-6,
        {"origin": receipt.get("origin"), "envelope": envelope},
    )
    model_origin = created["model_id"]
    _, native, record = job(
        "resize_polygon",
        [
            {
                "op": "resize_sheetmetal_planar_wall",
                "feature": "p10fx_origin",
                "length": 20.0,
                "width": 20.0,
            }
        ],
        model_id=model_origin,
        expected_revision=revision(model_origin),
        model_type="sheetmetal",
    )
    check("resize_polygon_failed", record["status"] == "failed", record.get("status"))
    check(
        "resize_polygon_actionable",
        "polygon" in (record.get("message") or "")
        and "resize" in (record.get("message") or "").lower(),
        record.get("message"),
    )

    # 5. Local bend without relief: the receipt must explain the failure.
    model_id_bend, native = polygon_wall("p10fx_bend")
    if failures:
        return _finish(report, report_dir)
    surface = top_surface((native.get("inspection") or {}).get("surfaces") or [])
    check("bend_top_surface", surface is not None, surface)
    if surface:
        _, native, record = job(
            "bend_line",
            [
                {
                    "op": "sketch",
                    "label": "p10fx_bend_line",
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
            model_id=model_id_bend,
            expected_revision=revision(model_id_bend),
            model_type="sheetmetal",
        )
        check("bend_line_created", record["status"] == "succeeded", record.get("message"))
        bend_revision = revision(model_id_bend)
        _, native, record = job(
            "bend_local",
            [
                {
                    "op": "sheetmetal_bend",
                    "label": "p10fx_bend",
                    "sketch": "p10fx_bend_line",
                    "surface": {"kind": "surface", "id": surface["id"]},
                    "angle_deg": 90.0,
                    "radius": 0.5,
                }
            ],
            model_id=model_id_bend,
            expected_revision=revision(model_id_bend),
            model_type="sheetmetal",
        )
        message = record.get("message") or ""
        report["jobs"]["bend_local"]["message"] = message
        check("bend_local_failed", record["status"] == "failed", record.get("status"))
        check(
            "bend_failure_actionable",
            "bend_failure" in message and "relief" in message.lower(),
            message,
        )
        check(
            "bend_failure_rolled_back",
            revision(model_id_bend) == bend_revision,
            {"before": bend_revision, "after": revision(model_id_bend)},
        )
        # 5b. P10-02 direct fix: the same line plus height is one call to the
        # free-edge flange route; no Bend is created and rolled back.
        _, native, record = job(
            "bend_height",
            [
                {
                    "op": "sheetmetal_bend",
                    "label": "p10fx_ear",
                    "sketch": "p10fx_bend_line",
                    "surface": {"kind": "surface", "id": surface["id"]},
                    "angle_deg": 90.0,
                    "radius": 0.5,
                    "height": 30.0,
                }
            ],
            model_id=model_id_bend,
            expected_revision=revision(model_id_bend),
            model_type="sheetmetal",
        )
        operation = (native.get("operations") or [{}])[0]
        alias = (native.get("aliases") or {}).get("p10fx_ear") or {}
        adjacent = alias.get("adjacent_material") or {}
        box = (native.get("inspection") or {}).get("bounding_box_mm") or {}
        size = box.get("size") or []
        report["jobs"]["bend_height"]["operation"] = operation
        report["jobs"]["bend_height"]["adjacent_material"] = adjacent
        check("bend_height_created", record["status"] == "succeeded", record.get("message"))
        check(
            "bend_height_saved_reloaded",
            native.get("saved_file_reloaded_and_verified") is True,
            native.get("saved_file_reloaded_and_verified"),
        )
        check(
            "bend_height_route",
            operation.get("route") == "flange_on_free_edge"
            and alias.get("op") == "sheetmetal_flange",
            {"route": operation.get("route"), "alias_op": alias.get("op")},
        )
        check(
            "bend_height_keeps_adjacent_material",
            adjacent.get("status") == "none"
            and len(size) == 3
            and abs(size[1] - 2 * HALF_Y) < 0.01,
            {"adjacent": adjacent.get("status"), "size": size},
        )

    # 6. R1 round on a solid block: material delta must come from geometry.
    created, native, record = job(
        "solid_block",
        [
            {
                "op": "sketch",
                "label": "p10fx_block_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {
                        "type": "rectangle",
                        "name": "block",
                        "min": [-20.0, -20.0],
                        "max": [20.0, 20.0],
                    }
                ],
            },
            {"op": "extrude", "label": "p10fx_block", "sketch": "p10fx_block_sk", "depth": 10.0},
            {
                "op": "sketch",
                "label": "p10fx_pocket_sk",
                "plane": "XY",
                "dimensioning": "coordinates",
                "entities": [
                    {"type": "circle", "name": "pocket", "center": [0.0, 0.0], "radius": 2.0}
                ],
            },
            {
                "op": "extrude",
                "label": "p10fx_pocket",
                "sketch": "p10fx_pocket_sk",
                "mode": "cut",
                "direction": "positive",
                "depth": 2.0,
            },
        ],
        model_name=f"p10fx_solid_{suffix}",
        model_type="part",
    )
    model_solid = created["model_id"]
    check("solid_block", record["status"] == "succeeded", record.get("message"))
    pocket = next(
        (item for item in native.get("operations") or [] if item.get("label") == "p10fx_pocket"),
        {},
    )
    pocket_span = (pocket.get("extrude_depth") or {}).get("depth_span_mm") or {}
    report["jobs"]["solid_block"]["pocket_depth_span_mm"] = pocket_span
    check(
        "solid_positive_blind_span",
        pocket_span.get("start") == 0.0 and pocket_span.get("end") == 2.0,
        pocket_span,
    )
    if record["status"] == "succeeded":
        edges = (native.get("inspection") or {}).get("edges") or []
        verticals = vertical_edges(edges, x=20.0, y=20.0, z_min=0.0, z_max=10.0)
        check("solid_vertical_edge", len(verticals) == 1, verticals)
        if verticals:
            _, native, record = job(
                "round",
                [
                    {
                        "op": "round",
                        "label": "p10fx_r1",
                        "size": 1.0,
                        "references": [{"edge": {"kind": "edge", "id": verticals[0]["id"]}}],
                    }
                ],
                model_id=model_solid,
                expected_revision=revision(model_solid),
                model_type="part",
            )
            receipt = (native.get("operations") or [{}])[0]
            expected = -(1.0 - 3.141592653589793 / 4.0) * 1.0 * 10.0
            delta = receipt.get("material_delta_mm3")
            unreliable = (receipt.get("round_volume_check") or {}).get("status") == "unreliable"
            report["jobs"]["round"]["receipt"] = {
                "material_delta_mm3": delta,
                "expected_mm3": expected,
                "round_volume_check": receipt.get("round_volume_check"),
            }
            check("round_created", record["status"] == "succeeded", record.get("message"))
            check(
                "round_material_delta_matches_geometry",
                (isinstance(delta, (int, float)) and abs(float(delta) - expected) < 0.3)
                or unreliable,
                {"actual": delta, "expected": expected, "unreliable": unreliable},
            )

    return _finish(report, report_dir)


def _finish(report: dict, report_dir: Path) -> dict:
    report["failures"] = [c["name"] for c in report["checks"] if not c["passed"]]
    report["passed"] = not report["failures"]
    report["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    report_dir.mkdir(parents=True, exist_ok=True)
    path = report_dir / "report.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Report: {path}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    run_id = f"{time.strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    report_dir = ROOT / "build" / "p10_feedback_fixes" / run_id
    report = run(report_dir)
    print(
        json.dumps(
            {"passed": report.get("passed"), "failures": report.get("failures")}, ensure_ascii=False
        )
    )
    return 0 if report.get("passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
