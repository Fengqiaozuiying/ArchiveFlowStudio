import re
import unittest
from pathlib import Path

from src.models.settings import GlobalSettings, ThemeColor, ThemeMode
from src.utils.theme_palette import (DISK_CAPACITY_COLORS, palette_for,
                                     resolve_stylesheet)


class ThemePaletteTests(unittest.TestCase):

    def test_theme_mode_and_color_round_trip_independently(self):
        settings = GlobalSettings.from_dict({
            "theme": "dark",
            "theme_color": "coral"
        })

        self.assertEqual(settings.theme, ThemeMode.DARK)
        self.assertEqual(settings.theme_color, ThemeColor.CORAL)
        self.assertEqual(settings.to_dict()["theme"], "dark")
        self.assertEqual(settings.to_dict()["theme_color"], "coral")
        self.assertEqual(GlobalSettings().theme_color, ThemeColor.NONE)

    def test_legacy_accent_themes_migrate_to_mode_and_color(self):
        expected = {
            "ying": (ThemeMode.DARK, ThemeColor.YING),
            "garnet": (ThemeMode.LIGHT, ThemeColor.GARNET),
            "coral": (ThemeMode.DARK, ThemeColor.CORAL),
            "amber": (ThemeMode.DARK, ThemeColor.AMBER),
            "moss": (ThemeMode.DARK, ThemeColor.MOSS),
        }
        for legacy_value, (mode, color) in expected.items():
            with self.subTest(legacy_value=legacy_value):
                settings = GlobalSettings.from_dict({"theme": legacy_value})
                self.assertEqual((settings.theme, settings.theme_color),
                                 (mode, color))

        overridden = GlobalSettings.from_dict({
            "theme": "ying",
            "theme_color": "none"
        })
        self.assertEqual(overridden.theme, ThemeMode.DARK)
        self.assertEqual(overridden.theme_color, ThemeColor.NONE)

    def test_none_preserves_standard_palette_and_custom_colors_tint_it(self):
        light_standard = palette_for(ThemeMode.LIGHT)
        dark_standard = palette_for(ThemeMode.DARK, ThemeColor.NONE)
        self.assertEqual(light_standard.colors["accent"], "#007acc")
        self.assertEqual(light_standard.colors["window"], "#ffffff")
        self.assertEqual(dark_standard.colors["window"], "#1e1e1e")

        for theme in (ThemeMode.LIGHT, ThemeMode.DARK):
            standard = palette_for(theme, ThemeColor.NONE)
            for color in tuple(ThemeColor)[1:]:
                with self.subTest(theme=theme, color=color):
                    palette = palette_for(theme, color)
                    self.assertEqual(palette.is_dark, theme.is_dark)
                    self.assertNotEqual(palette.colors["window"],
                                        standard.colors["window"])
                    self.assertNotEqual(palette.colors["surface"],
                                        standard.colors["surface"])
                    self.assertNotEqual(palette.colors["icon_normal"],
                                        standard.colors["icon_normal"])
                    self.assertEqual(palette.colors["primary_button"],
                                     palette.colors["accent"])
                    self.assertEqual(palette.colors["settings_button"],
                                     palette.colors["accent"])
                    self.assertEqual(palette.colors["status_running"],
                                     palette.colors["accent"])

    def test_color_palettes_use_the_requested_accent(self):
        expected = {
            ThemeColor.GARNET: "#934948",
            ThemeColor.CORAL: "#dc6b5b",
            ThemeColor.AMBER: "#f2b576",
            ThemeColor.MOSS: "#acbd89",
            ThemeColor.YING: "#588c7f",
        }
        for color, accent in expected.items():
            with self.subTest(color=color):
                palette = palette_for(ThemeMode.LIGHT, color)
                self.assertEqual(palette.colors["accent"], accent)
                self.assertEqual(palette.colors["status_warning"], "#f39c12")
                self.assertEqual(palette.colors["status_error"], "#e74c3c")

        self.assertEqual(
            DISK_CAPACITY_COLORS,
            ((30, "#588c7f"), (55, "#acbd89"), (75, "#f2b576"),
             (90, "#dc6b5b"), (100, "#934948")))

    def test_stylesheet_color_tokens_keep_standard_and_apply_accents(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        for mode, stylesheet_name in (
                (ThemeMode.LIGHT, "light_theme.qss"),
                (ThemeMode.DARK, "dark_theme.qss")):
            original = (styles_dir / stylesheet_name).read_text(
                encoding="utf-8")
            palette = palette_for(mode)
            resolved = resolve_stylesheet(original, palette)
            for source, expected in palette.qss_replacements.items():
                if source in original:
                    self.assertIn(expected, resolved)

            for color in tuple(ThemeColor)[1:]:
                accent_palette = palette_for(mode, color)
                resolved = resolve_stylesheet(original, accent_palette)
                self.assertIn(accent_palette.colors["accent"], resolved)
                self.assertNotIn("#007acc", resolved)
                self.assertNotIn("@primary_button@", resolved)
                self.assertIn(
                    f"background-color: {accent_palette.colors['primary_button']}",
                    resolved)

    def test_qss_colors_are_registered_in_palette_tokens(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        for mode in (ThemeMode.LIGHT, ThemeMode.DARK):
            stylesheet_name = ("dark_theme.qss" if mode.is_dark else
                               "light_theme.qss")
            qss = (styles_dir / stylesheet_name).read_text(encoding="utf-8")
            colors = set(re.findall(r"#[0-9a-fA-F]{6}", qss))
            self.assertLessEqual(colors,
                                 set(palette_for(mode).qss_replacements))


if __name__ == "__main__":
    unittest.main()
