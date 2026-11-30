"""FEAT-101 3A driver: the section/guide mesh precheck of creo_surface_loft.

Default mode is offline: it checks the wiring without any Creo session - the
schema admits the four inputs below, the capability and tool text name the
rejection code, the panel route runs the precheck before its macro and the tree
route before ProFeatureCreate, the compact projection trims the per-pair table,
and the reference documents the block.

``--live --confirm-session-usable`` submits four inputs to the local Creo
session. All use three 40 mm sections 20 mm apart (z = 0 / 20 / 40) and two
straight guides at x = 0 and x = 40 unless stated:

* clean - both guides drawn in section order: the panel loft builds the
  40 x 40 mm rectangle (1600.0 mm2); precheck.summary.ok_pairs = 6 with no
  finding, every order is forward through sections [1, 2, 3], the compact poll
  carries the block without ``pairs`` while the full read carries 6 ok pairs,
  and the result is saved, reloaded and verified;
* reversed - guide 2 drawn from the last section back to the first: the job
  fails with SURFACE_LOFT_PRECHECK_REJECTED, one ``reversed`` finding names
  guide 2 against guide 1 and suggested_reverse = [{index: 1, number: 2}];
* missed - guide 2 moved to x = 55 (15 mm past the section ends): three
  ``missed`` findings, one per section, each reporting the 15.00 mm gap;
* multi_crossing - guide 2 is a 290 degree arc that crosses section 2 twice
  (at x = 40 and again at x = 0): one ``multi_crossing`` finding names guide 2
  and section 2 with two crossings.
Every blocked group also proves the refusal happened before the panel
(panel_never_opened with the dialog/macro attestation) and that the model holds
no loft: no quilt exists.

Usage (PowerShell, repo root):
  .venv\\Scripts\\python.exe tools\\test_feat101_loft_smoothness.py
  .venv\\Scripts\\python.exe tools\\test_feat101_loft_smoothness.py --live --confirm-session-usable
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(__file__).resolve().parent
for entry in (str(ROOT), str(TOOLS)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import test_surface_loft_multisection as harness  # noqa: E402

SECTION_LENGTH_MM = 40.0
SECTION_GAP_MM = 20.0
#: Three coplanar 40 mm sections 20 mm apart with straight guides: the only
#: surface through all of them is the 40 x 40 mm rectangle.
THREE_SECTION_AREA_MM2 = 1600.0
AREA_TOLERANCE_MM2 = 5.0
#: The missed guide sits this far past the section ends (x = 40).
MISSED_GUIDE_X_MM = 55.0
MISSED_GAP_MM = MISSED_GUIDE_X_MM - SECTION_LENGTH_MM
#: The loop guide: a 290 degree arc, centre (20, 0, 20) radius 20, from (20, 0, 0)
#: through (40, 0, 20) and (20, 0, 40) back to (0, 0, 20).
LOOP_RADIUS_MM = 20.0
LOOP_SWEEP_DEG = 290.0
REJECTION = "SURFACE_LOFT_PRECHECK_REJECTED"


def line_sketch(label: str, plane: str, offset: float, start, end) -> dict:
    return {
        "op": "sketch",
        "label": label,
        "plane": plane,
        "offset": offset,
        "entities": [{"type": "line", "name": "c", "start": start, "end": end}],
    }


def sections() -> list[dict]:
    return [
        line_sketch("sec_a", "XY", 0.0, [0.0, 0.0], [SECTION_LENGTH_MM, 0.0]),
        line_sketch("sec_b", "XY", SECTION_GAP_MM, [0.0, 0.0], [SECTION_LENGTH_MM, 0.0]),
        line_sketch("sec_c", "XY", 2 * SECTION_GAP_MM, [0.0, 0.0], [SECTION_LENGTH_MM, 0.0]),
    ]


def left_guide() -> dict:
    return line_sketch("guide_left", "XZ", 0.0, [0.0, 0.0], [0.0, 2 * SECTION_GAP_MM])


def right_guide(start, end) -> dict:
    return line_sketch("guide_right", "XZ", 0.0, start, end)


def panel_positions(labels: list[str]) -> list[dict]:
    """The panel route takes each sketch as {label, open_confirmed} (BUG-120/D1)."""
    return [{"label": label, "open_confirmed": True} for label in labels]


def loft() -> dict:
    return {
        "op": "surface_loft",
        "label": "guided_loft",
        "creation_route": "resident_panel",
        "sections": panel_positions(["sec_a", "sec_b", "sec_c"]),
        "interpolation": "smooth",
        "guides": panel_positions(["guide_left", "guide_right"]),
    }


def clean_plan() -> list[dict]:
    return [
        *sections(),
        left_guide(),
        right_guide([SECTION_LENGTH_MM, 0.0], [SECTION_LENGTH_MM, 2 * SECTION_GAP_MM]),
        loft(),
    ]


def reversed_plan() -> list[dict]:
    """Guide 2 drawn from the last section back to the first."""
    return [
        *sections(),
        left_guide(),
        right_guide([SECTION_LENGTH_MM, 2 * SECTION_GAP_MM], [SECTION_LENGTH_MM, 0.0]),
        loft(),
    ]


def missed_plan() -> list[dict]:
    """Guide 2 parallel to the others, 15 mm past the section ends."""
    return [
        *sections(),
        left_guide(),
        right_guide([MISSED_GUIDE_X_MM, 0.0], [MISSED_GUIDE_X_MM, 2 * SECTION_GAP_MM]),
        loft(),
    ]


def multi_plan() -> list[dict]:
    """Guide 2 loops: section 2 is crossed at x = 40 and again at x = 0."""
    loop = {
        "op": "sketch",
        "label": "guide_right",
        "plane": "XZ",
        "offset": 0.0,
        "entities": [
            {
                "type": "arc",
                "name": "g",
                "center": [LOOP_RADIUS_MM, SECTION_GAP_MM],
                "radius": LOOP_RADIUS_MM,
                "start_angle": 270.0,
                "sweep_deg": LOOP_SWEEP_DEG,
                "dir": 1,
            }
        ],
    }
    return [*sections(), left_guide(), loop, loft()]


def case_offline() -> dict:
    from creo_mechdog import capabilities, operation_results
    from creo_mechdog.job_projection import SURFACE_LOFT_KEYS
    from creo_mechdog.schema import validate_operations

    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: dict | None = None) -> None:
        checks.append({"check": name, "ok": bool(ok), **({"detail": detail} if detail else {})})

    for name, plan in (
        ("clean", clean_plan()),
        ("reversed", reversed_plan()),
        ("missed", missed_plan()),
        ("multi_crossing", multi_plan()),
    ):
        try:
            validated = validate_operations(plan)
            check(
                f"schema_admits_{name}",
                validated[-1]["op"] == "surface_loft"
                and len(validated[-1]["guides"]) == 2
                and len(validated[-1]["sections"]) == 3,
            )
        except ValueError as error:
            check(f"schema_admits_{name}", False, {"error": str(error)[:200]})

    families = capabilities.families()
    published_text = json.dumps(families.get("surface_loft"), ensure_ascii=False)
    check("capability_names_the_rejection_code", REJECTION in published_text)
    server = (ROOT / "src" / "creo_mechdog" / "server.py").read_text(encoding="utf-8")
    check("tool_description_names_the_rejection_code", REJECTION in server)

    panel = (ROOT / "native" / "panel_run.h").read_text(encoding="utf-8")
    precheck_at = panel.find("mechdog_loft_precheck_sdk::run")
    macro_at = panel.find('"submitting_macro"')
    check(
        "panel_route_prechecks_before_the_macro",
        0 <= precheck_at < macro_at,
        {"precheck_at": precheck_at, "macro_at": macro_at},
    )
    check(
        "panel_route_stages_the_rejection",
        f'"{REJECTION}: "' in panel and 'detail["precheck"] = precheck_json' in panel,
    )

    tree = (ROOT / "native" / "surface_loft.cpp").read_text(encoding="utf-8")
    check(
        "tree_route_prechecks_before_the_feature",
        0 <= tree.find("mechdog_loft_precheck_sdk::run") < tree.find("ProFeatureCreate"),
    )
    check("tree_route_stages_the_rejection", f'"{REJECTION}: "' in tree)

    sample = {
        "contract": "loft-precheck-v1",
        "status": "checked",
        "blocking": True,
        "summary": {"ok_pairs": 0, "findings": 1},
        "findings": [{"kind": "missed"}],
        "orders": [{"direction": "forward"}],
        "suggested_reverse": [],
        "closed_unchecked": [],
        "unverified": [],
        "pairs": [{"kind": "ok"}] * 6,
    }
    compact = operation_results.compact_loft_precheck(sample)
    check(
        "compact_projection_keeps_the_verdict_without_pairs",
        "pairs" not in compact and compact.get("summary") == sample["summary"],
    )
    check("compact_operation_keeps_precheck", "precheck" in SURFACE_LOFT_KEYS)
    check("failed_evidence_keeps_precheck", "precheck" in operation_results.FAILED_EVIDENCE_KEYS)

    reference = (ROOT / "docs" / "REFERENCE_SYNTAX.md").read_text(encoding="utf-8")
    check(
        "reference_documents_the_block",
        REJECTION in reference and "suggested_reverse" in reference,
    )
    backlog = (ROOT / "docs" / "BACKLOG.md").read_text(encoding="utf-8")
    check(
        "work_item_registered",
        "FEAT-101" in backlog and (ROOT / "docs" / "work-items" / "FEAT-101.md").exists(),
    )

    return {"mode": "offline", "passed": all(item["ok"] for item in checks), "checks": checks}


async def job_view(client, job_id: str, detail: str = "compact", sections=None) -> dict:
    arguments: dict[str, Any] = {"job_id": job_id, "detail": detail}
    if sections:
        arguments["sections"] = sections
    return await harness.call_tool(client, "creo_get_job", arguments)


async def blocked_evidence(client, state: dict, name: str, check) -> dict:
    """Common proof for the three blocked groups; returns the compact precheck."""
    job_id = state.get("job_id")
    loft_record = harness.operation_of(state, "surface_loft")
    check(f"{name}_job_failed", state.get("status") == "failed", {"status": state.get("status")})
    check(
        f"{name}_rejection_code_reported",
        REJECTION in json.dumps(state, ensure_ascii=False),
        {"message": str(state.get("message"))[:300]},
    )
    precheck = loft_record.get("precheck")
    check(
        f"{name}_compact_block_carries_the_verdict_not_the_pairs",
        isinstance(precheck, dict)
        and precheck.get("blocking") is True
        and precheck.get("status") == "checked"
        and "pairs" not in precheck,
        None if isinstance(precheck, dict) else {"precheck": precheck},
    )
    if not job_id:
        check(f"{name}_receipt_available", False, {"job_id": job_id})
        return precheck if isinstance(precheck, dict) else {}

    # panel_receipt is not a selectable block name: naming any section filters every
    # other result key out, so the receipt is read from the plain compact view.
    receipt_view = await job_view(client, job_id, "compact")
    receipt = (receipt_view.get("result") or {}).get("panel_receipt") or {}
    preopen = receipt.get("panel_preopen") or {}
    check(
        f"{name}_panel_never_opened",
        receipt.get("panel_never_opened") is True
        and preopen.get("no_dialog_opened") is True
        and preopen.get("macro_submitted") is False,
        {"phase": preopen.get("phase"), "receipt_status": receipt.get("status")},
    )
    check(
        f"{name}_receipt_carries_the_block",
        isinstance(receipt.get("precheck"), dict) and receipt["precheck"].get("blocking") is True,
    )

    model_id = state.get("model_id")
    if model_id:
        quilts = await harness.model_section(client, model_id, "quilts")
        features = await harness.model_section(client, model_id, "features")
        loft_features = [
            feature
            for feature in features
            if "guided_loft" in json.dumps(feature, ensure_ascii=False)
            or "LOFT" in str(feature.get("type_name", "")).upper()
        ]
        check(
            f"{name}_model_holds_no_loft",
            not quilts and not loft_features,
            {"quilts": len(quilts), "loft_features": len(loft_features), "features": len(features)},
        )
    else:
        check(f"{name}_model_holds_no_loft", True, {"note": "the failed job named no model"})
    return precheck if isinstance(precheck, dict) else {}


async def case_live() -> dict:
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
            return {"mode": "live", "passed": False, "checks": checks, "jobs": jobs}

        capabilities = await harness.call_tool(client, "creo_capabilities", {})
        check("surface_loft_published", "surface_loft" in (capabilities.get("operations") or []))

        # The panel route is admitted only while the resident callback carries the
        # deployed payload; a version mismatch is refused before any job exists.
        callback = await harness.call_tool(client, "creo_callback_status", {})
        callback_detail = {
            key: callback.get(key)
            for key in ("readiness", "reason", "registration_status", "next_action", "dll_sha256")
        }
        check(
            "callback_payload_ready",
            callback.get("readiness") == "ready",
            callback_detail,
        )
        if callback.get("readiness") != "ready":
            return {
                "mode": "live",
                "passed": False,
                "checks": checks,
                "jobs": jobs,
                "callback": callback,
            }

        # 1) Clean mesh: the loft builds and the block is trimmed only in compact views.
        clean = await harness.submit(client, clean_plan())
        remember(clean)
        check(
            "clean_job_succeeded",
            clean.get("status") == "succeeded",
            {"status": clean.get("status"), "message": str(clean.get("message"))[:400]},
        )
        clean_loft = harness.operation_of(clean, "surface_loft")
        # The panel route reports the measured area on the receipt's geometry check;
        # the tree route's surface_area_mm2 is accepted when present.
        receipt = (await job_view(client, clean["job_id"], "compact")).get("result") or {}
        receipt = receipt.get("panel_receipt") or {}
        area = clean_loft.get("surface_area_mm2") or (receipt.get("geometry_check") or {}).get(
            "area_mm2"
        )
        check(
            "clean_area_is_the_rectangle",
            isinstance(area, (int, float))
            and abs(area - THREE_SECTION_AREA_MM2) <= AREA_TOLERANCE_MM2,
            {"area_mm2": area, "source": "panel_receipt.geometry_check"},
        )
        check("clean_saved_reloaded_and_verified", harness.saved_verified(clean))
        compact_block = clean_loft.get("precheck") or {}
        summary = compact_block.get("summary") or {}
        check(
            "clean_compact_block",
            compact_block.get("status") == "checked"
            and compact_block.get("blocking") is False
            and summary.get("ok_pairs") == 6
            and summary.get("findings") == 0
            and compact_block.get("findings") == []
            and "pairs" not in compact_block,
            {"summary": summary, "status": compact_block.get("status")},
        )
        orders = compact_block.get("orders") or []
        check(
            "clean_orders_forward",
            len(orders) == 2
            and all(order.get("direction") == "forward" for order in orders)
            and all(order.get("section_order") == [1, 2, 3] for order in orders),
            {
                "orders": [
                    {k: o.get(k) for k in ("guide_number", "direction", "section_order")}
                    for o in orders
                ]
            },
        )
        pairs = (receipt.get("precheck") or {}).get("pairs") or []
        check(
            "clean_full_block_lists_six_ok_pairs",
            len(pairs) == 6
            and all(pair.get("kind") == "ok" and pair.get("crossings") == 1 for pair in pairs)
            and {(p.get("guide_number"), p.get("section_number")) for p in pairs}
            == {(guide, section) for guide in (1, 2) for section in (1, 2, 3)},
            {
                "pairs": [
                    {k: p.get(k) for k in ("guide_number", "section_number", "kind", "crossings")}
                    for p in pairs
                ]
            },
        )
        receipt_block = receipt.get("precheck") or {}
        check(
            "clean_receipt_carries_the_full_block",
            isinstance(receipt_block, dict) and len(receipt_block.get("pairs") or []) == 6,
        )

        # 2) Reversed guide: named against the forward majority.
        reversed_state = await harness.submit(client, reversed_plan())
        remember(reversed_state)
        reversed_block = await blocked_evidence(client, reversed_state, "reversed", check)
        findings = reversed_block.get("findings") or []
        check(
            "reversed_names_guide_2_against_guide_1",
            len(findings) == 1
            and findings[0].get("kind") == "reversed"
            and findings[0].get("guide_number") == 2
            and findings[0].get("reference_guide_numbers") == [1],
            {"findings": findings[:3]},
        )
        check(
            "reversed_message_is_fixed",
            bool(findings)
            and findings[0].get("message")
            == "第 2 条导线方向（reverse）与第 1 条导线（forward）相反，建议反向该导线",
            {"message": findings[0].get("message") if findings else None},
        )
        check(
            "reversed_suggests_guide_2",
            [item.get("number") for item in reversed_block.get("suggested_reverse") or []] == [2]
            and all(
                item.get("index") == 1 for item in reversed_block.get("suggested_reverse") or []
            ),
            {"suggested_reverse": reversed_block.get("suggested_reverse")},
        )

        # 3) Missed guide: one finding per section with the measured gap.
        missed_state = await harness.submit(client, missed_plan())
        remember(missed_state)
        missed_block = await blocked_evidence(client, missed_state, "missed", check)
        missed_findings = missed_block.get("findings") or []
        check(
            "missed_names_each_section",
            len(missed_findings) == 3
            and all(
                f.get("kind") == "missed" and f.get("guide_number") == 2 for f in missed_findings
            )
            and [f.get("section_number") for f in missed_findings] == [1, 2, 3],
            {
                "findings": [
                    {k: f.get(k) for k in ("kind", "guide_number", "section_number", "message")}
                    for f in missed_findings
                ]
            },
        )
        check(
            "missed_reports_the_15_mm_gap",
            bool(missed_findings)
            and all(
                f"最近距离 {MISSED_GAP_MM:.2f} mm" in str(f.get("message")) for f in missed_findings
            ),
        )

        # 4) Multi-crossing guide: section 2 is crossed twice.
        multi_state = await harness.submit(client, multi_plan())
        remember(multi_state)
        multi_block = await blocked_evidence(client, multi_state, "multi_crossing", check)
        multi_findings = multi_block.get("findings") or []
        check(
            "multi_crossing_names_guide_2_section_2",
            len(multi_findings) == 1
            and multi_findings[0].get("kind") == "multi_crossing"
            and multi_findings[0].get("guide_number") == 2
            and multi_findings[0].get("section_number") == 2
            and multi_findings[0].get("crossings") == 2,
            {"findings": multi_findings[:3]},
        )
        check(
            "multi_crossing_summary",
            (multi_block.get("summary") or {}).get("multi_crossing_pairs") == 1
            and (multi_block.get("summary") or {}).get("ok_pairs") == 5,
            {"summary": multi_block.get("summary")},
        )

    return {
        "mode": "live",
        "passed": all(item["ok"] for item in checks),
        "checks": checks,
        "jobs": jobs,
        "callback": callback,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--confirm-session-usable", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.live and not args.confirm_session_usable:
        parser.error("--live requires --confirm-session-usable")

    report = asyncio.run(case_live()) if args.live else case_offline()
    output = args.output or (ROOT / "build" / "feat101_3a" / f"{datetime.now():%Y%m%dT%H%M%S}.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    failed = [item["check"] for item in report["checks"] if not item["ok"]]
    print(
        json.dumps(
            {
                "mode": report["mode"],
                "passed": report["passed"],
                "failed": failed,
                "report": str(output),
            },
            ensure_ascii=False,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
