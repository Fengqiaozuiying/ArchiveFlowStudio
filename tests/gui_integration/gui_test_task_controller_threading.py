"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import threading
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.task_controller import TaskController
from src.controllers.task_configuration_manager import TaskConfigurationManager
from src.controllers.task_maintenance_manager import TaskMaintenanceManager
from src.models.enums import TaskStatus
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
                controller._run_reporter._runner_progress_update.emit(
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
            manager_class.return_value.record_run.assert_called_once()

        self.assertEqual(task.status, TaskStatus.RUNNING)
        self.assertEqual(task.progress_total, 4)
        self.assertEqual(status_slot_thread_ids, [main_thread_id])
        self.assertEqual(statistics_update_thread_ids, [main_thread_id])


if __name__ == "__main__":
    unittest.main()
