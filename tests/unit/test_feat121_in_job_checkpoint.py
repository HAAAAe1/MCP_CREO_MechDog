"""FEAT-121 / gap 5.3: a mid-plan save cannot be a checkpoint.

The executor saves once after the last operation and rolls a failed job back to
the verified baseline, so ``save`` followed by more operations persists nothing
midway. These cases pin the explicit refusal that replaced that silent no-op;
the frozen in-job multi-checkpoint boundary itself is unchanged.
"""

import unittest

from creo_mechdog.generic_bridge import validate_save_position


class SavePositionTests(unittest.TestCase):
    def test_mid_plan_save_is_refused_with_the_split_job_recipe(self):
        operations = [
            {"op": "sketch", "label": "a"},
            {"op": "save"},
            {"op": "extrude", "label": "b"},
        ]
        with self.assertRaisesRegex(ValueError, "terminal.*no checkpoint"):
            validate_save_position(operations)
        with self.assertRaisesRegex(ValueError, "expected_revision"):
            validate_save_position(operations)

    def test_terminal_save_and_save_only_plan_keep_the_old_behaviour(self):
        validate_save_position([{"op": "sketch", "label": "a"}, {"op": "save"}])
        validate_save_position([{"op": "save"}])

    def test_plan_without_save_is_unchanged(self):
        validate_save_position([{"op": "sketch", "label": "a"}, {"op": "extrude", "label": "b"}])

    def test_error_names_the_offending_index_and_creates_no_job(self):
        operations = [{"op": "save"}, {"op": "save"}, {"op": "sketch", "label": "a"}]
        with self.assertRaisesRegex(ValueError, r"operations\[1\]\.save"):
            validate_save_position(operations)
        with self.assertRaisesRegex(ValueError, "No job was created"):
            validate_save_position(operations)
