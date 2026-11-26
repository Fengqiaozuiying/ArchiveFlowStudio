import unittest

from src.gui.content.settings_tab import _theme_color_swatch
from src.models.settings import ThemeColor, ThemeMode
from src.utils.theme_palette import palette_for


class SettingsThemeSwatchTests(unittest.TestCase):

    def test_swatch_uses_palette_accent_for_each_custom_theme_color(self):
        for theme in (ThemeMode.LIGHT, ThemeMode.DARK):
            for color in tuple(ThemeColor)[1:]:
                with self.subTest(theme=theme, color=color):
                    self.assertEqual(
                        _theme_color_swatch(theme, color),
                        palette_for(theme, color).colors["accent"])

    def test_no_color_swatch_uses_theme_window_color(self):
        for theme in (ThemeMode.LIGHT, ThemeMode.DARK):
            with self.subTest(theme=theme):
                self.assertEqual(
                    _theme_color_swatch(theme, ThemeColor.NONE),
                    palette_for(theme).colors["window"])


if __name__ == "__main__":
    unittest.main()
