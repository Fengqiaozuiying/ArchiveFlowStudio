"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication

from src.gui.content.settings_tab import SettingsTab
from src.gui.content.modules_tab import ModuleDefaultsPage
from src.models.settings import GlobalSettings, ThemeColor, ThemeMode
from src.utils.theme_palette import palette_for
from src.utils.translator import get_current_language, set_language


class SettingsLanguageSwitchTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dark_hint_is_dim_and_top_aligned(self):
        settings_tab = SettingsTab()
        theme_manager = SimpleNamespace(current_theme=ThemeMode.DARK,
                                        current_theme_color=ThemeColor.CORAL)

        try:
            with patch("src.gui.content.settings_tab.get_theme_manager",
                       return_value=theme_manager):
                settings_tab._update_hint_style()

            colors = palette_for(ThemeMode.DARK, ThemeColor.CORAL).colors
            self.assertIn(f"background-color: {colors['surface']};",
                          settings_tab.hint_group.styleSheet())
            self.assertNotEqual(colors["surface"], colors["selection_soft"])
            self.assertTrue(settings_tab.hint_label.alignment() & Qt.AlignTop)
        finally:
            settings_tab.close()

    def test_injected_settings_snapshot_skips_file_reload(self):
        settings = GlobalSettings(max_parallel_tasks=7)

        with patch(
                "src.gui.content.settings_tab.get_config_path",
                side_effect=AssertionError("settings should not be reloaded")):
            settings_tab = SettingsTab(global_settings=settings)

        try:
            self.assertIs(settings_tab.settings, settings)
            self.assertEqual(settings_tab.max_parallel_spin.value(), 7)
        finally:
            settings_tab.close()

    def test_scan_serialization_setting_is_loaded_and_defaults_enabled(self):
        settings = GlobalSettings(serialize_task_scans=False)
        settings_tab = SettingsTab(global_settings=settings)
        self.addCleanup(settings_tab.close)
        self.assertFalse(settings_tab.serialize_task_scans_check.isChecked())

        default_tab = SettingsTab(global_settings=GlobalSettings())
        self.addCleanup(default_tab.close)
        self.assertTrue(default_tab.serialize_task_scans_check.isChecked())

    def test_log_directory_input_aligns_and_is_taller_with_spaced_buttons(self):
        settings_tab = SettingsTab(global_settings=GlobalSettings())
        settings_tab.resize(1180, 750)
        settings_tab.show()
        self.app.processEvents()
        self.addCleanup(settings_tab.close)

        self.assertEqual(settings_tab.log_dir_edit.x(),
                         settings_tab.max_log_lines_spin.x())
        self.assertGreater(settings_tab.log_dir_edit.height(),
                           settings_tab.max_log_lines_spin.height())
        self.assertGreaterEqual(
            settings_tab.log_dir_browse_btn.x() -
            settings_tab.log_dir_edit.geometry().right(), 8)
        self.assertGreaterEqual(
            settings_tab.log_dir_clear_btn.x() -
            settings_tab.log_dir_browse_btn.geometry().right(), 8)

    def test_saving_language_retranslates_settings_tab_and_hints(self):
        original_language = get_current_language()
        self.assertTrue(set_language("zh_cn"))
        settings_tab = SettingsTab()

        try:
            settings_tab.lang_combo.setCurrentIndex(0)
            settings_tab.lang_combo.setCurrentIndex(1)
            self.assertEqual(get_current_language(), "zh_cn")

            self.assertTrue(set_language("en_us"))
            self.app.processEvents()

            self.assertEqual(get_current_language(), "en_us")
            self.assertEqual(settings_tab.max_parallel_label.text(),
                             "Max concurrent tasks:")
            self.assertEqual(settings_tab.sidebar_logo_check.text(),
                             "Show GIF logo in sidebar")
            self.assertEqual(settings_tab.serialize_task_scans_check.text(),
                             "Serialize task folder scans")
            self.assertEqual(settings_tab.overview_sort_label.text(),
                             "Overview task sorting:")
            self.assertEqual(settings_tab.overview_sort_combo.currentText(),
                             "By Task Name")
            self.app.sendEvent(settings_tab.serialize_task_scans_check,
                               QEvent(QEvent.Enter))
            self.assertIn("one at a time",
                          settings_tab.hint_label.text())
            self.app.sendEvent(settings_tab.lang_combo, QEvent(QEvent.Enter))
            self.assertEqual(settings_tab.hint_label.text(),
                             "Choose an interface language, then click Save "
                             "Settings to apply it.")
        finally:
            set_language(original_language)
            settings_tab.close()

    def test_module_defaults_retranslates_static_and_module_text(self):
        original_language = get_current_language()
        set_language("zh_cn")
        page = ModuleDefaultsPage(None)

        try:
            self.assertEqual(page._page_header.title_label.text(),
                             "模块默认配置")
            self.assertEqual(
                page._translate_module_text("测试模块 (Template)"),
                "测试模块 (Template)")

            self.assertTrue(set_language("en_us"))
            self.app.processEvents()

            self.assertEqual(page._page_header.title_label.text(),
                             "Module Default Config")
            self.assertEqual(page._save_btn.text().strip(),
                             "Save Default Config")
            self.assertEqual(
                page._translate_module_text("测试模块 (Template)"),
                "Test Module (Template)")
            self.assertEqual(page._translate_module_text("推送间隔(S)"),
                             "Tick Interval (s)")
        finally:
            set_language(original_language)
            page.close()


if __name__ == "__main__":
    unittest.main()
