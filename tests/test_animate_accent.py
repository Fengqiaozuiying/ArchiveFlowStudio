"""进度条填充色跟随主题强调色的回归测试。"""

import html
import unittest
from unittest.mock import patch

from src.utils.animate import ANIMATE_TYPES, HTML_ANIMATE_TYPES, animate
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
        bar._reset_state()
        bar.buf[0][0] = "X"

        with patch("src.utils.animate.current_palette") as palette:
            palette.return_value.is_dark = False
            output = bar.next2()

        self.assertIn("font-family:'Courier New'", output)
        self.assertIn("color:#e87a7d", output)
        self.assertNotIn("background-color", output)
        text = output.partition(">")[2].rpartition("</span>")[0]
        self.assertEqual(len(html.unescape(text)), 12)

    def test_html_animation_displays_non_space_base_characters(self):
        animations = ANIMATE_TYPES + HTML_ANIMATE_TYPES
        animation_index = next(
            index for index, (animation_type, expressions) in
            enumerate(animations)
            if animation_type == 0 and expressions == ["/", "2", "B"])
        with patch("src.utils.animate.random.randint",
                   side_effect=[animation_index, 0, 8]):
            bar = animate(html_mode=True, len2=16)
            output = bar.next2()

        self.assertIn("/", output)
        self.assertGreater(output.count("/"), 1)

    def test_gui_can_run_html_only_unicode_expression(self):
        animations = ANIMATE_TYPES + HTML_ANIMATE_TYPES
        expression_index = next(
            index for index, animation in enumerate(animations)
            if animation[1][1] == "ʕ ᵔᴥᵔ ʔ")
        expression = animations[expression_index][1]
        random_values = [expression_index, 0, 12]

        with patch("src.utils.animate.random.randint",
                   side_effect=random_values):
            bar = animate(html_mode=True, len2=12)
            frames = [bar.next2() for _ in range(10)]

        self.assertEqual(bar.s, expression)
        self.assertEqual(bar.len2, 12)
        self.assertTrue(
            any("ʕ" in frame and "ᴥ" in frame for frame in frames))
        self.assertTrue(all("</span>" in frame for frame in frames))

    def test_reset_selects_a_different_html_expression(self):
        with patch("src.utils.animate.random.randint", side_effect=[0, 7]):
            bar = animate(html_mode=True, len2=12)
        previous = bar.s

        with patch("src.utils.animate.random.randint", side_effect=[0, 11]):
            bar.reset()

        self.assertNotEqual(bar.s, previous)
        self.assertEqual(bar.i, 0)

    def test_gui_can_still_select_existing_expression(self):
        with patch("src.utils.animate.random.randint", side_effect=[0, 7]):
            bar = animate(html_mode=True, len2=12)

        self.assertEqual(bar.s, ANIMATE_TYPES[0][1])

    def test_mode_pools_deduplicate_html_and_size_type2_type3_once(self):
        for html_mode in (False, True):
            with self.subTest(html_mode=html_mode):
                animations = (ANIMATE_TYPES + HTML_ANIMATE_TYPES
                              if html_mode else ANIMATE_TYPES)
                type2_max = max(
                    max(len(expressions[1]), len(expressions[2]))
                    for kind, expressions in animations if kind == 2)
                type3_max = max(
                    max(len(expressions[1]), len(expressions[2]))
                    for kind, expressions in animations if kind == 3)
                with patch("src.utils.animate.random.randint",
                           return_value=0):
                    bar = animate(html_mode=html_mode, len2=1)

                self.assertEqual(bar._animation_types, animations)
                self.assertEqual(bar._type2_max_length, type2_max)
                self.assertEqual(bar._type3_max_length, type3_max)
                self.assertEqual(bar.len2, max(type2_max, type3_max))

                for animation_type in (2, 3):
                    definition = max(
                        (animation for animation in animations
                         if animation[0] == animation_type),
                        key=lambda animation: max(
                            len(animation[1][1]), len(animation[1][2])))
                    bar.type, bar.s = definition
                    bar._reset_state()
                    for _ in range(bar.len2 * 2 + 2):
                        output = bar.next2()
                        if html_mode:
                            rendered = html.unescape(
                                output.partition(">")[2].rsplit(
                                    "</span>", 1)[0])
                        else:
                            rendered = output
                        self.assertEqual(len(rendered), bar.len2)

        self.assertTrue(
            all(animation not in ANIMATE_TYPES
                for animation in HTML_ANIMATE_TYPES))
        self.assertIn((1, [" ", "To be, or not to be", "The die is cast"]),
                      ANIMATE_TYPES)

    def test_cli_does_not_select_html_only_unicode_expression(self):
        with patch("src.utils.animate.random.randint",
                   side_effect=[len(ANIMATE_TYPES) - 1, 7]):
            bar = animate(html_mode=False, len2=12)

        self.assertNotEqual(bar.s, HTML_ANIMATE_TYPES[0][1])
        self.assertEqual(bar.len2, 12)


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
