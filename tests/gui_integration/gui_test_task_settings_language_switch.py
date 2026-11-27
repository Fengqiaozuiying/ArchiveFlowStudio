"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QApplication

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

        try:
            self.assertTrue(set_language("en_us"))
            self.app.processEvents()

            self.assertEqual(settings_tab.machine_name_label.text(), "Name:")
            self.assertEqual(settings_tab.schedule_label.text(),
                             "Loop interval:")
            self.assertEqual(settings_tab.source_dir_label.text(),
                             "Source folder path *:")
            self.assertEqual(settings_tab.list_depth_hint_label.text(),
                             "(Max depth for recursive subdirectory scan)")
            self.assertEqual(settings_tab.max_scan_folders_spin.value(), 100)
            self.assertEqual(settings_tab.max_scan_folders_label.text(),
                             "Maximum folders to scan:")
            self.assertEqual(
                settings_tab.max_scan_folders_hint_label.text(),
                "(Stop scanning when the limit is exceeded)",
            )
            self.assertEqual(settings_tab.cleanup_depth_label.text(),
                             "Cleanup depth:")
            self.assertEqual(settings_tab.log_save_path_label.text(),
                             "Save path:")
            self.assertEqual(
                settings_tab.process_hint_label.text(),
                "Registered process modules below. Each can be enabled and "
                "configured independently.",
            )

            self.app.sendEvent(settings_tab.cleanup_depth_label,
                               QEvent(QEvent.Enter))
            self.assertEqual(
                settings_tab.hint_label.text(),
                "Maximum upward recursion depth for empty folder cleanup. "
                "Must be less than or equal to the file index depth. "
                "Range: 1 ~ 10.",
            )
        finally:
            set_language(original_language)
            settings_tab.close()


if __name__ == "__main__":
    unittest.main()
