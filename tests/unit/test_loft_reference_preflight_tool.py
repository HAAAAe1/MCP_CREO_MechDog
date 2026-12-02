"""FEAT-086: exercise the offline branch through the advertised modeling tool."""

import asyncio
import unittest
from unittest.mock import patch

from mcp.server.mcpserver.exceptions import ToolError

from creo_mechdog import server
from creo_mechdog.loft_chain_preflight import example
from creo_mechdog.schema import validate_operations


class LoftReferencePreflightToolTests(unittest.TestCase):
    def setUp(self):
        snapshot = example()
        self.request = {
            "model_id": snapshot["model_id"],
            "expected_revision": snapshot["revision"],
            "label": "loft_sample",
            "sections": snapshot.pop("sections"),
            "guides": snapshot.pop("guides"),
            "mode": "preflight_references",
            "reference_snapshot": snapshot,
        }

    def call(self, **overrides):
        with (
            patch.object(server.startup, "require_ready", side_effect=AssertionError("Creo")),
            patch.object(server.general, "submit", side_effect=AssertionError("job")),
        ):
            return asyncio.run(server.creo_surface_loft(**(self.request | overrides)))

    def test_offline_report_and_missing_curve(self):
        self.assertTrue(self.call()["passed"])
        snapshot = dict(self.request["reference_snapshot"])
        snapshot["geometry"] = snapshot["geometry"][:-1]
        self.assertFalse(self.call(reference_snapshot=snapshot)["passed"])

    def test_no_implicit_submission_or_unbound_snapshot(self):
        for overrides in (
            {"mode": "create"},
            {"reference_snapshot": None},
            {"expected_revision": 2},
            {"model_id": "different_part"},
            {"reference_snapshot": self.request["reference_snapshot"] | {"sections": []}},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ToolError):
                self.call(**overrides)

    def test_create_refuses_unverified_chain_on_either_route(self):
        for route in ("element_tree", "resident_panel"):
            operation = {
                "op": "surface_loft",
                "label": "surface_sample",
                "creation_route": route,
                "sections": self.request["sections"],
            }
            with (
                self.subTest(route=route),
                self.assertRaisesRegex(ValueError, r"sections\[0\].*preflight_references"),
            ):
                validate_operations([operation])
