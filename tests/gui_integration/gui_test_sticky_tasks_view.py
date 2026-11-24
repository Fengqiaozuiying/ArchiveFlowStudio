"""GUI integration tests for the sticky window task panel."""

import os
import time
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Signal
from PySide6.QtWidgets import QApplication

from src.gui.sticky.tasks_view import TasksView, TaskWidget
from src.models.enums import TaskStatus


class _TaskControllerStub(QObject):
    task_added = Signal(str)
    task_removed = Signal(str)
    task_settings_updated = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_progress_updated = Signal(str, int, int)
    task_module_progress = Signal(str, int, int)
    countdown_tick = Signal(str, int)
    groups_changed = Signal()
    group_renamed = Signal(str)
    group_collapsed_changed = Signal()

    def __init__(self):
        super().__init__()
        self.tasks = {}
        self.groups = {}

    def get_all_tasks(self):
        return self.tasks

    def get_all_groups(self):
        return self.groups


def _make_task(name: str = "t1", status: TaskStatus = TaskStatus.IDLE):
    config = SimpleNamespace(task_name=name, group_id="g1")
    return SimpleNamespace(
        config=config,
        status=status,
        current_run_total_modules=0,
        current_run_modules_done=0,
        total_folders=0,
        processed_folders=0,
        start_time=None,
        end_time=None,
        countdown_remaining=0,
    )


class StickyTasksViewTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.controller = _TaskControllerStub()
        self.view = TasksView(self.controller)
        self.view.set_linger_seconds(3)
        self.addCleanup(self.view.deleteLater)

    def _visible_ids(self):
        return set(self.view._get_visible_tasks().keys())

    def _refresh_and_widget_names(self):
        """刷新面板后返回悬浮窗中实际渲染的任务名集合(分组页会重复同一任务)。"""
        self.view._refresh()
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        return {
            widget._task.config.task_name
            for widget in self.view.findChildren(TaskWidget)
        }

    def _run_linger_out(self):
        """把保留计时拨到已过期, 再触发一次每秒检查。"""
        now = time.monotonic()
        for tid in list(self.view._finished_since):
            self.view._finished_since[tid] = (
                now - self.view._linger_seconds - 1)
        self.view._check_linger()

    def test_task_visible_while_finished_then_hidden_after_linger(self):
        task = _make_task(status=TaskStatus.COMPLETED)
        self.controller.tasks = {"t1": task}

        self.controller.task_status_changed.emit("t1",
                                                 TaskStatus.COMPLETED)
        self.assertIn("t1", self._visible_ids())
        self.assertEqual(self._refresh_and_widget_names(), {"t1"})

        self._run_linger_out()
        self.assertNotIn("t1", self._visible_ids())
        self.assertEqual(self._refresh_and_widget_names(), set())

    def test_rerun_after_finish_shows_task_immediately(self):
        task = _make_task(status=TaskStatus.COMPLETED)
        self.controller.tasks = {"t1": task}

        self.controller.task_status_changed.emit("t1",
                                                 TaskStatus.COMPLETED)
        self.view._check_linger()
        self.view._check_linger()

        task.status = TaskStatus.RUNNING
        self.controller.task_status_changed.emit("t1", TaskStatus.RUNNING)

        self.assertIn("t1", self._visible_ids())
        self.assertEqual(self._refresh_and_widget_names(), {"t1"})

    def test_start_loop_after_force_stop_shows_task_immediately(self):
        task = _make_task(status=TaskStatus.INTERRUPTED)
        self.controller.tasks = {"t1": task}

        self.controller.task_status_changed.emit("t1", TaskStatus.INTERRUPTED)
        self.view._check_linger()

        task.status = TaskStatus.COUNTDOWN
        task.countdown_remaining = 600
        self.controller.task_status_changed.emit("t1", TaskStatus.COUNTDOWN)

        self.assertIn("t1", self._visible_ids())
        self.assertEqual(self._refresh_and_widget_names(), {"t1"})

    def test_queued_after_finish_shows_task_immediately(self):
        task = _make_task(status=TaskStatus.COMPLETED)
        self.controller.tasks = {"t1": task}

        self.controller.task_status_changed.emit("t1",
                                                 TaskStatus.COMPLETED)
        self.view._check_linger()

        task.status = TaskStatus.QUEUED
        self.controller.task_status_changed.emit("t1", TaskStatus.QUEUED)

        self.assertIn("t1", self._visible_ids())

    def test_removed_task_drops_linger_state(self):
        task = _make_task(status=TaskStatus.COMPLETED)
        self.controller.tasks = {"t1": task}

        self.controller.task_status_changed.emit("t1",
                                                 TaskStatus.COMPLETED)
        self.view._check_linger()

        self.controller.tasks = {}
        self.controller.task_removed.emit("t1")

        self.assertNotIn("t1", self.view._finished_since)
        self.assertEqual(self._visible_ids(), set())


if __name__ == "__main__":
    unittest.main()
