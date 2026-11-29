"""BUG-153/183 receipt gap: a cut's volume evidence must not vanish by depth type.

The 2026-11-29 B-spline through_all repro (jobs aeab7660 / af0f5879) removed
material successfully but the operation carried no ``cut_volume_check`` and no
``volume_before/after/delta`` triple — the compact view showed a bare success.
These cases pin the repaired annotation: through_all keeps the measured removal
(and the probe cross-check) even when no analytic prism depth exists.
"""

import unittest

from creo_mechdog import operation_results


def _result(operations):
    return {"operations": operations, "aliases": {}}


def _sketch(label="sk", area=100.0, solved=100.0, bsplines=0):
    native = {"available": True, "solved_section_area_mm2": solved}
    if bsplines:
        native["b_spline_entities"] = bsplines
        native["closed_contours"] = 1
    return {
        "op": "sketch",
        "label": label,
        "profile": {"material_area_mm2": area},
        "native_section": native,
    }


def _cut(
    label="cut",
    sketch="sk",
    *,
    removed=500.0,
    delta=None,
    depth_type="through_all",
    depth=None,
    solved=None,
):
    record = {
        "op": "extrude",
        "label": label,
        "mode": "cut",
        "material_removed_mm3": removed,
        "extrude_depth": {"effective_depth_type": depth_type, "effective_depth_mm": depth},
    }
    if delta is not None:
        record["material_delta_mm3"] = delta
    if solved is not None:
        record["native_section"] = {"solved_section_area_mm2": solved}
    return record


def _inputs(sketch="sk"):
    return [{"op": "sketch", "label": sketch}, {"op": "extrude", "mode": "cut", "sketch": sketch}]


class ThroughAllReceipt(unittest.TestCase):
    def test_through_all_cut_keeps_measured_removal_receipt(self):
        result = _result([_sketch(), _cut(removed=500.0, delta=-500.0)])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertEqual(check["actual_removed_mm3"], 500.0)
        self.assertEqual(check["depth_type"], "through_all")
        self.assertIsNone(check["expected_prism_volume_mm3"])
        self.assertIsNone(check["removal_ratio"])
        self.assertIsNone(check["low_removal_warning"])
        self.assertIn("through_all", check["note"])
        self.assertTrue(check["delta_matches_removed"])
        self.assertEqual(check["material_delta_mm3"], -500.0)

    def test_through_all_without_probe_delta_omits_cross_check(self):
        result = _result([_sketch(), _cut(removed=500.0)])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertNotIn("delta_matches_removed", check)
        self.assertEqual(check["actual_removed_mm3"], 500.0)

    def test_inconsistent_probe_delta_is_flagged(self):
        result = _result([_sketch(), _cut(removed=500.0, delta=-400.0)])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertFalse(check["delta_matches_removed"])

    def test_removal_falls_back_to_negative_material_delta(self):
        record = _cut(removed=None, delta=-500.0)
        record.pop("material_removed_mm3")
        result = _result([_sketch(), record])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertEqual(check["actual_removed_mm3"], 500.0)

    def test_bspline_risk_note_survives_on_through_all(self):
        result = _result([_sketch(bsplines=2), _cut(removed=500.0, delta=-500.0)])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertTrue(check["b_spline_cut_risk"])
        self.assertIn("B-spline", check["note"])

    def test_solved_section_fallback_for_area(self):
        result = _result([_sketch(area=None), _cut(removed=500.0, solved=100.0)])
        result["operations"][0]["profile"] = {}
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertEqual(check["area_source"], "native_solved_section")
        self.assertEqual(check["profile_area_mm2"], 100.0)


class PrismCutUnchanged(unittest.TestCase):
    def test_blind_cut_still_evaluates_prism_ratio(self):
        result = _result(
            [_sketch(), _cut(removed=500.0, delta=-500.0, depth_type="blind", depth=5.0)]
        )
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertEqual(check["expected_prism_volume_mm3"], 500.0)
        self.assertEqual(check["removal_ratio"], 1.0)
        self.assertFalse(check["low_removal_warning"])
        self.assertEqual(check["warning_threshold_ratio"], 0.05)

    def test_blind_low_removal_still_warns(self):
        result = _result([_sketch(), _cut(removed=10.0, depth_type="blind", depth=5.0)])
        operation_results.annotate_cut_volume_check(result, _inputs())
        check = result["operations"][1]["cut_volume_check"]
        self.assertTrue(check["low_removal_warning"])


if __name__ == "__main__":
    unittest.main()
