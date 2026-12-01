"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import threading
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.completed_record_store import CompletedRecordStore
from src.controllers.task_controller import TaskController
from src.controllers.task_configuration_manager import TaskConfigurationManager
from src.controllers.task_maintenance_manager import TaskMaintenanceManager
from src.models.enums import TaskStatus
from src.models.folder import FolderInfo
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig, TaskInfo


class TaskControllerThreadingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_runner_updates_are_applied_on_controller_thread(self):
        with patch.object(TaskConfigurationManager, "load_global_settings"), \
                patch.object(TaskController, "_load_groups"), \
                patch.object(TaskMaintenanceManager, "load_saved_tasks"), \
                patch.object(TaskController, "_rebuild_group_task_orders"):
            controller = TaskController("unused")

        task_id = "threading-test"
        task = TaskInfo(task_id=task_id, config=TaskConfig())
        controller.tasks[task_id] = task

        main_thread_id = threading.get_ident()
        status_slot_thread_ids = []
        statistics_update_thread_ids = []
        countdown_ticks = []
        countdown_tick_thread_ids = []
        controller.task_status_changed.connect(
            lambda *_: status_slot_thread_ids.append(threading.get_ident()))
        controller.statistics_updated.connect(
            lambda: statistics_update_thread_ids.append(
                threading.get_ident()))
        controller.countdown_tick.connect(
            lambda tick_task_id, remaining: countdown_ticks.append(
                (tick_task_id, remaining)))
        controller.countdown_tick.connect(
            lambda *_: countdown_tick_thread_ids.append(
                threading.get_ident()))

        task.status = TaskStatus.COUNTDOWN
        task.loop_enabled = True
        worker = threading.Thread(
            target=controller._scheduler.countdown_tick.emit,
            args=(task_id, 8))
        worker.start()
        worker.join()
        self.assertEqual(countdown_ticks, [])
        self.app.processEvents()
        self.assertEqual(countdown_ticks, [(task_id, 8)])
        self.assertEqual(task.countdown_remaining, 8)
        self.assertEqual(countdown_tick_thread_ids, [main_thread_id])
        task.status = TaskStatus.IDLE
        task.loop_enabled = False

        with patch(
                "src.controllers.task_run_reporter.StatisticsManager"
        ) as manager_class:
            def emit_runner_updates():
                controller._lifecycle._runner_status_update.emit(
                    task_id, TaskStatus.RUNNING, "")
                controller._run_reporter.queue_progress_from_runner(
                    task_id, 1, 4)
                controller._run_reporter._runner_stats.emit(
                    task_id, [{
                        "module_name": "compress",
                        "display_name": "Compressor",
                    }])

            worker = threading.Thread(target=emit_runner_updates)
            worker.start()
            worker.join()

            self.assertEqual(task.status, TaskStatus.IDLE)
            self.assertEqual(task.progress_total, 0)

            self.app.processEvents()
            controller._run_reporter._flush_task_updates()
            manager_class.return_value.record_run.assert_called_once()

        self.assertEqual(task.status, TaskStatus.RUNNING)
        self.assertEqual(task.progress_total, 4)
        self.assertEqual(status_slot_thread_ids, [main_thread_id])
        self.assertEqual(statistics_update_thread_ids, [main_thread_id])

    def test_completed_records_include_executed_folders_but_not_skipped(self):
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch.object(TaskConfigurationManager,
                             "load_global_settings"), \
                patch.object(TaskController, "_load_groups"), \
                patch.object(TaskMaintenanceManager, "load_saved_tasks"), \
                patch.object(TaskController, "_rebuild_group_task_orders"):
            controller = TaskController("unused")
            controller._completed_record_store = CompletedRecordStore(
                Path(temp_dir))
            controller.get_global_settings = lambda: GlobalSettings(
                max_completed_records=100)

            task_id = "completed-record-test"
            task = TaskInfo(task_id=task_id, config=TaskConfig())
            completed = FolderInfo(
                index=0, path=r"C:\archive\completed", name="completed",
                modified_time="")
            completed.set_module_running("module_a", "模块A")
            completed.set_module_completed("module_a")
            completed.module_statuses[
                "module_a"].start_time = datetime(2026, 1, 1, 10, 0)
            completed.module_statuses[
                "module_a"].end_time = datetime(2026, 1, 1, 10, 1)
            completed.ensure_module("module_b", "模块B")
            completed.set_module_skipped("module_b", "前置条件未满足")
            completed.module_statuses[
                "module_b"].end_time = datetime(2026, 1, 1, 10, 2)
            skipped = FolderInfo(
                index=1, path=r"C:\archive\skipped", name="skipped",
                modified_time="")
            skipped.set_module_skipped("compress")
            later = FolderInfo(
                index=2, path=r"C:\archive\later", name="later",
                modified_time="")
            later.set_module_running("module_c", "模块C")
            later.set_module_completed("module_c")
            later.module_statuses[
                "module_c"].start_time = datetime(2026, 1, 1, 11, 0)
            later.module_statuses[
                "module_c"].end_time = datetime(2026, 1, 1, 11, 5)
            task.folders = [completed, skipped, later]
            controller.tasks[task_id] = task

            updated = []
            controller.completed_records_updated.connect(updated.append)
            controller._on_task_run_finished(task_id, TaskStatus.COMPLETED)

            records = controller.get_completed_records(task_id)
            self.assertEqual(updated, [task_id])
            self.assertEqual(len(records), 3)
            self.assertEqual(records[0]["folder_name"], "completed")
            self.assertEqual(records[0]["batch"], "A")
            self.assertEqual(records[0]["sequence"], 1)
            self.assertEqual(records[0]["summary"],
                             "模块A：pass, 模块B：跳过")
            self.assertEqual(records[1]["folder_name"], "later")
            self.assertEqual(records[1]["sequence"], 2)
            self.assertEqual(records[2]["kind"], "summary")
            self.assertIn("文件夹 2 个", records[2]["summary"])
            self.assertEqual(records[2]["start_time"],
                             "2026-01-01T10:00:00")
            self.assertEqual(records[2]["end_time"],
                             "2026-01-01T11:05:00")
            controller.cleanup()


if __name__ == "__main__":
    unittest.main()
