"""单次运行无缝转入循环运行及双向切换的单元与集成测试。

覆盖：
1. TaskLifecycleCoordinator 在 RUNNING/QUEUED/PAUSED 活跃状态下的 start_task_loop 与 stop_loop；
2. 运行完成时的流转逻辑（loop_enabled 为 True 时转 COUNTDOWN，为 False 时转 COMPLETED）；
3. TaskActionBar 循环按钮可用性、激活态与动态 Tooltip；
4. SidebarWidget 操作栏与右键菜单交互；
5. MainWindow 状态栏提示信息。
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.task_controller import TaskController
from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_run_reporter import TaskRunReporter
from src.controllers.task_scheduler import TaskScheduler
from src.gui.main_window import MainWindow
from src.gui.sidebar.sidebar_widget import SidebarWidget
from src.gui.sidebar.task_action_bar import TaskActionBar, TaskActionButton
from src.models.enums import TaskStatus
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig, TaskInfo


class TaskLoopTransitionCoordinatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _create_coordinator(self, temp_dir: str, tasks: dict):
        scheduler = TaskScheduler()
        reporter = TaskRunReporter(tasks)
        lifecycle = TaskLifecycleCoordinator(
            tasks=tasks,
            runners={},
            scheduler=scheduler,
            run_reporter=reporter,
            get_global_settings=lambda: GlobalSettings(
                global_schedule_time=60, max_parallel_tasks=1),
            validate_task_config=lambda _cfg: True,
            loop_state_path=Path(temp_dir) / "_loop_state.json",
        )
        return lifecycle, scheduler

    def test_start_task_loop_while_running(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.RUNNING
            task.loop_enabled = False
            tasks = {"t1": task}
            lifecycle, _ = self._create_coordinator(temp_dir, tasks)

            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda tid, s: status_changes.append((tid, s)))

            try:
                ok = lifecycle.start_task_loop("t1")
                self.assertTrue(ok)
                self.assertTrue(task.loop_enabled)
                # 仍在 RUNNING 状态，不应立刻跳转到 COUNTDOWN
                self.assertEqual(task.status, TaskStatus.RUNNING)
                # 发射了状态刷新信号供 UI 更新
                self.assertEqual(status_changes, [("t1", TaskStatus.RUNNING)])
                # 循环状态已持久化 (key 为 task_name)
                self.assertEqual(lifecycle.load_loop_state(), {"Task 1": {"enabled": True}})
            finally:
                lifecycle.cleanup()

    def test_stop_loop_while_running_does_not_abort_runner(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.RUNNING
            task.loop_enabled = True
            tasks = {"t1": task}
            lifecycle, _ = self._create_coordinator(temp_dir, tasks)

            mock_runner = MagicMock()
            lifecycle.runners["t1"] = mock_runner

            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda tid, s: status_changes.append((tid, s)))

            try:
                ok = lifecycle.stop_loop("t1")
                self.assertTrue(ok)
                self.assertFalse(task.loop_enabled)
                # 绝不中断正在运行的任务进程
                mock_runner.stop.assert_not_called()
                self.assertEqual(task.status, TaskStatus.RUNNING)
                self.assertEqual(status_changes, [("t1", TaskStatus.RUNNING)])
                self.assertEqual(lifecycle.load_loop_state(), {})
            finally:
                lifecycle.cleanup()

    def test_start_and_stop_loop_while_queued(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.QUEUED
            task.loop_enabled = False
            tasks = {"t1": task}
            lifecycle, scheduler = self._create_coordinator(temp_dir, tasks)
            scheduler.enqueue("t1")

            try:
                # 在排队中开启循环
                self.assertTrue(lifecycle.start_task_loop("t1"))
                self.assertTrue(task.loop_enabled)
                self.assertEqual(task.status, TaskStatus.QUEUED)

                # 在排队中取消循环
                self.assertTrue(lifecycle.stop_loop("t1"))
                self.assertFalse(task.loop_enabled)
                self.assertEqual(task.status, TaskStatus.QUEUED)
            finally:
                lifecycle.cleanup()

    def test_start_and_stop_loop_while_paused(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.WAITING_RESUME
            task.loop_enabled = False
            tasks = {"t1": task}
            lifecycle, _ = self._create_coordinator(temp_dir, tasks)

            try:
                self.assertTrue(lifecycle.start_task_loop("t1"))
                self.assertTrue(task.loop_enabled)
                self.assertEqual(task.status, TaskStatus.WAITING_RESUME)

                self.assertTrue(lifecycle.stop_loop("t1"))
                self.assertFalse(task.loop_enabled)
                self.assertEqual(task.status, TaskStatus.WAITING_RESUME)
            finally:
                lifecycle.cleanup()

    def test_run_completion_with_loop_enabled_transitions_to_countdown(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(
                    task_id="t1",
                    task_name="Task 1",
                    directory=temp_dir,
                    schedule_time=45,
                    use_global_schedule=False,
                ),
            )
            task.status = TaskStatus.RUNNING
            task.loop_enabled = True
            tasks = {"t1": task}
            lifecycle, scheduler = self._create_coordinator(temp_dir, tasks)

            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda tid, s: status_changes.append((tid, s)))

            try:
                # 任务正常运行完成
                lifecycle._on_status_change("t1", TaskStatus.COMPLETED, "")

                self.assertEqual(task.status, TaskStatus.COUNTDOWN)
                self.assertIn(("t1", TaskStatus.COUNTDOWN), status_changes)
                # 倒计时已开启
                self.assertIn("t1", scheduler._countdown_timers)
                self.assertTrue(scheduler._countdown_timers["t1"].isActive())
            finally:
                lifecycle.cleanup()

    def test_run_completion_with_loop_disabled_stops_at_completed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.RUNNING
            task.loop_enabled = False
            tasks = {"t1": task}
            lifecycle, scheduler = self._create_coordinator(temp_dir, tasks)

            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda tid, s: status_changes.append((tid, s)))

            try:
                lifecycle._on_status_change("t1", TaskStatus.COMPLETED, "")

                self.assertEqual(task.status, TaskStatus.COMPLETED)
                self.assertIn(("t1", TaskStatus.COMPLETED), status_changes)
                self.assertNotIn("t1", scheduler._countdown_timers)
            finally:
                lifecycle.cleanup()

    def test_run_failure_with_loop_enabled_does_not_countdown(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t1",
                config=TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir),
            )
            task.status = TaskStatus.RUNNING
            task.loop_enabled = True
            tasks = {"t1": task}
            lifecycle, scheduler = self._create_coordinator(temp_dir, tasks)

            try:
                lifecycle._on_status_change("t1", TaskStatus.FAILED, "error message")

                self.assertEqual(task.status, TaskStatus.FAILED)
                self.assertNotIn("t1", scheduler._countdown_timers)
            finally:
                lifecycle.cleanup()


class TaskLoopTransitionUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_action_button_active_property_and_style(self):
        btn = TaskActionButton("run", "循环运行")
        self.assertFalse(btn._is_active)
        btn.set_active(True)
        self.assertTrue(btn._is_active)
        self.assertEqual(btn.property("active"), "true")
        btn.set_active(False)
        self.assertFalse(btn._is_active)
        self.assertEqual(btn.property("active"), "false")

    def test_task_action_bar_loop_tooltips_and_modes(self):
        bar = TaskActionBar()
        bar.set_task_context(has_loop=True, has_stoppable=True)

        # 运行中 + 激活
        bar.set_run_btn_loop_mode(loop_on=True, is_running=True)
        self.assertEqual(bar.run_btn.property("active"), "true")
        self.assertIn("取消循环", bar.run_btn.toolTip())
        self.assertIn("本轮后停止", bar.run_btn.toolTip())

        # 运行中 + 未激活
        bar.set_run_btn_loop_mode(loop_on=False, is_running=True)
        self.assertEqual(bar.run_btn.property("active"), "false")
        self.assertIn("循环运行", bar.run_btn.toolTip())
        self.assertIn("本轮后循环", bar.run_btn.toolTip())

        # 空闲/倒计时 + 激活
        bar.set_run_btn_loop_mode(loop_on=True, is_running=False)
        self.assertEqual(bar.run_btn.property("active"), "true")
        self.assertEqual(bar.run_btn.toolTip(), "取消循环")

        # 空闲 + 未激活
        bar.set_run_btn_loop_mode(loop_on=False, is_running=False)
        self.assertEqual(bar.run_btn.property("active"), "false")
        self.assertEqual(bar.run_btn.toolTip(), "循环运行")

    def test_sidebar_update_action_bar_for_running_task(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config" / "settings.json"
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_text("{}", encoding="utf-8")
            controller = TaskController(str(config_file))

            config = TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir)
            controller.tasks["t1"] = TaskInfo(task_id="t1", config=config)

            sidebar = SidebarWidget(task_controller=controller)
            task = controller.get_task("t1")
            task.status = TaskStatus.RUNNING

            # 未开启循环时
            task.loop_enabled = False
            sidebar._update_action_bar_for_task(task)
            self.assertTrue(sidebar.action_bar.run_btn.isEnabled())
            self.assertEqual(sidebar.action_bar.run_btn.property("active"), "false")
            self.assertIn("循环运行 (本轮后循环)", sidebar.action_bar.run_btn.toolTip())

            # 开启循环后
            task.loop_enabled = True
            sidebar._update_action_bar_for_task(task)
            self.assertTrue(sidebar.action_bar.run_btn.isEnabled())
            self.assertEqual(sidebar.action_bar.run_btn.property("active"), "true")
            self.assertIn("取消循环 (本轮后停止)", sidebar.action_bar.run_btn.toolTip())

            sidebar.close()
            controller.cleanup()

    def test_sidebar_run_btn_click_triggers_loop_and_stop_loop(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config" / "settings.json"
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_text("{}", encoding="utf-8")
            controller = TaskController(str(config_file))

            config = TaskConfig(task_id="t1", task_name="Task 1", directory=temp_dir)
            controller.tasks["t1"] = TaskInfo(task_id="t1", config=config)

            sidebar = SidebarWidget(task_controller=controller)
            sidebar._selected_kind = "task"
            sidebar._selected_id = "t1"
            task = controller.get_task("t1")
            task.status = TaskStatus.RUNNING

            run_requests = []
            sidebar.task_run_requested.connect(
                lambda tid, mode: run_requests.append((tid, mode)))

            # loop_enabled == False 时点击应触发 "loop"
            task.loop_enabled = False
            sidebar._on_run_btn_clicked("task")
            self.assertEqual(run_requests[-1], ("t1", "loop"))

            # loop_enabled == True 时点击应触发 "stop_loop"
            task.loop_enabled = True
            sidebar._on_run_btn_clicked("task")
            self.assertEqual(run_requests[-1], ("t1", "stop_loop"))

            sidebar.close()
            controller.cleanup()

    def test_main_window_status_bar_hints_for_running_transitions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config" / "settings.json"
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_text("{}", encoding="utf-8")

            main_win = MainWindow(str(config_file))
            controller = main_win.task_controller

            config = TaskConfig(task_id="t1", task_name="MyTask", directory=temp_dir)
            controller.tasks["t1"] = TaskInfo(task_id="t1", config=config)
            task = controller.get_task("t1")
            task.status = TaskStatus.RUNNING

            # 运行中开启循环提示
            main_win._on_task_run_requested("t1", "loop")
            status_text = main_win.status_bar.status_label.text()
            self.assertIn("任务 'MyTask' 将在本次运行完成后自动进入循环模式", status_text)
            self.assertTrue(task.loop_enabled)

            # 运行中取消循环提示
            main_win._on_task_run_requested("t1", "stop_loop")
            status_text = main_win.status_bar.status_label.text()
            self.assertIn("已取消任务 'MyTask' 的循环模式，本次运行完成后停止", status_text)
            self.assertFalse(task.loop_enabled)

            main_win.close()
            controller.cleanup()


if __name__ == "__main__":
    unittest.main()
