import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_run_reporter import TaskRunReporter
from src.controllers.task_scheduler import TaskScheduler
from src.controllers.task_store import TaskStore
from src.models.enums import TaskStatus
from src.models.folder import FolderInfo
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig, TaskInfo


class TaskLifecycleCoordinatorTests(unittest.TestCase):

    def test_start_loop_preserves_task_schedule_and_only_persists_enabled_state(
            self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="loop",
                config=TaskConfig(
                    task_id="loop",
                    task_name="loop",
                    directory=temp_dir,
                    schedule_time=37,
                    use_global_schedule=True,
                ),
            )
            tasks = {"loop": task}
            task_store = TaskStore(Path(temp_dir) / "tasks")
            task_store.save_config("loop", task.config)
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners={},
                scheduler=TaskScheduler(),
                run_reporter=TaskRunReporter(tasks),
                get_global_settings=lambda: GlobalSettings(
                    global_schedule_time=90),
                validate_task_config=lambda _config: True,
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )

            try:
                with patch.object(
                        task_store, "save_config",
                        wraps=task_store.save_config) as save_config:
                    self.assertTrue(lifecycle.start_task_loop("loop"))
                    save_config.assert_not_called()

                self.assertEqual(task.config.schedule_time, 37)
                self.assertEqual(
                    task_store.load_config("loop").schedule_time, 37)
                self.assertEqual(lifecycle.load_loop_state(),
                                 {"loop": {"enabled": True}})
            finally:
                lifecycle.cleanup()

    def test_invalid_config_is_reported_to_ui_and_task_log(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="invalid",
                config=TaskConfig(task_id="invalid",
                                  task_name="invalid",
                                  directory=temp_dir))
            tasks = {"invalid": task}
            reporter = TaskRunReporter(tasks)
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners={},
                scheduler=TaskScheduler(),
                run_reporter=reporter,
                get_global_settings=GlobalSettings,
                validate_task_config=lambda _config: False,
                get_task_config_errors=lambda _config: [
                    "File_Handler.task_lists[0].targetDir: 目标路径不能与当前路径相同"
                ],
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )
            validation_failures = []
            task_logs = []
            lifecycle.task_validation_failed.connect(
                lambda task_id, message: validation_failures.append(
                    (task_id, message)))
            reporter.task_log_received.connect(
                lambda task_id, message: task_logs.append((task_id, message)))

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.operation_logger.log_error"
                ) as log_error:
                    started = lifecycle.start_task_once("invalid")

                self.assertFalse(started)
                self.assertEqual(len(validation_failures), 1)
                self.assertIn("目标路径不能与当前路径相同",
                              validation_failures[0][1])
                self.assertEqual(len(task_logs), 1)
                self.assertIn("目标路径不能与当前路径相同", task_logs[0][1])
                self.assertEqual(reporter.preflight_logs("invalid"),
                                 [task_logs[0][1]])
                log_error.assert_called_once()
            finally:
                lifecycle.cleanup()

    def test_scan_serialization_setting_is_passed_to_new_runner(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="scan",
                config=TaskConfig(task_id="scan",
                                  task_name="scan",
                                  directory=temp_dir))
            tasks = {"scan": task}
            runners = {}
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners=runners,
                scheduler=TaskScheduler(),
                run_reporter=TaskRunReporter(tasks),
                get_global_settings=lambda: GlobalSettings(
                    serialize_task_scans=False),
                validate_task_config=lambda _config: True,
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )

            class StubRunner:

                def __init__(self, *args, **kwargs):
                    self.kwargs = kwargs

                def run(self):
                    pass

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.TaskRunner",
                        StubRunner):
                    self.assertTrue(
                        lifecycle._actually_start_run("scan", False))

                self.assertFalse(
                    runners["scan"].kwargs["serialize_task_scans"])
            finally:
                lifecycle.cleanup()

    def test_countdown_ticks_update_task_and_stop_stale_countdowns(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="loop",
                config=TaskConfig(task_id="loop",
                                  task_name="loop",
                                  directory=temp_dir),
                status=TaskStatus.COUNTDOWN,
            )
            task.loop_enabled = True
            tasks = {"loop": task}
            scheduler = TaskScheduler()
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners={},
                scheduler=scheduler,
                run_reporter=TaskRunReporter(tasks),
                get_global_settings=GlobalSettings,
                validate_task_config=lambda config: bool(config.task_name),
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )
            ticks = []
            lifecycle.countdown_tick.connect(
                lambda task_id, remaining: ticks.append((task_id, remaining)))

            try:
                scheduler.countdown_tick.emit("loop", 12)
                self.assertEqual(task.countdown_remaining, 12)
                self.assertEqual(ticks, [("loop", 12)])

                task.loop_enabled = False
                with patch.object(scheduler, "stop_countdown") as stop_countdown:
                    scheduler.countdown_tick.emit("loop", 11)

                self.assertEqual(task.countdown_remaining, 12)
                self.assertEqual(ticks, [("loop", 12)])
                stop_countdown.assert_called_once_with("loop")
            finally:
                lifecycle.cleanup()

    def test_queued_task_starts_after_active_task_finishes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = {
                task_id:
                TaskInfo(task_id=task_id,
                         config=TaskConfig(task_id=task_id,
                                           task_name=task_id,
                                           directory=temp_dir))
                for task_id in ("active", "queued")
            }
            tasks["active"].status = TaskStatus.RUNNING
            runners = {}
            scheduler = TaskScheduler()
            task_store = TaskStore(Path(temp_dir) / "tasks")
            reporter = TaskRunReporter(tasks)
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners=runners,
                scheduler=scheduler,
                run_reporter=reporter,
                get_global_settings=lambda: GlobalSettings(
                    max_parallel_tasks=1),
                validate_task_config=lambda config: bool(config.task_name),
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )
            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda task_id, status: status_changes.append(
                    (task_id, status)))

            class StubRunner:

                def __init__(self, *args, **kwargs):
                    self.args = args
                    self.kwargs = kwargs

                def run(self):
                    pass

                def stop(self):
                    pass

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.TaskRunner",
                        StubRunner):
                    self.assertTrue(lifecycle.start_task_once("queued"))

                    self.assertEqual(tasks["queued"].status,
                                     TaskStatus.QUEUED)
                    self.assertEqual(scheduler.peek_queued(), "queued")

                    with patch.object(
                            task_store, "save_config",
                            wraps=task_store.save_config) as save_config:
                        lifecycle._on_status_change(
                            "active", TaskStatus.COMPLETED, "done")
                        save_config.assert_not_called()

                self.assertEqual(tasks["active"].status,
                                 TaskStatus.COMPLETED)
                self.assertEqual(tasks["queued"].status, TaskStatus.PENDING)
                self.assertIsNone(scheduler.peek_queued())
                self.assertIn(("queued", TaskStatus.PENDING), status_changes)
            finally:
                tasks["queued"].status = TaskStatus.COMPLETED
                lifecycle.cleanup()

    def test_run_is_cancelled_when_config_turns_invalid_before_start(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(task_id="t",
                            config=TaskConfig(task_id="t",
                                              task_name="t",
                                              directory=temp_dir))
            tasks = {"t": task}
            runners = {}
            scheduler = TaskScheduler()
            calls = []

            def validator(config):
                calls.append(1)
                # 首次(启动前)校验通过, 真正启动时配置已失效
                return len(calls) == 1

            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners=runners,
                scheduler=scheduler,
                run_reporter=TaskRunReporter(tasks),
                get_global_settings=lambda: GlobalSettings(
                    max_parallel_tasks=1),
                validate_task_config=validator,
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )
            statuses = []
            lifecycle.task_status_changed.connect(
                lambda task_id, status: statuses.append(status))

            class StubRunner:

                def __init__(self, *args, **kwargs):
                    pass

                def run(self):
                    pass

                def stop(self):
                    pass

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.TaskRunner",
                        StubRunner):
                    started = lifecycle.start_task_once("t")

                self.assertFalse(started)
                self.assertEqual(runners, {})
                self.assertEqual(task.status, TaskStatus.FAILED)
                self.assertEqual(statuses, [TaskStatus.FAILED])
            finally:
                lifecycle.cleanup()

    def test_start_clears_previous_run_folder_history(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            task = TaskInfo(
                task_id="t",
                config=TaskConfig(task_id="t",
                                  task_name="t",
                                  directory=temp_dir))

            skipped = FolderInfo(1, "p1", "skipped", "")
            skipped.set_module_skipped("mod_a", "前置不满足")

            done = FolderInfo(2, "p2", "done", "")
            done.set_module_completed("mod_a")

            empty = FolderInfo(3, "p3", "empty", "")

            after_interrupt = FolderInfo(4, "p4", "after-int", "")
            after_interrupt.set_module_skipped_after_interrupt("mod_a", "中止")

            failed = FolderInfo(5, "p5", "failed-skip", "")
            failed.set_module_failed("mod_a", "boom")
            failed.set_module_skipped_on_failure("mod_b", "依赖失败")

            task.folders = [skipped, done, empty, after_interrupt, failed]
            tasks = {"t": task}
            scheduler = TaskScheduler()
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners={},
                scheduler=scheduler,
                run_reporter=TaskRunReporter(tasks),
                get_global_settings=lambda: GlobalSettings(
                    max_parallel_tasks=1),
                validate_task_config=lambda config: True,
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )

            class StubRunner:

                def __init__(self, *args, **kwargs):
                    pass

                def run(self):
                    pass

                def stop(self):
                    pass

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.TaskRunner",
                        StubRunner):
                    self.assertTrue(lifecycle.start_task_once("t"))

                self.assertEqual(task.folders, [])
                self.assertEqual(task._folder_offset, 0)
            finally:
                lifecycle.cleanup()


if __name__ == "__main__":
    unittest.main()
