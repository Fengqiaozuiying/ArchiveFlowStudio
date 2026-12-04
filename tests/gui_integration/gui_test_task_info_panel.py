"""GUI integration tests for the task information panel."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.gui.content.task_info_panel import TaskInfoPanel
from src.gui.sidebar.task_action_bar import TaskActionButton
from src.gui.sidebar.task_list_item import TaskListItem
from src.models.enums import TaskStatus
from src.models.settings import ThemeColor, ThemeMode
from src.models.task import TaskConfig, TaskInfo
from src.utils.constants import (STATUS_BLINK_DIM_OPACITY,
                                 STATUS_BLINK_INTERVAL_MS)
from src.utils.theme_palette import palette_for


class TaskInfoPanelTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_machine_name_is_fully_displayed_below_task_name(self):
        machine_name = "机器名称完整显示测试示例"
        task = TaskInfo(
            task_id="task",
            config=TaskConfig(task_name="Task", directory="C:\\Data"),
            machine_name=machine_name,
        )
        controller = SimpleNamespace(get_task=Mock(return_value=task))
        theme_manager = SimpleNamespace(
            current_theme=ThemeMode.DARK,
            current_theme_color=ThemeColor.NONE,
        )

        with patch("src.gui.theme.get_theme_manager",
                   return_value=theme_manager), patch.object(
                       TaskInfoPanel, "_set_btn_icon"):
            panel = TaskInfoPanel("task", controller)
            try:
                self.assertEqual(panel.machine_label.text(), machine_name)
                self.assertTrue(panel.machine_label.wordWrap())
                self.assertLessEqual(
                    panel.machine_label.fontMetrics().horizontalAdvance(
                        machine_name),
                    panel.machine_label.parentWidget().width())
            finally:
                panel.timer.stop()
                panel.close()

    def test_completed_run_button_keeps_theme_accent(self):
        task = TaskInfo(
            task_id="task",
            config=TaskConfig(task_name="Task"),
            status=TaskStatus.COMPLETED,
        )
        controller = SimpleNamespace(get_task=Mock(return_value=task))
        theme_manager = SimpleNamespace(
            current_theme=ThemeMode.DARK,
            current_theme_color=ThemeColor.CORAL,
        )
        expected_color = palette_for(
            ThemeMode.DARK, ThemeColor.CORAL).colors["status_success"]

        with patch("src.gui.theme.get_theme_manager",
                   return_value=theme_manager), patch.object(
                       TaskInfoPanel, "_set_btn_icon"):
            panel = TaskInfoPanel("task", controller)
            try:
                self.assertIn(
                    f"background-color: {expected_color}",
                    panel.control_btn.styleSheet(),
                )
            finally:
                panel.timer.stop()
                panel.close()

    def test_pausing_indicators_share_blink_timing_and_color(self):
        task = TaskInfo(
            task_id="task",
            config=TaskConfig(task_name="Task"),
            status=TaskStatus.PAUSING,
        )
        controller = SimpleNamespace(get_task=Mock(return_value=task))
        theme_manager = SimpleNamespace(
            current_theme=ThemeMode.DARK,
            current_theme_color=ThemeColor.NONE,
        )
        palette = palette_for(ThemeMode.DARK)

        with patch("src.gui.theme.get_theme_manager",
                   return_value=theme_manager), patch.object(
                       TaskInfoPanel, "_set_btn_icon"):
            panel = TaskInfoPanel("task", controller)
            action_button = TaskActionButton("run_once", "run")
            action_button.start_blink()
            task_item = TaskListItem(status=TaskStatus.PAUSING.value)
            try:
                self.assertEqual(TaskStatus.PAUSING.dot_color(),
                                 palette.colors["status_pausing"])
                self.assertIn(
                    f"background-color: {palette.colors['status_pausing']}",
                    panel.control_btn.styleSheet(),
                )
                self.assertEqual(panel._blink_timer.interval(),
                                 STATUS_BLINK_INTERVAL_MS)
                self.assertEqual(action_button._blink_timer.interval(),
                                 STATUS_BLINK_INTERVAL_MS)
                self.assertEqual(task_item._blink_timer.interval(),
                                 STATUS_BLINK_INTERVAL_MS)
                self.assertEqual(task_item._icon_blink_timer.interval(),
                                 STATUS_BLINK_INTERVAL_MS)

                pixmap_key = task_item.icon_label.pixmap().cacheKey()
                task_item._toggle_blink_icon()
                self.assertEqual(task_item.icon_label.pixmap().cacheKey(),
                                 pixmap_key)
                self.assertEqual(task_item._icon_blink_effect.opacity(),
                                 STATUS_BLINK_DIM_OPACITY)
            finally:
                panel.timer.stop()
                action_button.stop_blink()
                task_item._blink_timer.stop()
                task_item._icon_blink_timer.stop()
                panel.close()
                action_button.close()
                task_item.close()


if __name__ == "__main__":
    unittest.main()
