"""Regression tests for the standalone battle settings wizard."""

import argparse
import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.parser = argparse.ArgumentParser()
        settings.add_arguments(self.parser)
        self.team = {"passives": {"aha": True}, "units": [{"name": "Example"}]}
        self.stage = {
            "buffs": [
                {"id": "joy", "name": "Supreme Joy", "details": {"value": 30}},
                {"id": "other", "name": "Second choice"},
            ]
        }

    def configure(self, *flags):
        return settings.configure(self.team, self.stage, self.parser.parse_args(flags))

    def wizard(self, answers, *flags):
        output = io.StringIO()
        with patch("builtins.input", side_effect=answers) as prompt, redirect_stdout(output):
            team, stage = self.configure("--interactive", *flags)
        return team, stage, output.getvalue(), prompt

    def test_no_silent_selection(self):
        with patch("builtins.input", side_effect=AssertionError("Unexpected prompt")):
            team, stage = self.configure()
        self.assertNotIn("selected_buff", stage)
        self.assertEqual(team["passives"], {"castorice": False, "sw": False, "aha": True})
        report = settings.summary(team, stage)
        self.assertIsNone(report["selected_buff"])
        self.assertIsNone(report["buff_name"])
        self.assertEqual(json.loads(json.dumps(report)), report)

    def test_overrides_and_deep_copy(self):
        self.stage["selected_buff"] = "other"
        team, stage = self.configure(
            "--castorice", "on", "--sw", "on", "--aha", "off", "--buff", "joy"
        )
        self.assertEqual(team["passives"], {"castorice": True, "sw": True, "aha": False})
        report = settings.summary(team, stage)
        self.assertEqual(report["selected_buff"], "joy")
        self.assertEqual(report["buff_name"], "Supreme Joy")
        report["passives"]["sw"] = False
        self.assertTrue(team["passives"]["sw"])
        team["units"][0]["name"] = "Changed"
        stage["buffs"][0]["details"]["value"] = 0
        self.assertEqual(self.team["units"][0]["name"], "Example")
        self.assertEqual(self.team["passives"], {"aha": True})
        self.assertEqual(self.stage["buffs"][0]["details"]["value"], 30)
        self.assertEqual(self.stage["selected_buff"], "other")

    def test_interactive_retry_and_numbered_choice(self):
        team, stage, output, prompts = self.wizard(
            ["bad", "yes", "", "off", "-1", "2"], "--sw", "on"
        )
        self.assertEqual(team["passives"], {"castorice": True, "sw": True, "aha": False})
        self.assertEqual(stage["selected_buff"], "other")
        self.assertIn("1. Supreme Joy (joy)", output)
        self.assertIn("2. Second choice (other)", output)
        self.assertEqual(prompts.call_count, 6)

    def test_interactive_keep_or_clear(self):
        self.stage["selected_buff"] = "joy"
        _, stage, _, _ = self.wizard([""] * 4)
        self.assertEqual(stage["selected_buff"], "joy")
        _, stage, _, _ = self.wizard(["", "", "", "0", "2"])
        self.assertEqual(stage["selected_buff"], "other")
        self.stage = {}
        _, stage, output, prompts = self.wizard([""] * 3)
        self.assertEqual(prompts.call_count, 3)
        self.assertNotIn("Stage buff", output)
        self.assertEqual(stage, {})

    def test_invalid_inputs_and_eof(self):
        with self.assertRaisesRegex(ValueError, "Unknown buff"):
            self.configure("--buff", "missing")
        with self.assertRaisesRegex(ValueError, "cancelled"):
            self.wizard(EOFError)
        self.stage["buffs"].append(self.stage["buffs"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.configure()
        self.stage = {}
        with self.assertRaisesRegex(ValueError, "no selectable"):
            self.configure("--buff", "joy")
        self.team["passives"] = {"sw": "off"}
        with self.assertRaisesRegex(ValueError, "true or false"):
            self.configure()


if __name__ == "__main__":
    unittest.main()
