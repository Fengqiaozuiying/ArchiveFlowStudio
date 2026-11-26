"""进度条填充色跟随主题强调色的回归测试。"""

import html
import unittest
from unittest.mock import patch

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

        with patch("src.utils.animate.current_palette") as palette:
            palette.return_value.is_dark = True
            merged = bar.mergeBar_next(50)

        self.assertIn("background-color:#e56b6f", merged)
        self.assertIn("color:#ed979a", merged)

    def test_animation_accent_lightening_depends_on_theme(self):
        bar = animate(html_mode=True)

        with patch("src.utils.animate.current_palette") as palette:
            for is_dark, expected in ((False, "#e87a7d"),
                                      (True, "#ed979a")):
                with self.subTest(is_dark=is_dark):
                    palette.return_value.is_dark = is_dark
                    output = bar.next2(fill_color="#e56b6f")
                    self.assertIn(f"color:{expected}", output)

    def test_explicit_color_overrides_theme_accent(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len1=20)

        html = bar.next1(50, "#123456")

        self.assertIn("background-color:#123456", html)
        self.assertNotIn("#e56b6f", html)

    def test_merged_animation_uses_explicit_color_for_both_segments(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len1=20)

        with patch("src.utils.animate.current_palette") as palette:
            palette.return_value.is_dark = False
            merged = bar.mergeBar_next(50, fill_color="#123456")

        self.assertIn("background-color:#123456", merged)
        self.assertIn("color:#2a4867", merged)
        self.assertNotIn("#e56b6f", merged)

    def test_plain_text_mode_has_no_color(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=False, len1=20)

        output = bar.next1(50)

        self.assertNotIn("background-color", output)

    def test_html_animation_uses_fixed_width_font_and_light_foreground_accent(self):
        set_runtime_accent("#e56b6f")
        bar = animate(html_mode=True, len2=12)
        bar.type = 0
        bar.s = (" ", "X", "Y")
        bar.reset()
        bar.buf[0][0] = "X"

        with patch("src.utils.animate.current_palette") as palette:
            palette.return_value.is_dark = False
            output = bar.next2()

        self.assertIn("font-family:'Courier New'", output)
        self.assertIn("color:#e87a7d", output)
        self.assertNotIn("background-color", output)
        text = output.partition(">")[2].rpartition("</span>")[0]
        self.assertEqual(len(html.unescape(text)), 12)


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
