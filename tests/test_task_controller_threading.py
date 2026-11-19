import os
import threading
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.task_controller import TaskController
from src.controllers.task_maintenance_manager import TaskMaintenanceManager
from src.models.enums import TaskStatus
from src.models.task import TaskConfig, TaskInfo


class TaskControllerThreadingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_runner_updates_are_applied_on_controller_thread(self):
        with patch.object(TaskController, "_load_global_settings"), \
                patch.object(TaskController, "_load_groups"), \
                patch.object(TaskMaintenanceManager, "load_saved_tasks"), \
                patch.object(TaskController, "_rebuild_group_task_orders"):
            controller = TaskController("unused")

        task_id = "threading-test"
        task = TaskInfo(task_id=task_id, config=TaskConfig())
        controller.tasks[task_id] = task

        main_thread_id = threading.get_ident()
        status_slot_thread_ids = []
        controller.task_status_changed.connect(
            lambda *_: status_slot_thread_ids.append(threading.get_ident()))

        def emit_runner_updates():
            controller._lifecycle._runner_status_update.emit(
                task_id, TaskStatus.RUNNING, "")
            controller._run_reporter._runner_progress_update.emit(task_id, 1,
                                                                  4)

        worker = threading.Thread(target=emit_runner_updates)
        worker.start()
        worker.join()

        self.assertEqual(task.status, TaskStatus.IDLE)
        self.assertEqual(task.progress_total, 0)

        self.app.processEvents()

        self.assertEqual(task.status, TaskStatus.RUNNING)
        self.assertEqual(task.progress_total, 4)
        self.assertEqual(status_slot_thread_ids, [main_thread_id])


if __name__ == "__main__":
    unittest.main()
