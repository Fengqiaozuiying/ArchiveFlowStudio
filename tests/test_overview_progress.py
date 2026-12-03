"""回归测试: 总览页任务行 tick 富文本保留与进度口径/状态色。"""

import os
import sys
import types
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtCore import Qt  # noqa: E402

from src.gui.content.overview_tab import (  # noqa: E402
    TaskStatus,
    _TaskRow,
    _looks_like_html,
    _task_progress_percent,
    status_progress_color,
)


def _make_task(modules_done=0, modules_total=0, folders_done=0,
               folders_total=0):
    return types.SimpleNamespace(
        current_run_modules_done=modules_done,
        current_run_total_modules=modules_total,
        processed_folders=folders_done,
        total_folders=folders_total,
    )


class ProgressPercentTests(unittest.TestCase):

    def test_module_ratio_first(self):
        task = _make_task(modules_done=3, modules_total=10,
                          folders_done=50, folders_total=100)
        self.assertAlmostEqual(_task_progress_percent(task), 30.0)

    def test_fallback_to_folders(self):
        task = _make_task(modules_done=0, modules_total=0,
                          folders_done=25, folders_total=100)
        self.assertAlmostEqual(_task_progress_percent(task), 25.0)

    def test_zero_module_progress_does_not_mix_folder_count(self):
        task = _make_task(modules_done=0, modules_total=10,
                          folders_done=2, folders_total=5)
        self.assertEqual(_task_progress_percent(task), 0.0)

    def test_zero_total_returns_zero(self):
        task = _make_task()
        self.assertEqual(_task_progress_percent(task), 0.0)

    def test_capped_at_100(self):
        task = _make_task(modules_done=12, modules_total=10)
        self.assertEqual(_task_progress_percent(task), 100.0)


class HtmlDetectionTests(unittest.TestCase):

    def test_span_is_html(self):
        self.assertTrue(_looks_like_html(
            "<span style='background-color:#f39c12;'>&nbsp;*5</span>"))

    def test_plain_text_with_angle_bracket_not_html(self):
        self.assertFalse(_looks_like_html("07632/18368 [15%] <00:01:54>"))

    def test_none_safe(self):
        self.assertFalse(_looks_like_html(""))


class StatusColorTests(unittest.TestCase):

    def test_none_is_gray(self):
        self.assertEqual(status_progress_color(None), "#95a5a6")

    def test_running_is_orange(self):
        self.assertEqual(
            status_progress_color(TaskStatus.RUNNING), "#f39c12")


class TaskRowRenderTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_html_tick_kept_as_rich_text(self):
        row = _TaskRow("t1")
        html_tick = ("&gt;<span style=\"background-color:#f39c12;\">"
                     "&nbsp;&nbsp;&nbsp;</span>&nbsp;07632/18368&nbsp;[15%]")
        row.update_info(
            task_name="测试任务", status=TaskStatus.RUNNING,
            progress=15, current_file="", tick_message=html_tick)
        self.assertEqual(row._sub.textFormat(), Qt.RichText)
        self.assertIn("background-color:#f39c12", row._sub.text())

    def test_plain_tick_uses_plain_text(self):
        row = _TaskRow("t2")
        row.update_info(
            task_name="测试任务", status=TaskStatus.RUNNING,
            progress=15, current_file="report.csv",
            tick_message="07632/18368 [15%] <00:01:54>")
        self.assertEqual(row._sub.textFormat(), Qt.PlainText)

    def test_progress_bar_uses_status_color(self):
        row = _TaskRow("t3")
        row.update_info(
            task_name="测试任务", status=TaskStatus.RUNNING,
            progress=18, current_file="", tick_message="")
        self.assertEqual(row._progress.value(), 18)
        self.assertIn("#f39c12", row._progress.styleSheet())


if __name__ == "__main__":
    unittest.main()
