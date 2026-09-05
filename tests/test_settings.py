"""Unit tests for settings persistence. Run: python -m unittest discover tests"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data.settings import Settings  # noqa: E402


class SettingsTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        os.unlink(self.path)  # start with no file on disk

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def test_defaults_when_file_missing(self):
        settings = Settings.load(self.path)
        self.assertEqual(settings.theme, "light")
        self.assertEqual(settings.font_size, 10)

    def test_round_trip(self):
        Settings(theme="dark", font_family="Georgia", font_size=13).save(self.path)
        loaded = Settings.load(self.path)
        self.assertEqual(loaded.theme, "dark")
        self.assertEqual(loaded.font_family, "Georgia")
        self.assertEqual(loaded.font_size, 13)

    def test_corrupt_file_falls_back_to_defaults(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{not valid json")
        self.assertEqual(Settings.load(self.path).theme, "light")

    def test_wrong_types_are_ignored_per_field(self):
        """A hand-edited file must not break startup."""
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"theme": "dark", "font_size": "huge"}, fh)
        loaded = Settings.load(self.path)
        self.assertEqual(loaded.theme, "dark")  # valid field kept
        self.assertEqual(loaded.font_size, 10)  # bad field defaulted

    def test_unknown_keys_are_dropped(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"theme": "dark", "nonsense": 1}, fh)
        self.assertEqual(Settings.load(self.path).theme, "dark")

    def test_json_list_is_not_a_settings_object(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump(["dark"], fh)
        self.assertEqual(Settings.load(self.path).theme, "light")


if __name__ == "__main__":
    unittest.main()
