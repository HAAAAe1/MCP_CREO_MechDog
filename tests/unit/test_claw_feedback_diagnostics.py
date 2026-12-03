"""Regression coverage for the 2026-12-02 claw-grabber feedback (BUG-221..224, FEAT-112).

Offline only: no Toolkit connection, no native worker. The fixtures replay the
shapes the Creo 10 rebuild met:

- an ``extrude mode="add"`` with ``depth_type="through_all"`` is refused with
  the rewrite the client needs, and the field descriptions state the coupling;
- ``sketch endpoint_policy``/``max_endpoint_move_mm`` descriptions state the
  dependency and the recommended magnitude;
- ``rotation_matrix`` describes the client-side orthonormalization;
- ``creo_list_components`` turns an unknown ``fields`` entry into a ToolError
  at the MCP boundary (the SDK used to mask it as "Error executing tool") and
  points at the ``transform`` projection;
- a ``detail=full`` job page carries ``saved_file_reloaded_and_verified`` on
  every page instead of only on the result_entries page.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

import server
from creo_mechdog import generic_bridge
from creo_mechdog.component_pages import component_page
from creo_mechdog.job_pages import job_page
from creo_mechdog.model_queries import RESPONSE_BUDGET
from creo_mechdog.schema import (
    AssemblyPose,
    ExtrudeOp,
    SketchGeometryOp,
    SketchOp,
    validate_operations,
)


def rectangle_sketch(label: str = "boss_sketch") -> dict:
    return {
        "op": "sketch",
        "label": label,
        "plane": "XY",
        "entities": [{"type": "rectangle", "name": "boss_box", "min": [-20, -10], "max": [20, 10]}],
    }


def boss_extrude(**overrides) -> dict:
    operation = {
        "op": "extrude",
        "label": "boss_extrude",
        "sketch": "boss_sketch",
        "mode": "add",
        "direction": "symmetric",
        "depth_type": "through_all",
    }
    operation.update(overrides)
    return operation


def paged_manifest(reloaded: bool | None) -> dict:
    """A succeeded generic plan large enough to page at detail=full."""
    count = 120
    operations = [
        {"op": "extrude", "label": f"ex_{i:03d}", "sketch": f"sk_{i:03d}", "depth": 25.0}
        for i in range(count)
    ]
    result = {
        "success": True,
        "operations": [
            {
                "op": "extrude",
                "index": i,
                "label": f"ex_{i:03d}",
                "succeeded": True,
                "execution_status": "succeeded",
                "effect_status": "committed",
                "native_section": {
                    "available": True,
                    "closed_contours": 1,
                    "contours": 1,
                    "entities": 4,
                },
            }
            for i in range(count)
        ],
    }
    if reloaded is not None:
        result["saved_file_reloaded_and_verified"] = reloaded
    return {
        "job_id": "a" * 32,
        "kind": "generic",
        "model_id": "e" * 32,
        "status": "succeeded",
        "stage": "verified",
        "revision": 2,
        "readonly": False,
        "created_at": "2026-12-02T00:00:00+00:00",
        "started_at": "2026-12-02T00:00:01+00:00",
        "finished_at": "2026-12-02T00:00:36+00:00",
        "operations": operations,
        "operation_count": count,
        "result": result,
    }


class ExtrudeDepthTypeDiscoverabilityTests(unittest.TestCase):
    """BUG-221: the cut-only rule and the symmetric depth meaning are published."""

    def test_add_through_all_error_names_the_rewrite(self) -> None:
        with self.assertRaises(ValidationError) as ctx:
            validate_operations([rectangle_sketch(), boss_extrude()])
        message = str(ctx.exception)
        self.assertIn("through_all is supported for cuts only", message)
        self.assertIn("depth_type='blind'", message)
        self.assertIn("direction='symmetric'", message)
        self.assertIn("total length", message)

    def test_field_descriptions_publish_the_coupling(self) -> None:
        depth_type = ExtrudeOp.model_fields["depth_type"].description
        self.assertIn("cuts only", depth_type)
        self.assertIn("mode='cut'", depth_type)
        direction = ExtrudeOp.model_fields["direction"].description
        self.assertIn("depth is the total length", direction)
        depth = ExtrudeOp.model_fields["depth"].description
        self.assertIn("TOTAL length", depth)
        mode = ExtrudeOp.model_fields["mode"].description
        self.assertIn("cut only", mode)

    def test_symmetric_blind_boss_still_validates(self) -> None:
        validated = validate_operations(
            [rectangle_sketch(), boss_extrude(depth_type="blind", depth=40.0)]
        )
        self.assertEqual(validated[1]["direction"], "symmetric")
        self.assertEqual(validated[1]["depth"], 40.0)


class EndpointWeldDiscoverabilityTests(unittest.TestCase):
    """BUG-222: the weld bound is published on both sketch entries."""

    def test_both_sketch_entries_share_the_descriptions(self) -> None:
        for model in (SketchOp, SketchGeometryOp):
            policy = model.model_fields["endpoint_policy"].description
            self.assertIn("'weld'", policy)
            self.assertIn("REQUIRES max_endpoint_move_mm", policy)
            bound = model.model_fields["max_endpoint_move_mm"].description
            self.assertIn("Required with endpoint_policy='weld'", bound)
            self.assertIn("0.01-0.05 mm", bound)


class RotationMatrixDiscoverabilityTests(unittest.TestCase):
    """FEAT-112: the description carries the client-side orthonormalization."""

    def test_description_has_the_gram_schmidt_steps(self) -> None:
        text = AssemblyPose.model_fields["rotation_matrix"].description
        self.assertIn("never transposed, orthonormalized or repaired", text)
        self.assertIn("x = normalize(X)", text)
        self.assertIn("y = normalize(Y - (Y.x)*x)", text)
        self.assertIn("z = cross(x, y)", text)

    def test_standalone_tool_docstrings_carry_the_same_steps(self) -> None:
        for tool in (server.creo_assemble_component, server.creo_component_placement):
            self.assertIn("x = normalize(X)", tool.__doc__)
            self.assertIn("z = cross(x, y)", tool.__doc__)
        self.assertIn("through_all", server.creo_execute_plan.__doc__)
        self.assertIn("depth = total length", server.creo_execute_plan.__doc__)


class ComponentListFieldErrorsTests(unittest.IsolatedAsyncioTestCase):
    """BUG-223: unknown fields are diagnosed, not masked."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="bug223_components_")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        components = []
        for index in range(3):
            components.append(
                {
                    "name": f"c_{index}",
                    "feature_id": 100 + index,
                    "transform": [
                        [1.0, 0.0, 0.0, 0.0],
                        [0.0, 1.0, 0.0, 0.0],
                        [0.0, 0.0, 1.0, 0.0],
                        [10.0 * index, 0.0, 0.0, 1.0],
                    ],
                    "placement_status": "fixed",
                }
            )
        self.model = {
            "model_id": "d" * 32,
            "model_name": "bug223_asm",
            "model_type": "assembly",
            "status": "ready",
            "revision": 1,
            "inspection": {"components": components},
        }
        folder = self.root / self.model["model_id"]
        folder.mkdir()
        (folder / "model.json").write_text(json.dumps(self.model), encoding="utf-8")
        patcher = patch.object(generic_bridge, "MODELS", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.components = components

    async def test_unknown_field_is_a_tool_error_with_the_known_list(self):
        with self.assertRaisesRegex(
            ToolError, r"unknown component field\(s\) \['translation'\]; available fields are"
        ):
            await server.mcp.call_tool(
                "creo_list_components",
                {"model_id": self.model["model_id"], "fields": ["name", "translation"]},
            )

    async def test_transform_projection_hint_and_known_projection(self):
        with self.assertRaisesRegex(
            ToolError, r"translation is not a record key: translation = transform\[3\]\[0:3\]"
        ):
            await server.mcp.call_tool(
                "creo_list_components",
                {"model_id": self.model["model_id"], "fields": ["translation", "rotation_matrix"]},
            )
        reply = await server.mcp.call_tool(
            "creo_list_components",
            {"model_id": self.model["model_id"], "fields": ["name", "transform"]},
        )
        self.assertFalse(reply.is_error)
        page = json.loads(reply.content[0].text)
        self.assertEqual(
            page["components"][1]["transform"][3][:3],
            [10.0, 0.0, 0.0],
        )

    def test_pager_error_lists_every_unknown_name(self):
        with self.assertRaisesRegex(
            ValueError,
            r"unknown component field\(s\) \['rotation_matrix', 'translation'\].*transform\[0:3\]\[0:3\]",
        ):
            component_page(
                self.model["model_id"],
                1,
                self.components,
                aliases={},
                deleted_identities=[],
                identity_key="identity",
                fields=["rotation_matrix", "translation"],
            )

    def test_tool_schema_describes_fields_and_limit(self):
        import asyncio

        tools = {tool.name: tool for tool in asyncio.run(server.mcp.list_tools())}
        properties = tools["creo_list_components"].input_schema["properties"]
        self.assertIn("transform[3][0:3]", properties["fields"]["description"])
        self.assertIn("Upper bound on records per page", properties["limit"]["description"])
        self.assertIn("next_cursor until complete", properties["limit"]["description"])


class JobPageSaveReloadFlagTests(unittest.TestCase):
    """BUG-224: every full-detail page states the save/reload proof."""

    def test_pages_carry_the_flag_from_the_result(self) -> None:
        manifest = paged_manifest(True)
        cursor = None
        pages = 0
        while True:
            page = job_page(manifest, limit=10, cursor=cursor)
            self.assertEqual(page["saved_file_reloaded_and_verified"], True)
            self.assertEqual(page["stage"], "verified")
            self.assertLessEqual(
                len(json.dumps(page, ensure_ascii=False).encode("utf-8")), RESPONSE_BUDGET
            )
            pages += 1
            cursor = page["next_cursor"]
            if cursor is None:
                break
        self.assertGreater(pages, 1)

    def test_flag_is_absent_when_the_result_has_none(self) -> None:
        page = job_page(paged_manifest(None), limit=10)
        self.assertNotIn("saved_file_reloaded_and_verified", page)

    def test_false_is_reported_as_false(self) -> None:
        page = job_page(paged_manifest(False), limit=10)
        self.assertIs(page["saved_file_reloaded_and_verified"], False)


if __name__ == "__main__":
    unittest.main()
