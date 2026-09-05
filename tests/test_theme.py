"""Palette integrity and contrast tests.

These guard the accessibility promise each theme makes: text must stay legible
on its own background, and the CVD palettes must avoid red/green opposition.
Run with: python -m unittest discover tests
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from src.ui import theme  # noqa: E402

AA_TEXT = 4.5
AA_LARGE = 3.0


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(fg: str, bg: str) -> float:
    a, b = luminance(fg), luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


class ContrastTests(unittest.TestCase):
    def test_body_text_meets_aa(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertGreaterEqual(contrast(p.ink, p.page_bg), AA_TEXT)
                self.assertGreaterEqual(contrast(p.ink_secondary, p.surface), AA_TEXT)

    def test_muted_captions_meet_aa(self):
        """Card titles and axis labels use ink_muted — it is real text."""
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertGreaterEqual(contrast(p.ink_muted, p.surface), AA_TEXT)

    def test_button_label_on_accent_meets_aa(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertGreaterEqual(contrast(p.on_accent, p.accent), AA_TEXT)

    def test_money_and_accent_meet_large_text_aa(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertGreaterEqual(contrast(p.money_positive, p.surface), AA_LARGE)
                self.assertGreaterEqual(contrast(p.money_negative, p.surface), AA_LARGE)
                self.assertGreaterEqual(contrast(p.accent, p.surface), AA_LARGE)


class PaletteTests(unittest.TestCase):
    def test_all_themes_are_complete(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertEqual(p.key, key)
                self.assertEqual(len(p.categorical), 8, "ramp must fill all 8 slots")
                for color in p.categorical + [p.ink, p.page_bg, p.accent]:
                    self.assertRegex(color, r"^#[0-9a-fA-F]{6}$")

    def test_categorical_slots_are_distinct(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                self.assertEqual(len(set(p.categorical)), len(p.categorical))

    def test_cvd_palettes_avoid_red_green_opposition(self):
        """The point of the CVD themes: income vs expense must not rely on a
        red/green (or red/blue-green) distinction that dichromats can't see."""
        for key in ("cvd_light", "cvd_dark", "cvd_high_contrast"):
            p = theme.THEMES[key]
            with self.subTest(theme=key):
                # Blue/orange axis: the two series differ in the blue channel
                income_b = int(p.income_series.lstrip("#")[4:6], 16)
                expense_b = int(p.expense_series.lstrip("#")[4:6], 16)
                self.assertGreater(
                    abs(income_b - expense_b), 40,
                    "series should separate on the blue axis, not red/green",
                )
                # And by lightness, so they survive grayscale too
                self.assertGreater(
                    abs(luminance(p.income_series) - luminance(p.expense_series)),
                    0.05,
                )


class SwitchingTests(unittest.TestCase):
    def tearDown(self):
        theme.set_theme(theme.DEFAULT_THEME)

    def test_set_theme_rebinds_module_attributes(self):
        theme.set_theme("dark")
        self.assertEqual(theme.INK, theme.DARK.ink)
        self.assertEqual(theme.PAGE_BG, theme.DARK.page_bg)
        theme.set_theme("light")
        self.assertEqual(theme.INK, theme.LIGHT.ink)
        self.assertEqual(theme.PAGE_BG, theme.LIGHT.page_bg)

    def test_unknown_theme_falls_back_to_light(self):
        self.assertEqual(theme.set_theme("no-such-theme").key, "light")

    def test_stylesheet_reflects_active_palette(self):
        for key, p in theme.THEMES.items():
            with self.subTest(theme=key):
                theme.set_theme(key)
                sheet = theme.stylesheet()
                self.assertIn(p.page_bg, sheet)
                self.assertIn(p.surface, sheet)

    def test_stylesheet_applies_font_settings(self):
        theme.set_theme("light")
        sheet = theme.stylesheet("Georgia", 13)
        self.assertIn("font-family: 'Georgia'", sheet)
        self.assertIn("font-size: 13pt", sheet)

    def test_system_default_font_sets_no_family(self):
        sheet = theme.stylesheet(theme.DEFAULT_FONT_FAMILY, 10)
        self.assertNotIn("font-family:", sheet)

    def test_categorical_exposed_as_qcolor(self):
        theme.set_theme("dark")
        self.assertEqual(len(theme.CATEGORICAL), 8)
        self.assertEqual(
            theme.CATEGORICAL[0].name().lower(), theme.DARK.categorical[0].lower()
        )


if __name__ == "__main__":
    unittest.main()
