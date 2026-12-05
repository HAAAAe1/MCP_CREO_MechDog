"""Plan-level adapters for B-spline cut approximation (FEAT-106) and symmetric mirroring (FEAT-108).

Both adapters run before native dispatch in ``generic_bridge.submit`` (right
alongside ``adapt_region_extrudes``) so the native Creo worker receives ordinary
validated sketches and extrusions with full parametric editability.
"""

from __future__ import annotations

import copy
from typing import Any


def _unique_label(base: str, suffix: str, used: set[str]) -> str:
    max_prefix = 28 - len(suffix)
    candidate = f"{base[:max_prefix]}{suffix}"
    if candidate not in used:
        used.add(candidate)
        return candidate
    for idx in range(2, 1000):
        tag = f"{suffix}{idx}"
        candidate = f"{base[: 28 - len(tag)]}{tag}"
        if candidate not in used:
            used.add(candidate)
            return candidate
    raise ValueError(f"Could not allocate unique derived label for {base!r}")


def adapt_bspline_cut_extrudes(
    operations: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Expand ``ExtrudeOp.b_spline_cut_approximation_segments`` into a derived sketch."""
    if not any(
        isinstance(op, dict)
        and op.get("op") == "extrude"
        and op.get("b_spline_cut_approximation_segments") is not None
        for op in operations
    ):
        return operations, []

    used_labels = {
        op["label"]
        for op in operations
        if isinstance(op, dict) and isinstance(op.get("label"), str)
    }
    sketches_by_label: dict[str, dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    adaptations: list[dict[str, Any]] = []

    for op in operations:
        if not isinstance(op, dict):
            out.append(op)
            continue
        if op.get("op") == "sketch" and isinstance(op.get("label"), str):
            sketches_by_label[op["label"]] = op
            out.append(op)
            continue
        if op.get("op") == "extrude" and op.get("b_spline_cut_approximation_segments") is not None:
            segs = op["b_spline_cut_approximation_segments"]
            if op.get("mode", "add") != "cut":
                raise ValueError(
                    "b_spline_cut_approximation_segments is only valid when mode='cut'"
                )
            src_label = op.get("sketch")
            if not isinstance(src_label, str) or src_label not in sketches_by_label:
                raise ValueError(
                    "b_spline_cut_approximation_segments requires sketch to reference an "
                    "earlier sketch label in the same plan"
                )
            src_sketch = sketches_by_label[src_label]
            derived_entities = []
            patched_names: list[str] = []
            for ent in src_sketch.get("entities", []):
                if isinstance(ent, dict) and ent.get("type") == "b_spline":
                    if ent.get("approximation_segments") is None:
                        ent = {**ent, "approximation_segments": segs}
                        patched_names.append(str(ent.get("name", "")))
                derived_entities.append(ent)

            clean_ext = {k: v for k, v in op.items() if k != "b_spline_cut_approximation_segments"}
            if patched_names:
                derived_label = _unique_label(src_label, "_bsc", used_labels)
                derived_sketch = {
                    **copy.deepcopy(src_sketch),
                    "label": derived_label,
                    "entities": derived_entities,
                }
                sketches_by_label[derived_label] = derived_sketch
                out.append(derived_sketch)
                clean_ext["sketch"] = derived_label
                adaptations.append(
                    {
                        "extrude_label": clean_ext.get("label"),
                        "source_sketch": src_label,
                        "derived_sketch": derived_label,
                        "approximation_segments": segs,
                        "patched_b_splines": patched_names,
                    }
                )
            out.append(clean_ext)
            continue
        out.append(op)

    return out, adaptations


def _reflect_point(pt: list[float], flip_u: bool, flip_v: bool) -> list[float]:
    return [
        -float(pt[0]) if flip_u else float(pt[0]),
        -float(pt[1]) if flip_v else float(pt[1]),
    ]


def _reflect_angle(deg: float, flip_u: bool, flip_v: bool) -> float:
    if flip_u:
        return (180.0 - float(deg)) % 360.0
    if flip_v:
        return (-float(deg)) % 360.0
    return float(deg)


def _mirror_entity(ent: dict[str, Any], flip_u: bool, flip_v: bool) -> dict[str, Any]:
    if not flip_u and not flip_v:
        return copy.deepcopy(ent)
    e = copy.deepcopy(ent)
    kind = e.get("type")
    if kind in ("line", "centerline"):
        e["start"] = _reflect_point(e["start"], flip_u, flip_v)
        e["end"] = _reflect_point(e["end"], flip_u, flip_v)
    elif kind in ("circle", "ellipse"):
        e["center"] = _reflect_point(e["center"], flip_u, flip_v)
    elif kind == "rectangle":
        p0 = _reflect_point(e["min"], flip_u, flip_v)
        p1 = _reflect_point(e["max"], flip_u, flip_v)
        e["min"] = [min(p0[0], p1[0]), min(p0[1], p1[1])]
        e["max"] = [max(p0[0], p1[0]), max(p0[1], p1[1])]
    elif kind == "rounded_rectangle":
        p0 = _reflect_point(e["min"], flip_u, flip_v)
        p1 = _reflect_point(e["max"], flip_u, flip_v)
        e["min"] = [min(p0[0], p1[0]), min(p0[1], p1[1])]
        e["max"] = [max(p0[0], p1[0]), max(p0[1], p1[1])]
    elif kind == "slot":
        e["start"] = _reflect_point(e["start"], flip_u, flip_v)
        e["end"] = _reflect_point(e["end"], flip_u, flip_v)
    elif kind in ("polyline", "spline"):
        e["points"] = [_reflect_point(p, flip_u, flip_v) for p in e["points"]]
    elif kind == "b_spline":
        e["control_points"] = [_reflect_point(p, flip_u, flip_v) for p in e["control_points"]]
    elif kind == "arc":
        e["center"] = _reflect_point(e["center"], flip_u, flip_v)
        if e.get("start") is not None and e.get("end") is not None:
            e["start"] = _reflect_point(e["start"], flip_u, flip_v)
            e["end"] = _reflect_point(e["end"], flip_u, flip_v)
        if e.get("start_angle") is not None:
            e["start_angle"] = _reflect_angle(e["start_angle"], flip_u, flip_v)
        if e.get("end_angle") is not None:
            e["end_angle"] = _reflect_angle(e["end_angle"], flip_u, flip_v)
        if e.get("sweep_deg") is not None:
            e["sweep_deg"] = -float(e["sweep_deg"])
        e["dir"] = -int(e.get("dir", 1))
    return e


def _mirrored_entities(sketch: dict[str, Any], flip_u: bool, flip_v: bool) -> list[dict[str, Any]]:
    """Reflect the sketch entities after normalising the robust arc forms.

    BUG-241: mirror expansion runs before schema validation, so a ``three_points``
    arc still has no centre and the reflection would raise KeyError. Normalising
    a copy through the public entity union gives the reflection exactly the
    geometry the native payload will carry; the caller's sketch is untouched.
    """
    from creo_mechdog.schema import normalized_entities

    entities = normalized_entities(sketch.get("entities"))
    if entities is None:
        # Keep the previous behaviour for a payload the schema refuses: reflect
        # it as written and let validate_operations report the real error.
        raw = sketch.get("entities")
        entities = raw if isinstance(raw, list) else []
    return [_mirror_entity(ent, flip_u, flip_v) for ent in entities]


def _flip_direction(direction: str) -> str:
    if direction == "positive":
        return "negative"
    if direction == "negative":
        return "positive"
    return direction


def _mirror_mapping(sketch_plane: str, mirror_plane: str) -> tuple[bool, bool, bool, bool]:
    """Return (flip_offset, flip_direction, flip_u, flip_v) for principal planes."""
    if sketch_plane == mirror_plane:
        return True, True, False, False
    if mirror_plane == "XZ":  # reflect Y -> -Y
        if sketch_plane == "XY":
            return False, False, False, True
        if sketch_plane == "YZ":
            return False, False, True, False
    elif mirror_plane == "YZ":  # reflect X -> -X
        if sketch_plane == "XY":
            return False, False, True, False
        if sketch_plane == "XZ":
            return False, False, True, False
    elif mirror_plane == "XY":  # reflect Z -> -Z
        if sketch_plane == "XZ":
            return False, False, False, True
        if sketch_plane == "YZ":
            return False, False, False, True
    raise ValueError(
        f"Unsupported principal plane mirror combination: sketch={sketch_plane}, mirror={mirror_plane}"
    )


def adapt_mirrored_extrudes(
    operations: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Expand ``ExtrudeOp.mirror_plane`` into an explicit mirrored sketch + extrude pair."""
    if not any(
        isinstance(op, dict) and op.get("op") == "extrude" and op.get("mirror_plane") is not None
        for op in operations
    ):
        return operations, []

    used_labels = {
        op["label"]
        for op in operations
        if isinstance(op, dict) and isinstance(op.get("label"), str)
    }
    sketches_by_label: dict[str, dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    adaptations: list[dict[str, Any]] = []

    for op in operations:
        if not isinstance(op, dict):
            out.append(op)
            continue
        if op.get("op") == "sketch" and isinstance(op.get("label"), str):
            sketches_by_label[op["label"]] = op
            out.append(op)
            continue
        if op.get("op") == "extrude" and op.get("mirror_plane") is not None:
            mirror_plane = op["mirror_plane"]
            if mirror_plane not in ("XY", "XZ", "YZ"):
                raise ValueError("mirror_plane must be 'XY', 'XZ', or 'YZ'")
            src_label = op.get("sketch")
            if not isinstance(src_label, str) or src_label not in sketches_by_label:
                raise ValueError(
                    "mirror_plane requires sketch to reference an earlier sketch label "
                    "in the same plan"
                )
            src_sketch = sketches_by_label[src_label]
            sk_plane = src_sketch.get("plane", "XY")
            if not isinstance(sk_plane, str) or sk_plane not in ("XY", "XZ", "YZ"):
                raise ValueError(
                    "mirror_plane currently supports sketches on principal planes XY, XZ, or YZ"
                )
            if src_sketch.get("dimensions") or src_sketch.get("constraints"):
                raise ValueError(
                    "mirror_plane requires a coordinate/unconstrained sketch without "
                    "explicit sketch dimensions or constraints"
                )

            flip_offset, flip_dir, flip_u, flip_v = _mirror_mapping(sk_plane, mirror_plane)
            orig_ext = {k: v for k, v in op.items() if k != "mirror_plane"}
            out.append(orig_ext)

            mir_sketch_label = _unique_label(src_label, "_mir", used_labels)
            mir_ext_label = _unique_label(str(orig_ext["label"]), "_mir", used_labels)

            mir_sketch = copy.deepcopy(src_sketch)
            mir_sketch["label"] = mir_sketch_label
            if flip_offset:
                mir_sketch["offset"] = -float(src_sketch.get("offset", 0.0))
            mir_sketch["entities"] = _mirrored_entities(src_sketch, flip_u, flip_v)
            sketches_by_label[mir_sketch_label] = mir_sketch

            mir_ext = copy.deepcopy(orig_ext)
            mir_ext["label"] = mir_ext_label
            mir_ext["sketch"] = mir_sketch_label
            if flip_dir:
                mir_ext["direction"] = _flip_direction(orig_ext.get("direction", "positive"))

            out.append(mir_sketch)
            out.append(mir_ext)
            adaptations.append(
                {
                    "mirror_plane": mirror_plane,
                    "source_sketch": src_label,
                    "source_extrude": orig_ext["label"],
                    "mirrored_sketch": mir_sketch_label,
                    "mirrored_extrude": mir_ext_label,
                    "flipped_offset": flip_offset,
                    "flipped_direction": flip_dir,
                }
            )
            continue
        out.append(op)

    return out, adaptations


def _principal_plane_from_mirror_spec(
    plane: Any,
    datum_planes: dict[str, dict[str, Any]],
) -> str | None:
    """Resolve a mirror plane reference to 'XY', 'XZ', or 'YZ' if it is a zero-offset principal plane."""
    if plane in ("XY", "XZ", "YZ"):
        return str(plane)
    if isinstance(plane, dict):
        kind = plane.get("kind")
        if kind == "datum_plane":
            axis = str(plane.get("axis", "")).lower()
            return {"z": "XY", "y": "XZ", "x": "YZ"}.get(axis)
        if kind in ("datum_feature", "feature"):
            label = plane.get("label")
            if isinstance(label, str) and label in datum_planes:
                dp = datum_planes[label]
                if float(dp.get("offset", 0.0) or 0.0) == 0.0:
                    return _principal_plane_from_mirror_spec(
                        dp.get("reference") or dp.get("plane"), datum_planes
                    )
    return None


def adapt_feature_mirrors(
    operations: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Expand feature-level ``mirror`` ops targeting same-plan extrudes (Feedback 2026-12-03 S4).

    Creo's ``PRO_E_MIRROR_REF_ITEMS`` rejects raw ``PRO_FEATURE`` items, so
    mirroring an individual solid extrude feature across a principal plane is
    expanded here into a mirrored sketch + mirrored extrude pair.  References
    to quilts, ``quilt_feature``, curves or features not defined as extrudes in
    this plan pass through untouched to native ``generic_mirror``.
    """
    if not any(
        isinstance(op, dict)
        and op.get("op") == "mirror"
        and any(
            isinstance(r, dict) and r.get("kind") == "feature" for r in (op.get("references") or [])
        )
        for op in operations
    ):
        return operations, []

    used_labels = {
        op["label"]
        for op in operations
        if isinstance(op, dict) and isinstance(op.get("label"), str)
    }
    sketches_by_label: dict[str, dict[str, Any]] = {}
    extrudes_by_label: dict[str, dict[str, Any]] = {}
    datum_planes: dict[str, dict[str, Any]] = {}
    out: list[dict[str, Any]] = []
    adaptations: list[dict[str, Any]] = []

    for op in operations:
        if not isinstance(op, dict):
            out.append(op)
            continue
        kind = op.get("op")
        if kind == "sketch" and isinstance(op.get("label"), str):
            sketches_by_label[op["label"]] = op
            out.append(op)
            continue
        if kind == "extrude" and isinstance(op.get("label"), str):
            extrudes_by_label[op["label"]] = op
            out.append(op)
            continue
        if kind == "datum_plane" and isinstance(op.get("label"), str):
            datum_planes[op["label"]] = op
            out.append(op)
            continue
        if kind == "mirror":
            refs = op.get("references") or []
            mirror_plane = _principal_plane_from_mirror_spec(op.get("plane"), datum_planes)
            if (
                mirror_plane is not None
                and refs
                and all(
                    isinstance(r, dict)
                    and r.get("kind") == "feature"
                    and isinstance(r.get("label"), str)
                    and r["label"] in extrudes_by_label
                    for r in refs
                )
            ):
                expanded_ops: list[dict[str, Any]] = []
                can_expand = True
                for idx, ref in enumerate(refs):
                    src_ext = extrudes_by_label[ref["label"]]
                    src_sk_label = src_ext.get("sketch")
                    if not isinstance(src_sk_label, str) or src_sk_label not in sketches_by_label:
                        can_expand = False
                        break
                    src_sketch = sketches_by_label[src_sk_label]
                    sk_plane = src_sketch.get("plane", "XY")
                    if (
                        not isinstance(sk_plane, str)
                        or sk_plane not in ("XY", "XZ", "YZ")
                        or src_sketch.get("dimensions")
                        or src_sketch.get("constraints")
                    ):
                        can_expand = False
                        break
                    flip_offset, flip_dir, flip_u, flip_v = _mirror_mapping(sk_plane, mirror_plane)
                    base_label = str(op.get("label") or src_ext["label"])
                    mir_sk_label = _unique_label(src_sk_label, "_mir", used_labels)
                    if len(refs) == 1:
                        mir_ext_label = base_label
                    else:
                        mir_ext_label = _unique_label(base_label, f"_{idx + 1}", used_labels)
                    mir_sketch = copy.deepcopy(src_sketch)
                    mir_sketch["label"] = mir_sk_label
                    if flip_offset:
                        mir_sketch["offset"] = -float(src_sketch.get("offset", 0.0))
                    mir_sketch["entities"] = _mirrored_entities(src_sketch, flip_u, flip_v)
                    mir_ext = copy.deepcopy(src_ext)
                    mir_ext["label"] = mir_ext_label
                    mir_ext["sketch"] = mir_sk_label
                    if flip_dir:
                        mir_ext["direction"] = _flip_direction(src_ext.get("direction", "positive"))
                    sketches_by_label[mir_sk_label] = mir_sketch
                    extrudes_by_label[mir_ext_label] = mir_ext
                    expanded_ops.append(mir_sketch)
                    expanded_ops.append(mir_ext)
                    adaptations.append(
                        {
                            "mirror_label": op.get("label"),
                            "mirror_plane": mirror_plane,
                            "source_feature": ref["label"],
                            "source_sketch": src_sk_label,
                            "mirrored_sketch": mir_sk_label,
                            "mirrored_extrude": mir_ext_label,
                            "flipped_offset": flip_offset,
                            "flipped_direction": flip_dir,
                        }
                    )
                if can_expand:
                    out.extend(expanded_ops)
                    continue
        out.append(op)

    return out, adaptations


def adapt_symmetric_draft_extrudes(
    operations: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split blind ``direction='symmetric'`` extrudes with ``draft_angle`` into two halves (S7).

    Creo rejects a symmetric blind extrusion with a draft angle during
    regeneration; splitting it into a ``positive`` half and a ``negative`` half
    of ``depth / 2`` on the same sketch produces the intended symmetric drafted
    solid cleanly.
    """
    if not any(
        isinstance(op, dict)
        and op.get("op") == "extrude"
        and op.get("direction") == "symmetric"
        and op.get("depth_type", "blind") == "blind"
        and op.get("draft_angle") is not None
        and abs(float(op["draft_angle"])) > 1e-9
        for op in operations
    ):
        return operations, []

    used_labels = {
        op["label"]
        for op in operations
        if isinstance(op, dict) and isinstance(op.get("label"), str)
    }
    out: list[dict[str, Any]] = []
    adaptations: list[dict[str, Any]] = []

    for op in operations:
        if (
            isinstance(op, dict)
            and op.get("op") == "extrude"
            and op.get("direction") == "symmetric"
            and op.get("depth_type", "blind") == "blind"
            and op.get("draft_angle") is not None
            and abs(float(op["draft_angle"])) > 1e-9
            and isinstance(op.get("depth"), (int, float))
            and float(op["depth"]) > 0
        ):
            half_depth = float(op["depth"]) / 2.0
            pos_op = {**copy.deepcopy(op), "direction": "positive", "depth": half_depth}
            neg_label = _unique_label(str(op["label"]), "_neg", used_labels)
            neg_op = {
                **copy.deepcopy(op),
                "label": neg_label,
                "direction": "negative",
                "depth": half_depth,
                "new_body": False,
            }
            out.append(pos_op)
            out.append(neg_op)
            adaptations.append(
                {
                    "source_extrude": op["label"],
                    "positive_extrude": pos_op["label"],
                    "negative_extrude": neg_label,
                    "half_depth_mm": half_depth,
                    "draft_angle": float(op["draft_angle"]),
                }
            )
            continue
        out.append(op)

    return out, adaptations
