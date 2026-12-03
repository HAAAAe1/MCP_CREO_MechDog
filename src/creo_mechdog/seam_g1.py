"""Assess sampled G1 along two complete boundary edges from a saved quality receipt."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from creo_mechdog.surface_ops import (
    SURFACE_QUALITY_MAX_EDGE_SAMPLES,
    SURFACE_QUALITY_MIN_EDGE_SAMPLES,
)


def _number(value, upper=math.inf):
    return type(value) in (int, float) and 0 <= value <= upper and value < math.inf


def _count(value, upper):
    return type(value) is int and 0 <= value <= upper


def _two_edge_counts(seam, ids, n):
    coverage = seam.get("coverage")
    if not isinstance(coverage, list) or len(coverage) != 2:
        return None
    sides = {}
    for side in coverage:
        if not isinstance(side, dict):
            return None
        edge = side.get("edge_id")
        paired, evaluated = side.get("paired_samples"), side.get("evaluated_samples")
        if (
            type(edge) is not int
            or edge not in ids
            or edge in sides
            or not _count(evaluated, n)
            or not _count(paired, evaluated)
        ):
            return None
        sides[edge] = side
    return sides


def _covers_parameter_domain(side, n):
    ranges = side.get("ranges")
    if not isinstance(ranges, list) or len(ranges) != 1 or not isinstance(ranges[0], dict):
        return False
    run = ranges[0]
    # Lengths are chord approximations on curved edges. Use the measured parameter run.
    return (
        _number(side.get("edge_length_mm"))
        and side["edge_length_mm"] > 0
        and _number(run.get("length_mm"))
        and run["length_mm"] > 0
        and side["paired_samples"] == n
        and _number(run.get("t_start"), 0)
        and _number(run.get("t_end"), 1)
        and run["t_end"] == 1
        and _count(run.get("samples"), n)
        and run["samples"] == n
    )


def _audit_samples(seam, ids, n, report):
    """Cross-check detailed receipts and locate the first unmeasured station per side."""
    rows = seam["samples"]
    if not isinstance(rows, list) or len(rows) != 2 * n:
        return False
    seen = set()
    gaps, angles = [], []
    for row in rows:
        if not isinstance(row, dict):
            return False
        edge, t = row.get("edge_id"), row.get("t_self")
        if type(edge) is not int or edge not in ids or not _number(t, 1):
            return False
        station = round(t * (n - 1))
        if abs(t - station / (n - 1)) > 1e-9 or (edge, station) in seen:
            return False
        seen.add((edge, station))
        gap, angle = row.get("gap_mm"), row.get("angle_deg")
        if row.get("paired") is True and _number(gap):
            gaps.append(gap)
            if _number(angle, 180):
                angles.append(angle)
                continue
        elif row.get("paired") is not False or gap is not None or angle is not None:
            return False
        report["first_unmeasured_by_edge"].setdefault(str(edge), t)
    return (
        len(gaps) == seam.get("paired_samples")
        and len(angles) == seam.get("angle_samples")
        and max(gaps, default=None) == seam.get("max_gap_mm")
        and max(angles, default=None) == seam.get("max_normal_angle_deg")
    )


def assess_seam(seam: dict) -> dict:
    """Use the tolerances and measurements recorded by the same bilateral inspection."""
    reasons = []
    report = {
        "status": "incomplete",
        "scope": "both_edges_at_sampled_stations",
        "reasons": reasons,
        "first_unmeasured_by_edge": {},
    }
    status = seam.get("status")
    if (
        not isinstance(status, dict)
        or status.get("scale_to_mm_known") is not True
        or status.get("available") is not True
    ):
        reasons.append("measurement_unavailable")
        return report
    gap, angle = seam.get("max_gap_mm"), seam.get("max_normal_angle_deg")
    tol, angle_tol = seam.get("tolerance_mm"), seam.get("angle_tolerance_deg")
    gap_ok = status.get("gap_available") is True and _number(gap) and _number(tol) and tol > 0
    angle_ok = status.get("angle_available") is True and _number(angle, 180) and _number(angle_tol)
    failures = []
    if gap_ok and gap > tol:
        failures.append("gap_exceeds_tolerance")
    if angle_ok and angle > angle_tol:
        failures.append("angle_exceeds_tolerance")
    ids, n = seam.get("edge_ids"), seam.get("samples_per_edge")
    valid_ids = (
        isinstance(ids, list)
        and len(ids) == 2
        and all(type(i) is int and i >= 0 for i in ids)
        and ids[0] != ids[1]
    )
    sides = None
    if (
        valid_ids
        and _count(n, SURFACE_QUALITY_MAX_EDGE_SAMPLES)
        and n >= SURFACE_QUALITY_MIN_EDGE_SAMPLES
    ):
        sides = _two_edge_counts(seam, ids, n)
    if sides is None:
        reasons.append("missing_bilateral_coverage")
    else:
        paired = sum(side["paired_samples"] for side in sides.values())
        evaluated = sum(side["evaluated_samples"] for side in sides.values())
        counts_match = all(
            type(seam.get(key)) is int and seam[key] == value
            for key, value in (
                ("samples_total", 2 * n),
                ("paired_samples", paired),
                ("evaluated_samples", evaluated),
            )
        )
        if not counts_match:
            reasons.append("inconsistent_sample_counts")
        elif (
            evaluated > paired
            and _number(tol)
            and tol > 0
            and _number(seam.get("gap_search_mm"))
            and seam["gap_search_mm"] >= tol
        ):
            # The native pairing rule accepts every evaluated station at distance <= tol.
            failures.append("unpaired_evaluated_stations")
        if not all(_covers_parameter_domain(side, n) for side in sides.values()):
            reasons.append("incomplete_parameter_coverage")
        if (
            not _count(seam.get("angle_samples"), paired)
            or seam["angle_samples"] != 2 * n
            or not _count(seam.get("angle_failures"), 0)
        ):
            reasons.append("incomplete_angle_coverage")
        if "samples" in seam and not _audit_samples(seam, ids, n, report):
            reasons.append("inconsistent_sample_rows")
        if "samples" not in seam and "samples_omitted" in seam:
            previous = seam.get("sampled_g1")
            if (
                not _count(seam["samples_omitted"], 2 * n)
                or seam["samples_omitted"] != 2 * n
                or (
                    isinstance(previous, dict)
                    and isinstance(previous.get("reasons"), list)
                    and "inconsistent_sample_rows" in previous["reasons"]
                )
            ):
                reasons.append("inconsistent_sample_rows")
    if not gap_ok or not angle_ok:
        reasons.append("missing_gap_or_angle_evidence")
    if failures:
        reasons[:0] = failures
        report["status"] = "failed"
    elif not reasons:
        report["status"] = "passed"
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "receipt", help="public quality receipt or native_result.json, or - for stdin"
    )
    args = parser.parse_args()
    try:
        data = json.loads(
            sys.stdin.read() if args.receipt == "-" else Path(args.receipt).read_text("utf-8-sig")
        )
        if isinstance(data, dict) and isinstance(data.get("operations"), list):
            matches = [
                o
                for o in data["operations"]
                if isinstance(o, dict)
                and o.get("op") == "surface_quality_inspect"
                and isinstance(o.get("seam"), dict)
            ]
            if len(matches) != 1:
                raise ValueError("expected one seam inspection; supply the individual operation")
            data = matches[0]
        if not isinstance(data, dict) or not isinstance(data.get("seam"), dict):
            raise ValueError("expected a surface quality receipt containing seam")
        seam = data["seam"]
        report = assess_seam(seam)
        for key in ("edge_ids", "angle_tolerance_deg", "tolerance_mm"):
            report[key] = seam.get(key)
        flags = seam.get("status")
        for available, metric, location in (
            ("gap_available", "max_gap_mm", "worst_gap_mm"),
            ("angle_available", "max_normal_angle_deg", "worst_angle"),
        ):
            measured = (
                isinstance(flags, dict)
                and flags.get("available") is True
                and flags.get("scale_to_mm_known") is True
                and flags.get(available) is True
                and _number(seam.get(metric), 180 if available == "angle_available" else math.inf)
            )
            report[metric] = seam.get(metric) if measured else None
            report[location] = seam.get(location) if measured else None
        print(json.dumps(report, allow_nan=False))
        return 0 if report["status"] == "passed" else 1
    except (ValueError, OSError, OverflowError) as exc:
        print(json.dumps({"status": "invalid_input", "message": str(exc)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
