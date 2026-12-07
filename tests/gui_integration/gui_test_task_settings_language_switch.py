"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QTableWidget

from src.gui.content.task_settings_tab import TaskSettingsTab
from src.models.settings import ThemeMode
from src.models.task import TaskConfig, TaskInfo
from src.utils.translator import get_current_language, set_language


class TaskSettingsLanguageSwitchTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_language_change_retranslates_general_start_end_and_hints(self):
        original_language = get_current_language()
        self.assertTrue(set_language("zh_cn"))

        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        controller.get_task.return_value = TaskInfo(
            task_id="test",
            config=TaskConfig(),
            machine_name="Test machine",
        )
        settings_tab = TaskSettingsTab("test", controller)
        settings_tab.show()
        self.app.processEvents()
        tables = settings_tab.findChildren(
            QTableWidget, "precondition_table")
        self.assertTrue(tables)
        prerequisite_table = tables[-1]

        try:
            self.assertTrue(set_language("en_us"))
            self.app.processEvents()

            self.assertEqual(settings_tab.machine_name_label.text(), "Name:")
            self.assertEqual(settings_tab.max_runtime_label.text(),
                             "Runtime limit (s):")
            self.assertEqual(settings_tab.schedule_label.text(),
                             "Loop interval:")
            self.assertEqual(settings_tab.source_dir_label.text(),
                             "Source folder path *:")
            self.assertEqual(settings_tab.list_depth_hint_label.text(),
                             "(Max depth for recursive subdirectory scan)")
            self.assertEqual(settings_tab.max_scan_folders_spin.value(), 50)
            self.assertEqual(settings_tab.max_scan_folders_label.text(),
                             "Scan count limit:")
            self.assertEqual(
                settings_tab.max_scan_folders_hint_label.text(),
                "(Stop scanning when the limit is exceeded)",
            )
            self.assertEqual(
                settings_tab.exclude_empty_folders_check.text(),
                "Exclude empty folders while scanning",
            )
            self.assertEqual(
                settings_tab.scan_blacklist_label.text(),
                "Scan blacklist",
            )
            self.assertFalse(
                settings_tab.exclude_empty_folders_check.isChecked())
            self.assertEqual(settings_tab.cleanup_depth_label.text(),
                             "Cleanup depth:")
            self.assertEqual(settings_tab.cleanup_blacklist_label.text(),
                             "Cleanup blacklist")
            self.assertEqual(settings_tab.log_save_path_label.text(),
                             "Save path:")
            self.assertEqual(
                settings_tab.process_hint_label.text(),
                "Registered process modules below. Each can be enabled and "
                "configured independently.",
            )
            self.assertEqual(
                prerequisite_table.horizontalHeaderItem(0).text(),
                "Module prerequisites:")
            self.assertEqual(
                prerequisite_table.horizontalHeaderItem(1).text(),
                "All matching files processed")

            prerequisite_names = [
                prerequisite_table.item(row, 0).text()
                for row in range(prerequisite_table.rowCount())
            ]
            self.assertIn("Test Module (Template)", prerequisite_names)

            self.app.sendEvent(settings_tab.cleanup_depth_label,
                               QEvent(QEvent.Enter))
            self.assertEqual(
                settings_tab.hint_label.text(),
                "Maximum upward recursion depth for empty folder cleanup. "
                "Must be less than or equal to the file index depth. "
                "Range: 1 ~ 10.",
            )

            self.assertTrue(set_language("zh_cn"))
            self.app.processEvents()
            self.assertEqual(
                prerequisite_table.horizontalHeaderItem(0).text(),
                "模块执行前置条件是以下模块 ->")
            self.assertEqual(
                prerequisite_table.horizontalHeaderItem(1).text(),
                "全部匹配文件已处理")
            self.assertIn(
                "测试模块 (Template)",
                [prerequisite_table.item(row, 0).text()
                 for row in range(prerequisite_table.rowCount())])
        finally:
            set_language(original_language)
            settings_tab.close()

    def test_scan_blacklist_loads_and_collects_comma_separated_names(self):
        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        config = TaskConfig(scan_blacklist=["cache", ".git"])
        controller.get_task.return_value = TaskInfo(
            task_id="test",
            config=config,
            machine_name="Test machine",
        )
        settings_tab = TaskSettingsTab("test", controller)
        try:
            self.assertEqual(settings_tab.scan_blacklist_edit.text(),
                             "cache, .git")
            settings_tab.scan_blacklist_edit.setText(" cache, .git , , ")

            settings_tab._collect_settings(config)

            self.assertEqual(config.scan_blacklist, ["cache", ".git"])
        finally:
            settings_tab.close()

    def test_hint_background_matches_global_settings_theme_colors(self):
        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        controller.get_task.return_value = TaskInfo(
            task_id="test",
            config=TaskConfig(),
            machine_name="Test machine",
        )
        settings_tab = TaskSettingsTab("test", controller)
        colors = {
            "accent": "#ff0000",
            "surface": "#222222",
            "selection_soft": "#555555",
        }

        try:
            for theme, expected_background in (
                    (ThemeMode.DARK, colors["surface"]),
                    (ThemeMode.LIGHT, colors["selection_soft"])):
                with patch(
                        "src.gui.content.task_settings_tab.get_theme_manager",
                        return_value=SimpleNamespace(current_theme=theme)), \
                        patch(
                            "src.gui.content.task_settings_tab.current_colors",
                            return_value=colors):
                    settings_tab._update_hint_style()

                self.assertIn(
                    f"background-color: {expected_background};",
                    settings_tab.hint_group.styleSheet(),
                )
        finally:
            settings_tab.close()

    def test_general_and_start_controls_stay_close_to_their_labels(self):
        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        controller.get_task.return_value = TaskInfo(
            task_id="test",
            config=TaskConfig(),
            machine_name="Test machine",
        )
        settings_tab = TaskSettingsTab("test", controller)
        settings_tab.resize(1080, 700)
        settings_tab.show()
        self.app.processEvents()
        try:
            self.assertEqual(settings_tab.scan_blacklist_label.text(),
                             "扫描黑名单:")
            for label, control in (
                    (settings_tab.max_runtime_label,
                     settings_tab.max_runtime_spin),
                    (settings_tab.source_dir_label,
                     settings_tab.source_dir_edit)):
                gap = control.x() - label.x() - label.width()
                self.assertLessEqual(gap, 20)
            self.assertEqual(
                settings_tab.machine_name_edit.maximumWidth(),
                settings_tab.schedule_spin.minimumWidth() * 3 // 2)
        finally:
            settings_tab.close()

    def test_hint_text_moves_up_and_keeps_single_and_double_line_alignment(self):
        controller = Mock()
        controller.get_machine_names.return_value = []
        controller.get_machine_templates.return_value = []
        controller.get_task.return_value = TaskInfo(
            task_id="test",
            config=TaskConfig(),
            machine_name="Test machine",
        )
        settings_tab = TaskSettingsTab("test", controller)
        settings_tab.resize(1060, 740)
        settings_tab.show()
        self.app.processEvents()
        label = settings_tab.hint_label
        configured_top_margin = label.contentsMargins().top()
        two_line_text = (
            "Hint This is a longer message that should wrap onto exactly "
            "two lines in the hint area. It keeps first line alignment stable."
        )

        def glyph_rows():
            image = label.grab().toImage()
            return [
                y for y in range(image.height())
                if any(
                    (lambda pixel: pixel.alpha() > 0 and
                     pixel.red() < 210 and pixel.green() < 220 and
                     pixel.blue() < 220)(image.pixelColor(x, y))
                    for x in range(image.width())
                )
            ]

        try:
            self.assertEqual(configured_top_margin, -4)
            label.setContentsMargins(0, 0, 0, 0)
            label.setText("Hint")
            self.app.processEvents()
            baseline_single_top = min(glyph_rows())
            label.setText(two_line_text)
            self.app.processEvents()
            baseline_two_line_rows = glyph_rows()
            baseline_two_line_top = min(baseline_two_line_rows)
            baseline_bands = 1 + sum(
                current > previous + 1
                for previous, current in zip(
                    baseline_two_line_rows, baseline_two_line_rows[1:])
            )
            self.assertEqual(baseline_single_top, baseline_two_line_top)
            self.assertEqual(baseline_bands, 2)

            label.setContentsMargins(0, configured_top_margin, 0, 0)
            label.setText("Hint")
            self.app.processEvents()
            shifted_single_top = min(glyph_rows())
            label.setText(two_line_text)
            self.app.processEvents()
            shifted_two_line_rows = glyph_rows()

            self.assertEqual(shifted_single_top,
                             min(shifted_two_line_rows))
            self.assertEqual(shifted_single_top, baseline_single_top - 4)
            self.assertGreaterEqual(shifted_single_top, 0)
            self.assertLess(max(shifted_two_line_rows), label.height())
            self.assertEqual(label.contentsMargins().top(),
                             configured_top_margin)
        finally:
            settings_tab.close()


if __name__ == "__main__":
    unittest.main()
