"""GUI integration tests for the sticky window task panel."""

import os
import time
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Signal
from PySide6.QtWidgets import QApplication, QPushButton

from src.gui.sticky.tasks_view import TasksView, TaskWidget
from src.models.enums import TaskStatus
from src.utils.theme_palette import set_runtime_accent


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
        self.addCleanup(set_runtime_accent, None)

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

    def _sticky_tab_buttons(self):
        return [
            btn for btn in self.view.findChildren(QPushButton)
            if btn.objectName() == "sticky_tab"
        ]

    def test_repeated_refresh_keeps_single_tab_row(self):
        self.controller.tasks = {}

        for _ in range(3):
            self.view._refresh()

        self.assertEqual([b.text() for b in self._sticky_tab_buttons()],
                         ["全部"])

    def test_theme_change_keeps_group_tabs_without_duplicates(self):
        self.controller.groups = {"g1": SimpleNamespace(name="组一")}
        self.controller.tasks = {"t1": _make_task(status=TaskStatus.RUNNING)}
        self.view._refresh()

        self.view._on_theme_changed(SimpleNamespace(is_dark=False))

        self.assertEqual([b.text() for b in self._sticky_tab_buttons()],
                         ["全部", "组一"])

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

    def test_group_loop_status_changes_coalesce_panel_refresh(self):
        self.controller.tasks = {
            f"t{index}": _make_task(
                name=f"t{index}", status=TaskStatus.COUNTDOWN)
            for index in range(3)
        }
        refreshes = []
        self.view._refresh_timer.timeout.connect(
            lambda: refreshes.append(True))

        for task_id, task in self.controller.tasks.items():
            self.controller.task_status_changed.emit(task_id, task.status)

        self.assertTrue(self.view._refresh_timer.isActive())

        self.app.processEvents()

        self.assertFalse(self.view._refresh_timer.isActive())
        self.assertEqual(len(refreshes), 1)
        self.assertEqual(
            self._refresh_and_widget_names(),
            {"t0", "t1", "t2"},
        )

        for task_id, task in self.controller.tasks.items():
            task.status = TaskStatus.IDLE
            self.controller.task_status_changed.emit(task_id, task.status)

        self.app.processEvents()

        self.assertEqual(len(refreshes), 2)
        self.assertEqual(self._refresh_and_widget_names(), set())

    def test_status_change_updates_existing_task_widgets_without_rebuilding(self):
        task = _make_task(status=TaskStatus.COUNTDOWN)
        task.countdown_remaining = 600
        self.controller.tasks = {"t1": task}
        self.view._refresh()
        self.app.processEvents()

        before = {
            id(widget)
            for widget in self.view.findChildren(TaskWidget)
            if widget._task is task
        }
        self.assertTrue(before)

        task.status = TaskStatus.PENDING
        self.controller.task_status_changed.emit("t1", TaskStatus.PENDING)
        self.app.processEvents()

        after = {
            id(widget)
            for widget in self.view.findChildren(TaskWidget)
            if widget._task is task
        }
        self.assertEqual(after, before)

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

    def test_tab_styles_follow_theme_accent(self):
        set_runtime_accent("#e56b6f")
        self.view._add_tab_row(["全部", "G1"])
        self.view._current_tab = 0

        self.view._is_dark = False
        self.view._apply_tab_styles()
        light = self.view._tab_buttons[0].styleSheet()
        self.assertIn("rgba(229, 107, 111, 0.15)", light)
        self.assertIn("color: #e56b6f", light)

        self.view._is_dark = True
        self.view._apply_tab_styles()
        dark = self.view._tab_buttons[0].styleSheet()
        self.assertIn("rgba(229, 107, 111, 0.25)", dark)


if __name__ == "__main__":
    unittest.main()
