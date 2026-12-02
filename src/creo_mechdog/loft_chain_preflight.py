"""Check a proposed loft's ordered curve chains against a model-space endpoint snapshot.

Run python -m creo_mechdog.loft_chain_preflight --example for a complete JSON input.
A snapshot may reuse curve receipts, surface-group open_edge_records, and edge-nearest
rows. Coordinates are in mm. Checks use supplied endpoint pairs only.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StrictBool, StrictInt, ValidationError, field_validator

from creo_mechdog.schema_base import Label, StrictModel
from creo_mechdog.surface_ops import (
    LOFT_CHAIN_KINDS,
    LOFT_POINT_KINDS,
    loft_input_key,
    normalize_loft_feature_refs,
)

MAX_CHAIN_MEMBERS = 256
MAX_SNAPSHOT_RECORDS = (32 + 8) * MAX_CHAIN_MEMBERS

Identifier = Annotated[StrictInt, Field(ge=0, le=2147483647)]
Point = tuple[float, float, float]
Ends = tuple[Point, Point]


class SingleReference(StrictModel):
    kind: Literal["curve", "edge", "point"]
    id: Identifier


class CurveChain(StrictModel):
    kind: Literal["curve_chain"]
    ids: Annotated[list[Identifier], Field(min_length=2, max_length=MAX_CHAIN_MEMBERS)]


class Sketch(StrictModel):
    label: Label
    open_confirmed: StrictBool


class DatumPointFeature(StrictModel):
    kind: Literal["datum_point_feature"]
    label: Label


Position = SingleReference | CurveChain | Sketch | DatumPointFeature | Label | Identifier


class SnapshotPlan(StrictModel):
    model_id: Annotated[str, Field(min_length=1)]
    revision: Annotated[StrictInt, Field(ge=0)]
    tolerance_mm: Annotated[float, Field(strict=True, gt=0)] = 0.01
    geometry: Annotated[list[dict[str, Any]], Field(max_length=MAX_SNAPSHOT_RECORDS)]
    sections: Annotated[list[Position], Field(min_length=2, max_length=32)]
    guides: Annotated[list[Position], Field(max_length=8)] = Field(default_factory=list)

    @field_validator("sections", "guides", mode="before")
    @classmethod
    def normalize_feature_refs(cls, values, info):
        return normalize_loft_feature_refs(values, info.field_name)


def _endpoints(row: dict, path: str) -> Ends:
    points = row.get("endpoints_mm")
    if points is None and isinstance(row.get("endpoints"), list):
        # creo_measure_edge_nearest carries the parameter alongside each endpoint.
        ends = row["endpoints"]
        if len(ends) == 2 and all(isinstance(end, dict) for end in ends):
            points = [end.get("point_mm") for end in ends]
            if [end.get("parameter") for end in ends] != [0, 1]:
                raise ValueError(f"{path}.endpoints must be ordered at parameters 0 and 1")
    if not isinstance(points, list) or len(points) != 2:
        raise ValueError(f"{path} requires two measured endpoints_mm in model coordinates")
    for xyz in points:
        if not isinstance(xyz, list) or len(xyz) != 3:
            raise ValueError(f"{path}.endpoints_mm requires two XYZ triples")
        try:
            valid = all(type(x) in (int, float) and math.isfinite(x) for x in xyz)
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError(f"{path}.endpoints_mm coordinates must be finite numbers")
    return tuple(points[0]), tuple(points[1])


def _distance(a: Point, b: Point) -> float:
    value = math.dist(a, b)
    if not math.isfinite(value):
        raise ValueError("endpoint distance is outside the finite mm range")
    return value


def _snapshot(plan: SnapshotPlan) -> dict[tuple[str, int], Ends]:
    lookup = {}
    for index, row in enumerate(plan.geometry):
        path = f"geometry[{index}]"
        if row.get("model_id", plan.model_id) != plan.model_id or (
            "revision" in row
            and (type(row["revision"]) is not int or row["revision"] != plan.revision)
        ):
            raise ValueError(f"{path} belongs to a different model_id or revision")
        kinds = [kind for kind in LOFT_CHAIN_KINDS if f"{kind}_id" in row]
        if "kind" in row and "id" in row and row["kind"] in LOFT_CHAIN_KINDS:
            kind = row["kind"]
            identifier = row["id"]
            if kinds and (
                kinds != [kind]
                or row[f"{kind}_id"] != identifier
                or type(row[f"{kind}_id"]) is not int
            ):
                raise ValueError(f"{path} has conflicting geometry identities")
        elif len(kinds) == 1:
            kind = kinds[0]
            identifier = row[f"{kind}_id"]
        else:
            raise ValueError(f"{path} needs exactly one curve_id, edge_id or typed geometry id")
        if type(identifier) is not int or not 0 <= identifier <= 2147483647:
            raise ValueError(f"{path}.{kind}_id must be a nonnegative 32-bit integer")
        key = (kind, identifier)
        if key in lookup:
            raise ValueError(f"{path} duplicates {kind} {identifier} in the snapshot")
        lookup[key] = _endpoints(row, path)
    return lookup


def _chain(members: list[tuple[str, int]], ends: list[Ends], tolerance: float) -> dict:
    """Pair endpoints directly within tolerance, preserving requested member order."""
    partners: dict[tuple[int, int], tuple[int, int]] = {}
    for i, segment in enumerate(ends):
        if _distance(*segment) <= tolerance:
            return {"issue": "member_endpoints_coincident", "member_id": members[i][1]}
        for j in range(i):
            for side, point in enumerate(segment):
                for other_side, other in enumerate(ends[j]):
                    if _distance(point, other) > tolerance:
                        continue
                    a, b = (i, side), (j, other_side)
                    if a in partners or b in partners:
                        return {
                            "issue": "branch_or_ambiguous_match",
                            "member_id": members[i][1],
                            "other_member_id": members[j][1],
                        }
                    partners[a], partners[b] = b, a

    # For a two-member loop either orientation works. Prefer the first member's
    # stored direction so the receipt is deterministic, without reordering ids.
    for initial in (0, 1):
        start_sides = [initial]
        for i in range(len(ends) - 1):
            nxt = partners.get((i, 1 - start_sides[-1]))
            if nxt is None or nxt[0] != i + 1:
                break
            start_sides.append(nxt[1])
        else:
            gaps = [
                _distance(ends[i][1 - start_sides[i]], ends[i + 1][start_sides[i + 1]])
                for i in range(len(ends) - 1)
            ]
            close_gap = _distance(ends[-1][1 - start_sides[-1]], ends[0][start_sides[0]])
            return {
                "members": [
                    {"kind": kind, "id": identifier, "reversed": bool(side)}
                    for (kind, identifier), side in zip(members, start_sides, strict=True)
                ],
                "junction_gaps_mm": gaps,
                "end_gap_mm": close_gap,
                "endpoint_relation": "closed" if close_gap <= tolerance else "open",
            }
    for i in range(len(ends) - 1):
        distance = min(_distance(a, b) for a in ends[i] for b in ends[i + 1])
        if distance > tolerance:
            return {
                "issue": "ordered_members_disconnected",
                "member_id": members[i][1],
                "next_member_id": members[i + 1][1],
                "nearest_end_gap_mm": distance,
            }
    return {"issue": "inconsistent_member_order"}


def preflight(payload: dict) -> dict:
    """Return endpoint evidence. Malformed input raises ValueError; no Creo calls are made."""
    plan = SnapshotPlan.model_validate(payload)
    geometry = _snapshot(plan)
    if len(plan.guides) == 1:
        raise ValueError("guides require zero or at least two positions")
    findings = []
    report = {
        "model_id": plan.model_id,
        "revision": plan.revision,
        "tolerance_mm": plan.tolerance_mm,
        "evidence": "supplied_model_space_endpoints_mm",
        "live_verified": False,
        "unchecked": [
            "model_item_identity",
            "curve_interior_and_section_guide_intersections",
            "kernel_topology_and_regeneration",
            "host_route_availability",
        ],
        "findings": findings,
    }
    seen = {}
    measured_count = 0
    convergence_position = None
    for field, positions in (("sections", plan.sections), ("guides", plan.guides)):
        results = []
        report[field] = results
        for index, ref in enumerate(positions):
            path = f"{field}[{index}]"
            raw = ref.model_dump() if isinstance(ref, StrictModel) else ref
            result = {"position": path, "reference": raw}
            results.append(result)
            if isinstance(ref, CurveChain):
                result["input_form_routes"] = []
                keys = [("curve", identifier) for identifier in ref.ids]
            else:
                result["input_form_routes"] = ["element_tree"]
                keys = [loft_input_key(raw)]
                if isinstance(ref, Sketch):
                    result["input_form_routes"] = ["resident_panel"] if ref.open_confirmed else []
                elif isinstance(ref, DatumPointFeature):
                    result["input_form_routes"].append("resident_panel")
            for key in keys:
                if key in seen:
                    findings.append(
                        {
                            "position": path,
                            "issue": "repeated_member",
                            "member": key,
                            "first_position": seen[key],
                        }
                    )
                else:
                    seen[key] = path
            kind = keys[0][0]
            if kind in LOFT_POINT_KINDS:
                if (
                    field != "sections"
                    or index not in (0, len(positions) - 1)
                    or convergence_position
                ):
                    findings.append({"position": path, "issue": "invalid_convergence_point"})
                convergence_position = path
            if kind not in LOFT_CHAIN_KINDS:
                result["endpoint_relation"] = "unmeasured"
                if isinstance(ref, Sketch) and not ref.open_confirmed:
                    findings.append({"position": path, "issue": "sketch_open_unconfirmed"})
                continue
            missing = [key for key in keys if key not in geometry]
            if missing:
                findings.append(
                    {"position": path, "issue": "missing_snapshot_member", "members": missing}
                )
                continue
            if isinstance(ref, CurveChain):
                topology = _chain(keys, [geometry[key] for key in keys], plan.tolerance_mm)
                if "issue" in topology:
                    findings.append({"position": path, **topology})
                else:
                    result.update(topology)
            else:
                distance = _distance(*geometry[keys[0]])
                result["end_gap_mm"] = distance
                result["endpoint_relation"] = "closed" if distance <= plan.tolerance_mm else "open"
            if "endpoint_relation" in result:
                measured_count += 1
    report["measured_positions"] = measured_count
    report["total_positions"] = len(plan.sections) + len(plan.guides)
    if not measured_count and not findings:
        findings.append({"issue": "no_endpoint_evidence"})
    if findings:
        report["status"] = "failed"
    elif measured_count < report["total_positions"]:
        report["status"] = "incomplete"
    else:
        report["status"] = "passed"
    report["passed"] = report["status"] == "passed"
    return report


def example() -> dict:
    """A two-member section with its last curve stored in reverse, and an edge section."""
    return {
        "model_id": "example_part",
        "revision": 1,
        "tolerance_mm": 0.01,
        "geometry": [
            {"curve_id": 0, "endpoints_mm": [[0, 0, 0], [5, 1, 0]]},
            {"curve_id": 1, "endpoints_mm": [[10, 0, 0], [5, 1, 0]]},
            {"edge_id": 0, "endpoints_mm": [[0, 0, 5], [10, 0, 5]]},
        ],
        "sections": [{"kind": "curve_chain", "ids": [0, 1]}, {"kind": "edge", "id": 0}],
        "guides": [],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--example", action="store_true", help="print a complete example JSON")
    group.add_argument("input", nargs="?", help="input JSON path, or - for stdin")
    args = parser.parse_args()
    if args.example:
        result = example()
    else:
        try:
            data = (
                sys.stdin.read() if args.input == "-" else Path(args.input).read_text("utf-8-sig")
            )
            result = preflight(json.loads(data))
        except (ValueError, OverflowError, OSError) as exc:
            message = str(exc)
            if isinstance(exc, ValidationError):
                message = "; ".join(
                    f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in exc.errors()
                )
            result = {"passed": False, "issue": "invalid_input", "message": message}
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result.get("passed", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
