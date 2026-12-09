import sys
from pathlib import Path

# Add project root to the Python path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import QApplication

from src.gui.main_window import MainWindow
from src.models.enums import TaskStatus
from src.models.task import TaskConfig, TaskInfo


class MainWindowShortcutsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_file = Path(self.temp_dir.name) / "config" / "settings.json"
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.config_file.write_text("{}", encoding="utf-8")

        self.main_win = MainWindow(str(self.config_file))
        self.controller = self.main_win.task_controller

    def tearDown(self):
        try:
            self.main_win.close()
        except Exception:
            pass
        self.temp_dir.cleanup()

    def test_shortcuts_registered_and_configured(self):
        """测试快捷键对象注册及默认键位映射正确且无冲突"""
        self.assertIsNotNone(self.main_win._shortcut_toggle_sticky)
        self.assertIsNotNone(self.main_win._shortcut_run_selected)
        self.assertIsNotNone(self.main_win._shortcut_pause_all)

        sequences = self.main_win._shortcut_sequences
        self.assertEqual(sequences["toggle_sticky"].toString(), "Ctrl+Shift+A")
        self.assertEqual(sequences["run_selected"].toString(), "Ctrl+Shift+R")
        self.assertEqual(sequences["pause_all"].toString(), "Ctrl+Shift+Q")

    def test_shortcut_toggle_sticky_action(self):
        """测试 Ctrl+Shift+A 触发悬浮窗切换"""
        with patch.object(self.main_win, "_toggle_sticky_window") as mock_toggle:
            self.main_win._on_shortcut_toggle_sticky()
            mock_toggle.assert_called_once()
            self.assertIn("悬浮监控窗", self.main_win.status_bar.status_label.text())

    def test_shortcut_run_selected_task(self):
        """测试 Ctrl+Shift+R 触发当前选中任务运行"""
        config = TaskConfig(task_id="t_sc1", task_name="ShortCut Task", directory=self.temp_dir.name)
        self.controller.tasks["t_sc1"] = TaskInfo(task_id="t_sc1", config=config)

        # 选中任务
        self.main_win.sidebar._selected_kind = "task"
        self.main_win.sidebar._selected_id = "t_sc1"

        with patch.object(self.controller, "start_task", return_value=True) as mock_start:
            self.main_win._on_shortcut_run_selected()
            mock_start.assert_called_once_with("t_sc1")
            self.assertIn("ShortCut Task", self.main_win.status_bar.status_label.text())

    def test_shortcut_run_selected_group(self):
        """测试 Ctrl+Shift+R 触发当前选中分组内任务批量运行"""
        config1 = TaskConfig(task_id="t1", task_name="Task 1", directory=self.temp_dir.name)
        config2 = TaskConfig(task_id="t2", task_name="Task 2", directory=self.temp_dir.name)
        self.controller.tasks["t1"] = TaskInfo(task_id="t1", config=config1)
        self.controller.tasks["t2"] = TaskInfo(task_id="t2", config=config2)

        self.main_win.sidebar._selected_kind = "group"
        self.main_win.sidebar._selected_id = "group_sc"

        with patch.object(self.controller, "get_task_order_in_group", return_value=["t1", "t2"]), \
             patch.object(self.controller, "start_task", return_value=True) as mock_start:
            self.main_win._on_shortcut_run_selected()
            self.assertEqual(mock_start.call_count, 2)
            self.assertIn("已运行分组", self.main_win.status_bar.status_label.text())

    def test_shortcut_pause_all(self):
        """测试 Ctrl+Shift+Q 触发一键暂停所有运行中的任务"""
        config = TaskConfig(task_id="t_run", task_name="Running Task", directory=self.temp_dir.name)
        task_info = TaskInfo(task_id="t_run", config=config, status=TaskStatus.RUNNING)
        self.controller.tasks["t_run"] = task_info

        with patch.object(self.controller, "request_pause", return_value=True) as mock_pause:
            self.main_win._on_shortcut_pause_all()
            mock_pause.assert_called_once_with("t_run")
            self.assertIn("已暂停所有任务", self.main_win.status_bar.status_label.text())

    def test_key_press_event_simulation(self):
        """测试模拟物理 QKeyEvent 键位分发响应"""
        with patch.object(self.main_win, "_on_shortcut_pause_all") as mock_pause_all:
            event = QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Q, Qt.ControlModifier | Qt.ShiftModifier)
            self.main_win.keyPressEvent(event)
            mock_pause_all.assert_called_once()


    def test_settings_tab_shortcuts_ui_and_reset(self):
        """测试设置页面中的快捷键分组编辑、加载与恢复默认"""
        tab = self.main_win.content.settings_tab
        self.assertIsNotNone(tab.shortcuts_group)
        self.assertEqual(tab.toggle_sticky_edit.text(), "Ctrl+Shift+A")
        self.assertEqual(tab.run_selected_edit.text(), "Ctrl+Shift+R")
        self.assertEqual(tab.pause_all_edit.text(), "Ctrl+Shift+Q")

        # 修改并恢复默认
        tab.toggle_sticky_edit.setText("Ctrl+Alt+S")
        tab._reset_shortcuts()
        self.assertEqual(tab.toggle_sticky_edit.text(), "Ctrl+Shift+A")

    def test_sidebar_shortcuts_item_navigates_to_shortcuts_group(self):
        """侧栏快捷键入口应定位到全局快捷键分组。"""
        shortcut_item = next(
            item for item in self.main_win.sidebar.settings_items
            if item.property("item_id") == "shortcuts")
        self.assertEqual(shortcut_item.text_label.text(), "快捷键")

        self.main_win._current_mode = "settings"
        with patch.object(
                self.main_win.content.settings_tab, "_navigate_to") as navigate:
            self.main_win._on_sidebar_item_clicked("shortcuts")

        navigate.assert_called_once_with(5)


    def test_help_tab_content_rendering(self):
        """测试帮助文档页面渲染包含 Phase 1 新特性文档"""
        help_tab = self.main_win.content.help_tab
        html = help_tab._browser.toHtml()
        self.assertIn("快捷键", html)
        self.assertIn("Ctrl+Shift+A", html)
        self.assertIn("7z", html)
        self.assertIn("无缝切换", html)
        self.assertIn("导入冲突处理", html)


if __name__ == "__main__":
    unittest.main()





