"""回归测试: 悬浮窗任务环下方只显示已完成模块整数计数。"""

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.gui.sticky.tasks_view import TaskWidget  # noqa: E402
from src.models.enums import TaskStatus  # noqa: E402


def _make_task(status=TaskStatus.RUNNING, modules_done=0.0,
               modules_total=0, folders_done=0, folders_total=0):
    return SimpleNamespace(
        config=SimpleNamespace(task_name="t1", group_id="g1"),
        status=status,
        current_run_total_modules=modules_total,
        current_run_modules_done=modules_done,
        total_folders=folders_total,
        processed_folders=folders_done,
        start_time=None,
        end_time=None,
        countdown_remaining=0,
    )


class ModuleCountTextTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _widget(self, task):
        widget = TaskWidget(task, is_dark=True)
        self.addCleanup(widget.deleteLater)
        return widget

    def test_fractional_modules_done_floored(self):
        task = _make_task(modules_done=3.22, modules_total=54)
        self.assertEqual(self._widget(task)._get_mid_text(), "3/54")

    def test_near_next_module_still_floored(self):
        task = _make_task(modules_done=3.9, modules_total=54)
        self.assertEqual(self._widget(task)._get_mid_text(), "3/54")

    def test_modules_done_capped_at_total(self):
        task = _make_task(modules_done=54.6, modules_total=54)
        self.assertEqual(self._widget(task)._get_mid_text(), "54/54")

    def test_folder_fallback_is_integer(self):
        task = _make_task(folders_done=12, folders_total=40)
        self.assertEqual(self._widget(task)._get_mid_text(), "12/40")

    def test_progress_uses_module_basis_when_module_progress_is_zero(self):
        task = _make_task(modules_done=0, modules_total=10,
                          folders_done=2, folders_total=5)
        self.assertEqual(self._widget(task)._get_progress(), 0.0)

    def test_completed_status_text_not_count(self):
        task = _make_task(status=TaskStatus.COMPLETED)
        widget = self._widget(task)
        self.assertEqual(widget._get_mid_text(), widget.tr("已完成"))


if __name__ == "__main__":
    unittest.main()
