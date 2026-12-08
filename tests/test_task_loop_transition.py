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
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.task_controller import TaskController
from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_run_reporter import TaskRunReporter
from src.controllers.task_scheduler import TaskScheduler
from src.gui.dialogs.task_stop_dialog import TaskStopDialog, show_task_stop_dialog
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

    def test_action_button_no_active_property_or_style(self):
        btn = TaskActionButton("run", "循环运行")
        self.assertFalse(hasattr(btn, "_is_active"))
        self.assertFalse(hasattr(btn, "set_active"))
        self.assertNotIn('active="true"', btn.styleSheet())
        self.assertNotIn("border: 1px solid rgba(0, 188, 212", btn.styleSheet())

    def test_task_action_bar_loop_tooltips_and_modes(self):
        bar = TaskActionBar()
        bar.set_task_context(has_loop=True, has_stoppable=True)

        # 循环已开启
        bar.set_run_btn_loop_mode(loop_on=True)
        self.assertEqual(bar.run_btn.toolTip(), "循环运行中")

        # 循环未开启
        bar.set_run_btn_loop_mode(loop_on=False)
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

            # 未开启循环时：循环按钮可用，Tooltip 为循环运行
            task.loop_enabled = False
            sidebar._update_action_bar_for_task(task)
            self.assertTrue(sidebar.action_bar.run_btn.isEnabled())
            self.assertEqual(sidebar.action_bar.run_btn.toolTip(), "循环运行")

            # 开启循环后：循环按钮呈现灰色禁用（与组按钮一致），Tooltip 为循环运行中
            task.loop_enabled = True
            sidebar._update_action_bar_for_task(task)
            self.assertFalse(sidebar.action_bar.run_btn.isEnabled())
            self.assertEqual(sidebar.action_bar.run_btn.toolTip(), "循环运行中")

            sidebar.close()
            controller.cleanup()

    def test_sidebar_run_btn_click_triggers_loop_only(self):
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

            # 已移除 stop_loop 分支，再次调用 _on_run_btn_clicked 依然只触发 "loop"
            task.loop_enabled = True
            sidebar._on_run_btn_clicked("task")
            self.assertEqual(run_requests[-1], ("t1", "loop"))

            sidebar.close()
            controller.cleanup()

    def test_task_stop_dialog_options(self):
        # 测试四选项对话框交互与返回值
        dialog = TaskStopDialog("TestTask")
        self.assertEqual(dialog.selected_action, "cancel")

        # 点击停止任务
        dialog._on_stop_task()
        self.assertEqual(dialog.selected_action, "stop_task")

        # 点击终止循环
        dialog._on_stop_loop()
        self.assertEqual(dialog.selected_action, "stop_loop")

        # 点击停止任务并终止循环
        dialog._on_stop_all()
        self.assertEqual(dialog.selected_action, "stop_all")

        # 点击取消
        dialog._on_cancel()
        self.assertEqual(dialog.selected_action, "cancel")
        dialog.close()

    def test_main_window_stop_requested_scenario_a_single_run_no_loop(self):
        # 场景 A: 单次执行未开启循环 -> show_question 确认弹窗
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
            task.loop_enabled = False

            with patch("src.gui.main_window.show_question", return_value=False) as mock_q, \
                 patch("src.gui.main_window.show_task_stop_dialog") as mock_stop_dlg:
                main_win._on_task_stop_requested("t1")
                mock_q.assert_called_once()
                mock_stop_dlg.assert_not_called()
                # 取消时不应停止
                self.assertEqual(task.status, TaskStatus.RUNNING)

            with patch("src.gui.main_window.show_question", return_value=True) as mock_q, \
                 patch.object(controller, "stop_task", return_value=True) as mock_stop:
                main_win._on_task_stop_requested("t1")
                mock_q.assert_called_once()
                mock_stop.assert_called_once_with("t1")
                self.assertIn("正在停止任务...", main_win.status_bar.status_label.text())

            main_win.close()
            controller.cleanup()

    def test_main_window_stop_requested_scenario_b_running_with_loop(self):
        # 场景 B: 单次执行且已开启循环 -> 四选项对话框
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
            task.loop_enabled = True

            # 选项 1: 取消 -> 不执行任何停止动作，继续运行并保持循环
            with patch("src.gui.main_window.show_task_stop_dialog", return_value="cancel") as mock_dlg, \
                 patch.object(controller, "stop_loop") as mock_stop_loop, \
                 patch.object(controller, "stop_task") as mock_stop_task:
                main_win._on_task_stop_requested("t1")
                mock_dlg.assert_called_once()
                mock_stop_loop.assert_not_called()
                mock_stop_task.assert_not_called()
                self.assertTrue(task.loop_enabled)

            # 选项 2: 停止任务 -> 中止当前进程而不取消循环 (仅调用 stop_task，保留 loop_enabled = True)
            with patch("src.gui.main_window.show_task_stop_dialog", return_value="stop_task") as mock_dlg, \
                 patch.object(controller, "stop_loop") as mock_stop_loop, \
                 patch.object(controller, "stop_task", return_value=True) as mock_stop_task:
                main_win._on_task_stop_requested("t1")
                mock_dlg.assert_called_once()
                mock_stop_loop.assert_not_called()
                mock_stop_task.assert_called_once_with("t1")
                self.assertTrue(task.loop_enabled)
                self.assertIn("正在停止任务...", main_win.status_bar.status_label.text())

            # 选项 3: 终止循环 -> 仅取消后续循环，当前运行继续跑完
            with patch("src.gui.main_window.show_task_stop_dialog", return_value="stop_loop") as mock_dlg, \
                 patch.object(controller, "stop_loop") as mock_stop_loop, \
                 patch.object(controller, "stop_task") as mock_stop_task:
                main_win._on_task_stop_requested("t1")
                mock_dlg.assert_called_once()
                mock_stop_loop.assert_called_once_with("t1")
                mock_stop_task.assert_not_called()
                self.assertIn("已取消任务 'MyTask' 的循环模式，本次运行完成后停止",
                              main_win.status_bar.status_label.text())

            # 选项 4: 停止任务并终止循环 -> 中止当前进程并立即取消循环
            with patch("src.gui.main_window.show_task_stop_dialog", return_value="stop_all") as mock_dlg, \
                 patch.object(controller, "stop_loop") as mock_stop_loop, \
                 patch.object(controller, "stop_task", return_value=True) as mock_stop_task:
                main_win._on_task_stop_requested("t1")
                mock_dlg.assert_called_once()
                mock_stop_loop.assert_called_once_with("t1")
                mock_stop_task.assert_called_once_with("t1")
                self.assertIn("正在停止任务...", main_win.status_bar.status_label.text())

            main_win.close()
            controller.cleanup()

    def test_main_window_stop_requested_scenario_c_countdown_no_dialog(self):
        # 场景 C: COUNTDOWN 倒计时状态 -> 直接停止倒计时，绝对不弹窗
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "config" / "settings.json"
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_text("{}", encoding="utf-8")

            main_win = MainWindow(str(config_file))
            controller = main_win.task_controller

            config = TaskConfig(task_id="t1", task_name="MyTask", directory=temp_dir)
            controller.tasks["t1"] = TaskInfo(task_id="t1", config=config)
            task = controller.get_task("t1")
            task.status = TaskStatus.COUNTDOWN
            task.loop_enabled = True

            with patch("src.gui.main_window.show_question") as mock_q, \
                 patch("src.gui.main_window.show_task_stop_dialog") as mock_dlg, \
                 patch.object(controller, "stop_loop") as mock_stop_loop:
                main_win._on_task_stop_requested("t1")
                # 绝对不弹窗
                mock_q.assert_not_called()
                mock_dlg.assert_not_called()
                # 直接停止
                mock_stop_loop.assert_called_once_with("t1")
                self.assertIn("循环任务 'MyTask' 已停止",
                              main_win.status_bar.status_label.text())

            main_win.close()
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
