"""进度条填充色跟随主题强调色的回归测试。"""

import unittest

from src.utils.animate import animate
from src.utils.theme_palette import (DEFAULT_ACCENT, accent_rgba,
                                     runtime_accent, set_runtime_accent)


class AnimateAccentTests(unittest.TestCase):

    def tearDown(self):
        set_runtime_accent(None)

    def test_fill_falls_back_to_default_accent(self):
        bar = animate(html_mode=True, len1=20)

        html = bar.next1(50)

        self.assertEqual(runtime_accent(), DEFAULT_ACCENT)
        self.assertIn(f"background-color:{DEFAULT_ACCENT}", html)

    def test_fill_follows_theme_accent(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len1=20)

        html = bar.next1(50)

        self.assertIn("background-color:#e56b6f", html)
        self.assertNotIn(DEFAULT_ACCENT, html)

    def test_merged_bar_follows_theme_accent(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len1=20)

        merged = bar.mergeBar_next(50)

        self.assertIn("background-color:#e56b6f", merged)

    def test_explicit_color_overrides_theme_accent(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len1=20)

        html = bar.next1(50, "#123456")

        self.assertIn("background-color:#123456", html)
        self.assertNotIn("#e56b6f", html)

    def test_plain_text_mode_has_no_color(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=False, len1=20)

        output = bar.next1(50)

        self.assertNotIn("background-color", output)


class AccentRgbaTests(unittest.TestCase):

    def tearDown(self):
        set_runtime_accent(None)

    def test_uses_runtime_accent_by_default(self):
        self.assertEqual(accent_rgba(0.25), "rgba(0, 122, 204, 0.25)")

    def test_follows_theme_accent(self):
        set_runtime_accent("#e56b6f")

        self.assertEqual(accent_rgba(0.4), "rgba(229, 107, 111, 0.4)")

    def test_accepts_short_and_explicit_color(self):
        set_runtime_accent("#e56b6f")

        self.assertEqual(accent_rgba(0.15, "#0af"), "rgba(0, 170, 255, 0.15)")

    def test_falls_back_when_color_is_not_hex(self):
        set_runtime_accent("not-a-color")

        self.assertEqual(accent_rgba(0.5), "rgba(0, 122, 204, 0.5)")


if __name__ == "__main__":
    unittest.main()
