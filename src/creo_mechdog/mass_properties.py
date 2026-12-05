"""FEAT-057: normalize the native mass-properties reading.

The native executor measures the geometry and reports which density it used
(``model_material``, ``request`` or ``none``). This module only shapes that
reading for the public receipt and refuses combinations that cannot be true, so
a missing mass is never filled in from an assumed density.

An assembly adds one more failure mode: Creo sums active occurrences, so a
component without a material (or one whose model did not resolve) would weigh
zero without saying so. The native scan reports those occurrences, and this
module keeps ``mass_g`` null whenever the scan cannot vouch for the total.
"""

from __future__ import annotations

from math import isfinite
from typing import Any

DENSITY_SOURCES = ("model_material", "request", "none")

#: Why a reading carries no mass. The native executor names the broken link so
#: the receipt does not repeat "assign a material" when a material already
#: exists but its unit (or density) cannot be used.
MASS_UNAVAILABLE_REASONS = (
    "no_density",
    "unsupported_mass_unit",
    "material_density_unavailable",
    "material_query_failed",
    "volume_unavailable",
    "component_material_missing",
    "component_unavailable",
    "component_scan_incomplete",
    "no_components",
)

#: Native readings from before the assembly path carry no model_type; those can
#: only be parts, so the default keeps old receipts valid.
MODEL_TYPES = ("part", "assembly")

#: BUG-240: which link of the mass chain is broken. ``mass_unavailable_reason``
#: alone could not separate "no material is assigned" from "a material is
#: assigned but Creo could not read its density", which is the distinction a
#: caller needs before deciding whether to assign a material or to pass an
#: explicit density.
MASS_DIAGNOSES = (
    "material_not_assigned",
    "material_assigned_density_query_failed",
    "material_density_unavailable",
    "unsupported_mass_unit",
    "volume_unavailable",
    "component_material_missing",
    "component_unavailable",
    "component_scan_incomplete",
    "no_components",
    "no_density",
)


def normalize_mass_properties(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Return the public receipt for one native ``mass_properties`` block."""
    if not isinstance(raw, dict):
        raise ValueError("Mass properties reading is missing")
    if raw.get("mass_value_unit", "g") != "g":
        raise ValueError("mass_value_unit must be g for mass_g")

    volume = _number_or_none(raw.get("volume_mm3"), "volume_mm3")
    surface_area = _number_or_none(raw.get("surface_area_mm2"), "surface_area_mm2")
    if surface_area is not None and surface_area < 0:
        raise ValueError("surface_area_mm2 must not be negative")
    mass = _number_or_none(raw.get("mass_g"), "mass_g")
    density = _number_or_none(raw.get("density_g_cm3"), "density_g_cm3")
    model_type = raw.get("model_type", "part")
    if model_type not in MODEL_TYPES:
        raise ValueError(f"Unknown mass properties model type: {model_type!r}")
    component_scan = _component_scan(raw.get("component_scan"))
    effective_average = raw.get("density_is_effective_average", False)
    if not isinstance(effective_average, bool):
        raise ValueError("density_is_effective_average must be a boolean")
    source = raw.get("density_source")
    if source not in DENSITY_SOURCES:
        raise ValueError(f"Unknown density source: {source!r}")
    mass_source = raw.get("mass_source")
    if mass_source is None:
        mass_source = {
            "request": "computed_from_density",
            "model_material": "native",
            "none": "none",
        }[source]
    expected_mass_source = {
        "request": "computed_from_density",
        "model_material": "native",
        "none": "none",
    }[source]
    if mass_source != expected_mass_source:
        raise ValueError("mass_source disagrees with density_source")
    reason = raw.get("mass_unavailable_reason")
    if reason is not None and reason not in MASS_UNAVAILABLE_REASONS:
        raise ValueError(f"Unknown mass unavailable reason: {reason!r}")
    if source != "none" and reason is not None:
        raise ValueError(
            "A mass reading with a density source cannot carry an unavailable reason "
            f"(density_source={source}, mass_unavailable_reason={reason}, "
            f"mass_g={mass}, volume_mm3={volume}, "
            f"hint_present={raw.get('hint') is not None})"
        )
    if effective_average and (model_type != "assembly" or source != "model_material"):
        raise ValueError(
            "density_is_effective_average only describes an assembly mass taken from "
            f"model materials (model_type={model_type}, density_source={source})"
        )
    if model_type == "assembly" and source == "model_material" and component_scan is None:
        raise ValueError("An assembly mass from model materials needs its component scan")

    if source == "none":
        if mass is not None or density is not None:
            raise ValueError("A reading without a density source cannot carry mass or density")
    else:
        if volume is None or volume <= 0:
            raise ValueError("A mass reading needs a positive volume")
        if mass is None or density is None:
            raise ValueError("A mass reading with a density source must carry mass and density")
        product = volume * density
        if not isfinite(product):
            raise ValueError("volume_mm3 * density_g_cm3 must be finite for mass_g consistency")
        expected = product / 1000.0
        difference = expected - mass
        if not isfinite(difference):
            raise ValueError("mass_g difference from volume_mm3 * density_g_cm3 must be finite")
        if abs(difference) > max(1e-9, abs(expected) * 1e-9):
            raise ValueError(f"Mass {mass} g does not match volume {volume} mm3 at {density} g/cm3")

    hint = raw.get("hint")
    mass_code = raw.get("mass_query_code")
    material_assigned = bool(raw.get("material_assigned"))
    if reason == "material_query_failed" and type(mass_code) is int and mass_code != 0:
        hint = (
            f"Creo mass query ProSolidMassPropertyWithDensityGet "
            f"(PRO_MP_DENS_DEFAULT) returned {mass_code}. "
            + (
                "A material is assigned, so this is a density read failure and not a missing "
                "assignment: check the assigned material and its density in Creo. "
                if material_assigned
                else "No material is assigned to this model. "
            )
            + "Supply density_g_cm3 to calculate an explicit what-if mass."
        )
    result = {
        "model_type": model_type,
        "volume_mm3": volume,
        "surface_area_mm2": surface_area,
        "mass_g": mass,
        "mass_value_unit": "g",
        "mass_source": mass_source,
        "density_g_cm3": density,
        "density_source": source,
        "density_is_effective_average": effective_average,
        "mass_unavailable_reason": reason,
        "diagnosis": _diagnosis(reason, material_assigned),
        "center_of_mass_mm": _triple_or_none(raw.get("center_of_mass_mm")),
        "center_of_volume_mm": _triple_or_none(raw.get("center_of_volume_mm")),
        "material_assigned": material_assigned,
        # Feedback 2026-12-04 5.9: the native material name and the density the
        # kernel reports for it, so "has a material" is checkable and a
        # material_query_failed names the density it failed to use.
        "material": _material_block(raw.get("material"), "material"),
        "mass_unit": raw.get("mass_unit"),
        "native_mass_unit": raw.get("mass_unit"),
        "component_scan": component_scan,
        "hint": hint,
        "query_codes": {
            "volume": raw.get("volume_query_code"),
            "mass": mass_code,
            "units": raw.get("units_query_code"),
        },
    }
    if component_scan is not None:
        # The per-component records are the actionable half of an assembly
        # material failure; the counts stay next to them.
        result["component_materials"] = component_scan.pop("components", [])
        result["component_materials_truncated"] = component_scan.pop("components_truncated", False)
        result["missing_material"] = component_scan.pop("missing_material", [])
        result["with_material"] = component_scan.pop("with_material", None)
    if isinstance(raw.get("inertia"), dict):
        result["inertia"] = raw["inertia"]
    return result


def _diagnosis(reason: str | None, material_assigned: bool) -> str | None:
    """Name the broken link behind ``mass_unavailable_reason`` (BUG-240).

    ``material_query_failed`` is the only reason that covers two different
    situations, so it is split by the recorded assignment flag. A reading
    without a reason carries no diagnosis, and an unrecognized reason is never
    re-labelled.
    """
    if reason is None:
        return None
    if reason == "material_query_failed":
        return (
            "material_assigned_density_query_failed"
            if material_assigned
            else "material_not_assigned"
        )
    return reason if reason in MASS_DIAGNOSES else None


def _number_or_none(value: Any, field: str) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return _finite_number(value, field)


def _finite_number(value: int | float, field: str) -> float:
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{field} cannot be represented as a finite float") from exc
    if not isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _triple_or_none(value: Any) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    if any(isinstance(item, bool) or not isinstance(item, (int, float)) for item in value):
        return None
    return [_finite_number(item, f"center_of_mass_mm[{index}]") for index, item in enumerate(value)]


def _component_scan(value: Any) -> dict[str, Any] | None:
    """Validate the per-occurrence assembly evidence before publishing it.

    The scan is the only proof that an assembly total is complete, so a
    malformed block is refused instead of being echoed: a caller must never see
    ``complete`` disagreeing with the lists it summarises.
    """
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("component_scan must be an object")
    occurrences = _count(value.get("occurrences"), "component_scan.occurrences")
    suppressed = _count(value.get("suppressed"), "component_scan.suppressed")
    truncated = value.get("truncated")
    if not isinstance(truncated, bool):
        raise ValueError("component_scan.truncated must be a boolean")
    complete = value.get("complete")
    if not isinstance(complete, bool):
        raise ValueError("component_scan.complete must be a boolean")
    without_material = _occurrence_paths(
        value.get("without_material"), "component_scan.without_material"
    )
    unresolved = _unresolved_items(value.get("unresolved"))
    visit_codes = value.get("visit_codes")
    if not isinstance(visit_codes, list):
        raise ValueError("component_scan.visit_codes must be a list")
    codes = [
        _code(visit_code, f"component_scan.visit_codes[{index}]")
        for index, visit_code in enumerate(visit_codes)
    ]
    expected_complete = not truncated and not without_material and not unresolved and not codes
    if complete != expected_complete:
        raise ValueError("component_scan.complete disagrees with its recorded evidence")
    with_material = value.get("with_material")
    if with_material is not None:
        with_material = _count(with_material, "component_scan.with_material")
    components = _component_materials(value.get("components"), "component_scan.components")
    missing_material = _component_materials(
        value.get("missing_material"), "component_scan.missing_material"
    )
    components_truncated = value.get("components_truncated", False)
    if not isinstance(components_truncated, bool):
        raise ValueError("component_scan.components_truncated must be a boolean")
    return {
        "occurrences": occurrences,
        "suppressed": suppressed,
        "with_material": with_material,
        "without_material": without_material,
        "missing_material": missing_material,
        "components": components,
        "components_truncated": components_truncated,
        "unresolved": unresolved,
        "truncated": truncated,
        "visit_codes": codes,
        "complete": complete,
    }


def _material_block(value: Any, field: str) -> dict[str, Any] | None:
    """One native material reading: name, codes and the reported density."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be an object")
    return {
        "name": _string_or_none(value.get("name")),
        "material_code": _code_or_none(value.get("material_code"), f"{field}.material_code"),
        "density_mass": _number_or_none(value.get("density_mass"), f"{field}.density_mass"),
        "density_g_cm3": _number_or_none(value.get("density_g_cm3"), f"{field}.density_g_cm3"),
        "density_query_code": _code_or_none(
            value.get("density_query_code"), f"{field}.density_query_code"
        ),
        "length_unit": _string_or_none(value.get("length_unit")),
        "mass_unit": _string_or_none(value.get("mass_unit")),
    }


def _component_materials(value: Any, field: str) -> list[dict[str, Any]]:
    """Per-occurrence material records (bounded by the native executor)."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    items: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        entry_field = f"{field}[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{entry_field} must be an object")
        state = item.get("state")
        if state not in ("material", "material_unassigned"):
            raise ValueError(f"{entry_field}.state must be 'material' or 'material_unassigned'")
        items.append(
            {
                "occurrence_path": _occurrence_paths(
                    [item.get("occurrence_path")], f"{entry_field}.occurrence_path"
                )[0],
                "model_name": _string_or_none(item.get("model_name")),
                "state": state,
                "material": _material_block(item.get("material"), f"{entry_field}.material"),
            }
        )
    return items


def _string_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _code_or_none(value: Any, field: str) -> int | None:
    if value is None:
        return None
    return _code(value, field)


def _count(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a nonnegative integer")
    return value


def _code(value: Any, field: str) -> int:
    """Toolkit return codes are signed; only their type is checked."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be a Toolkit return code integer")
    return value


def _occurrence_paths(value: Any, field: str) -> list[list[int]]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list")
    paths: list[list[int]] = []
    for index, path in enumerate(value):
        if not isinstance(path, list) or not path:
            raise ValueError(f"{field}[{index}] must be a non-empty occurrence path")
        paths.append([_count(item, f"{field}[{index}]") for item in path])
    return paths


def _unresolved_items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("component_scan.unresolved must be a list")
    items: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        field = f"component_scan.unresolved[{index}]"
        if not isinstance(item, dict) or set(item) != {"occurrence_path", "code"}:
            raise ValueError(f"{field} must carry only occurrence_path and code")
        path = _occurrence_paths([item["occurrence_path"]], f"{field}.occurrence_path")[0]
        items.append({"occurrence_path": path, "code": _code(item["code"], f"{field}.code")})
    return items
