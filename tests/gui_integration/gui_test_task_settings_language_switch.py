"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication, QTableWidget

from src.gui.content.task_settings_tab import TaskSettingsTab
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


if __name__ == "__main__":
    unittest.main()
