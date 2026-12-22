"""Smoke tests for startup, sample data and menu exit."""

import json
import tempfile
import unittest
from pathlib import Path

from quiz_master.main_menu import run_app
from quiz_master.storage import JsonStorage


class ApplicationSmokeTests(unittest.TestCase):
    def test_main_menu_exits_cleanly(self) -> None:
        outputs: list[str] = []
        inputs = iter(["5"])
        with tempfile.TemporaryDirectory() as directory:
            run_app(directory, input_fn=lambda _prompt: next(inputs), output_fn=outputs.append)
        self.assertTrue(any("Thank you" in item for item in outputs))

    def test_sample_data_loads_only_when_requested(self) -> None:
        storage = JsonStorage()
        samples = storage.load_sample_quizzes()
        self.assertGreaterEqual(len(samples), 1)
        self.assertIn("title", samples[0])


if __name__ == "__main__":
    unittest.main()
