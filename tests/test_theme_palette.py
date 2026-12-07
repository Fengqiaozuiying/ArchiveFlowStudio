import re
import unittest
from pathlib import Path

from src.models.settings import GlobalSettings, ThemeColor, ThemeMode
from src.utils.theme_palette import (DISK_CAPACITY_COLORS, METRICS,
                                     current_palette, current_status_color,
                                     palette_for, resolve_stylesheet,
                                     set_current_palette, status_color_token)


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

    def test_missing_max_parallel_tasks_uses_model_default(self):
        self.assertEqual(GlobalSettings.from_dict({}).max_parallel_tasks,
                         GlobalSettings().max_parallel_tasks)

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

    def test_task_statuses_map_to_semantic_palette_tokens(self):
        expected = {
            "idle": "status_idle",
            "countdown": "status_countdown",
            "queued": "status_queued",
            "pending": "status_queued",
            "running": "status_running",
            "pausing": "status_pausing",
            "wait_resume": "status_wait_resume",
            "stopping": "status_stopping",
            "completed": "status_completed",
            "failed": "status_failed",
            "interrupted": "status_interrupted",
        }
        for status, token in expected.items():
            with self.subTest(status=status):
                self.assertEqual(status_color_token(status), token)

        self.assertIsNone(status_color_token("unknown"))

    def test_countdown_color_uses_active_theme_accent(self):
        original_palette = current_palette()
        try:
            palette = palette_for(ThemeMode.DARK, ThemeColor.CORAL)
            set_current_palette(palette)

            self.assertEqual(
                current_status_color("countdown", "#3498db"),
                palette.colors["status_countdown"])
            self.assertEqual(
                current_status_color("running", "#27ae60"), "#27ae60")
        finally:
            set_current_palette(original_palette)

    def test_light_and_dark_tokens_share_the_same_contract(self):
        light = palette_for(ThemeMode.LIGHT).colors
        dark = palette_for(ThemeMode.DARK).colors
        self.assertEqual(set(light), set(dark))
        for token, value in light.items():
            self.assertTrue(value, f"令牌 {token} 在浅色主题里为空")
        for token, value in dark.items():
            self.assertTrue(value, f"令牌 {token} 在深色主题里为空")

    def test_stylesheet_template_has_no_hardcoded_colors(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        qss = (styles_dir / "theme.qss").read_text(encoding="utf-8")
        # 模板里所有颜色都必须写成 @token@，不允许残留十六进制色值
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}", qss))

        asset_tokens = {
            name: f"/assets/{name}.svg"
            for name in ("check_mark", "icon_combo_arrow", "icon_arrow_up",
                         "icon_arrow_down")
        }
        tokens = set(re.findall(r"@([A-Za-z0-9_]+)@" , qss))
        known_metrics = {"font_family", "font_size"}
        for mode in (ThemeMode.LIGHT, ThemeMode.DARK):
            palette = palette_for(mode)
            leftover = tokens - set(palette.colors) - known_metrics \
                - set(asset_tokens) - set(METRICS)
            self.assertFalse(leftover, f"{mode} 主题缺少令牌: {leftover}")
            resolved = resolve_stylesheet(qss, palette, extra=asset_tokens,
                                          strict=True)
            self.assertNotIn("@", resolved)

    def test_combo_popup_and_menus_use_rounded_theme_styles(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        qss = (styles_dir / "theme.qss").read_text(encoding="utf-8")
        self.assertIn("QComboBox QAbstractItemView {\n"
                      "    background-color: @base@;\n"
                      "    border: none;",
                      qss)
        self.assertIn("QMenu {\n"
                      "    background-color: @base@;\n"
                      "    border: 1px solid @border@;\n"
                      "    border-radius: 8px;",
                      qss)

    def test_settings_navigation_selection_and_hover_styles(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        qss = (styles_dir / "theme.qss").read_text(encoding="utf-8")

        for state, declarations in (
                ("selected", ("background-color: @selection@;",
                              "color: @selection_text@;")),
                ("hover", ("background-color: @alternate_hover@;",)),
                ("selected:hover", ("background-color: @selection@;",
                                    "color: @accent_hover@;"))):
            with self.subTest(state=state):
                item_style = re.search(
                    rf"QListWidget#settings_nav::item:{state}\s*\{{([^}}]*)\}}",
                    qss)
                self.assertIsNotNone(item_style)
                for declaration in declarations:
                    self.assertIn(declaration, item_style.group(1))
                self.assertRegex(item_style.group(1),
                                 r"\bborder-radius:\s*4px;")

    def test_accent_palettes_resolve_stylesheet_colors(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        qss = (styles_dir / "theme.qss").read_text(encoding="utf-8")
        asset_tokens = {
            name: f"/assets/{name}.svg"
            for name in ("check_mark", "icon_combo_arrow", "icon_arrow_up",
                         "icon_arrow_down")
        }
        for mode in (ThemeMode.LIGHT, ThemeMode.DARK):
            for color in tuple(ThemeColor)[1:]:
                with self.subTest(mode=mode, color=color):
                    palette = palette_for(mode, color)
                    resolved = resolve_stylesheet(qss, palette,
                                                  extra=asset_tokens,
                                                  strict=True)
                    self.assertIn(palette.colors["accent"], resolved)
                    self.assertNotIn("#007acc", resolved)
                    self.assertIn(
                        "background-color: "
                        f"{palette.colors['primary_button']}", resolved)



    def test_gui_uses_current_palette_helper_instead_of_duplicating_lookup(self):
        gui_dir = Path(__file__).resolve().parents[1] / "src" / "gui"
        offenders = []
        for py in gui_dir.rglob("*.py"):
            text = py.read_text(encoding="utf-8", errors="ignore")
            if "palette_for(theme_manager.current_theme" in text:
                offenders.append(str(py.relative_to(gui_dir)))
        self.assertEqual(offenders, [],
                         "这些文件还在重复拼 palette_for(current_theme...)，"
                         "请改用 theme_palette.current_colors()")

    def test_single_stylesheet_template_is_the_only_global_theme_source(self):
        styles_dir = Path(__file__).resolve().parents[1] / "src" / "gui" / "styles"
        self.assertTrue((styles_dir / "theme.qss").exists())
        self.assertEqual(sorted(p.name for p in styles_dir.glob("*.qss")),
                         ["theme.qss"])


if __name__ == "__main__":
    unittest.main()
