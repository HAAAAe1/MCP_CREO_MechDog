"""Feedback 2026-12-04 7.5: cross-software sketch frame mapping (offline).

The 0.58.0 TXT run lost time on the Top-sketch ``v`` direction and the
extrusion sign. These cases pin the conversion table, the "only top is
live-verified" honesty rule and the refusal of unknown views.
"""

import unittest

from creo_mechdog import sketch_frame_mapping as mapping


class TopViewTests(unittest.TestCase):
    def test_top_maps_to_xz_with_a_negated_v(self):
        record = mapping.describe("top")
        self.assertEqual(record["mcp_plane"], "XZ")
        self.assertEqual(record["u_axis"], [1.0, 0.0, 0.0])
        self.assertEqual(record["v_axis"], [0.0, 0.0, 1.0])
        self.assertEqual(record["point_mapping"], {"u_mcp": "+x_txt", "v_mcp": "-z_txt"})
        self.assertEqual(mapping.map_point("top", [12.0, -34.0]), [12.0, 34.0])

    def test_a_positive_top_extrusion_is_mcp_negative(self):
        # MCP XZ normal is -Y; the TXT Top positive normal is +Y.
        self.assertEqual(mapping.extrude_direction("top", positive_txt=True), "negative")
        self.assertEqual(mapping.extrude_direction("top", positive_txt=False), "positive")

    def test_top_is_the_only_view_marked_live_verified(self):
        self.assertIn("0.58.0", mapping.describe("top")["verified"])
        for view in ("front", "right"):
            record = mapping.describe(view)
            self.assertIsNone(record["verified"])
            self.assertIn("not live-verified", record["note"])


class OtherViewTests(unittest.TestCase):
    def test_front_maps_identity_onto_xy(self):
        self.assertEqual(mapping.describe("front")["mcp_plane"], "XY")
        self.assertEqual(mapping.map_point("front", [5.0, -6.0]), [5.0, -6.0])
        self.assertEqual(mapping.extrude_direction("front", positive_txt=True), "positive")

    def test_right_maps_to_yz_with_a_negated_u(self):
        record = mapping.describe("right")
        self.assertEqual(record["mcp_plane"], "YZ")
        self.assertEqual(mapping.map_point("right", [5.0, 6.0]), [-5.0, 6.0])


class RefusalTests(unittest.TestCase):
    def test_unknown_view_lists_the_supported_ones(self):
        with self.assertRaises(ValueError) as caught:
            mapping.describe("bottom")
        self.assertIn("top", str(caught.exception))
        self.assertIn("front", str(caught.exception))

    def test_a_point_must_be_two_numbers(self):
        for bad in ([1.0], [1.0, "2"], [True, 2.0], None):
            with self.subTest(point=bad):
                with self.assertRaises(ValueError):
                    mapping.map_point("top", bad)

    def test_extrude_direction_requires_a_boolean(self):
        with self.assertRaises(ValueError):
            mapping.extrude_direction("top", positive_txt=1)

    def test_view_names_are_published(self):
        self.assertEqual(mapping.view_names(), ("top", "front", "right"))


if __name__ == "__main__":
    unittest.main()
