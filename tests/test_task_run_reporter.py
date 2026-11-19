import os
import threading
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.task_run_reporter import TaskRunReporter
from src.models.task import TaskConfig, TaskInfo


class TaskRunReporterTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_worker_folder_updates_are_applied_on_reporter_thread(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        task._folder_offset = 4
        reporter = TaskRunReporter({"task": task})
        added_folders = []
        signal_thread_ids = []
        reporter.folder_added.connect(
            lambda task_id, info: (
                added_folders.append((task_id, info)),
                signal_thread_ids.append(threading.get_ident())))

        def emit_folder_update():
            reporter._runner_folder_update.emit(
                "task", {
                    "index": 1,
                    "name": "folder",
                    "path": "C:/logs/folder",
                    "modified_time": "2026-11-18 00:00:00",
                })

        worker = threading.Thread(target=emit_folder_update)
        worker.start()
        worker.join()

        self.assertEqual(task.folders, [])
        self.app.processEvents()

        self.assertEqual(len(task.folders), 1)
        self.assertEqual(task.folders[0].index, 5)
        self.assertEqual(added_folders[0][1]["index"], 5)
        self.assertEqual(signal_thread_ids, [threading.get_ident()])


if __name__ == "__main__":
    unittest.main()
