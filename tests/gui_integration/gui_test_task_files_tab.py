"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.gui.content.task_files_tab import TaskFilesTab
from src.models.enums import TaskStatus
from src.models.folder import FolderInfo
from src.models.task import TaskConfig, TaskInfo


class _Signal:

    def __init__(self):
        self._callbacks = []

    def connect(self, callback):
        self._callbacks.append(callback)

    def emit(self, *args):
        for callback in self._callbacks:
            callback(*args)


class TaskFilesTabTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_pending_run_clears_stale_rows_before_indexes_are_reused(self):
        old_folder = FolderInfo(index=1,
                                path="C:/logs/old",
                                name="old",
                                modified_time="")
        task = TaskInfo(task_id="task",
                        config=TaskConfig(),
                        folders=[old_folder])
        controller = SimpleNamespace(
            folder_added=_Signal(),
            folder_updated=_Signal(),
            task_status_changed=_Signal(),
            task_settings_updated=_Signal(),
            get_task=lambda _task_id: task,
        )
        tab = TaskFilesTab("task", controller)
        self.addCleanup(tab.close)

        task.folders = []
        controller.task_status_changed.emit("task", TaskStatus.PENDING)

        new_folder = FolderInfo(index=1,
                                path="C:/logs/new",
                                name="new",
                                modified_time="")
        task.folders.append(new_folder)
        controller.folder_added.emit(
            "task", {
                "index": 1,
                "path": new_folder.path,
                "name": new_folder.name,
                "modified_time": new_folder.modified_time,
            })

        self.assertEqual(tab.tree.topLevelItemCount(), 1)
        self.assertEqual(tab.tree.topLevelItem(0).text(1), "new")


if __name__ == "__main__":
    unittest.main()
