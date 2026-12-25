"""Offline regression cases for the synthetic compatibility example."""

import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from examples import compatibility as demo


class CompatibilityTest(unittest.TestCase):
    def test_examples_report_exact_reasons(self):
        for name, label, sample, expected in demo.cases():
            with self.subTest(profile=name, case=label):
                self.assertEqual(demo.check(name, sample), expected)

    def test_missing_fields_are_rejected(self):
        for name in demo.PROFILES:
            for key in demo.sample_for(name):
                with self.subTest(profile=name, key=key):
                    sample = demo.sample_for(name)
                    del sample[key]
                    self.assertEqual(demo.check(name, sample), [key])
            for slot, view in demo.sample_for(name)["views"].items():
                for key in view:
                    with self.subTest(profile=name, slot=slot, key=key):
                        sample = demo.sample_for(name)
                        del sample["views"][slot][key]
                        self.assertEqual(demo.check(name, sample), [f"views.{slot}.{key}"])

    def test_xarm6_needs_both_external_views(self):
        sample = demo.sample_for("xarm6")
        del sample["views"]["exterior_2"]
        self.assertEqual(demo.check("xarm6", sample), ["views"])

    def test_xarm6_requires_g2_even_with_same_closure_units(self):
        sample = demo.sample_for("xarm6")
        self.assertEqual(sample["gripper_model"], "ufactory_g2")
        sample["gripper_model"] = demo.PROFILES["gen3"]["gripper_model"]
        self.assertEqual(demo.check("xarm6", sample), ["gripper_model"])

    def test_clock_mismatch_prevents_age_comparison(self):
        sample = demo.sample_for("gen3")
        sample["views"]["right_wrist_0_rgb"].update(clock="other", captured_ms=0)
        self.assertEqual(demo.check("gen3", sample), ["views.right_wrist_0_rgb.clock"])

    def test_timestamp_boundaries_and_invalid_types(self):
        for stamp in (demo.NOW_MS, demo.NOW_MS - demo.MAX_AGE_MS, True, float("nan"), "1000"):
            with self.subTest(stamp=stamp):
                sample = demo.sample_for("fr3")
                sample["views"]["base_0_rgb"].update(captured_ms=stamp, available_ms=demo.NOW_MS)
                expected = [] if type(stamp) is int else ["views.base_0_rgb.captured_ms"]
                self.assertEqual(demo.check("fr3", sample), expected)

    def test_captured_before_decision_but_unavailable(self):
        sample = demo.sample_for("xarm6")
        camera = sample["views"]["exterior_2"]
        camera.update(captured_ms=demo.NOW_MS - 1, available_ms=demo.NOW_MS + 1)
        self.assertEqual(demo.check("xarm6", sample), ["views.exterior_2.late_arrival"])
        camera["available_ms"] = demo.NOW_MS
        self.assertEqual(demo.check("xarm6", sample), [])

    def test_malformed_metadata(self):
        sample = demo.sample_for("gen3")
        sample["action_dim"] = 8.0
        sample["views"]["base_0_rgb"]["available_ms"] = False
        self.assertEqual(demo.check("gen3", sample), ["action_dim", "views.base_0_rgb.available_ms"])

    def test_exit_status_detects_unexpected_acceptance(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(demo.main(), 0)
            with patch.object(demo, "check", return_value=[]):
                self.assertEqual(demo.main(), 1)
