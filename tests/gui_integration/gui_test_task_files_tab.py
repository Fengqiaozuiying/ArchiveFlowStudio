"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.gui.content.task_files_tab import TaskFilesTab
from src.models.enums import TaskStatus
from src.models.folder import FolderInfo
from src.models.task import TaskConfig, TaskInfo
from src.core.core_Modules.module_api import ModuleRegistry
from src.utils.translator import get_current_language, set_language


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
            task_updates_ready=_Signal(),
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
        controller.task_updates_ready.emit({
            "task": {
                "changes": frozenset({"folders", "progress"}),
                "folders": [("added", {
                    "index": 1,
                    "path": new_folder.path,
                    "name": new_folder.name,
                    "modified_time": new_folder.modified_time,
                })],
            },
        })

        self.assertEqual(tab.tree.topLevelItemCount(), 1)
        self.assertEqual(tab.tree.topLevelItem(0).text(1), "new")

    def test_batched_folder_adds_resolve_full_rows_and_keep_live_status(self):
        first = FolderInfo(index=1,
                           path="C:/logs/first",
                           name="first",
                           modified_time="")
        second = FolderInfo(index=2,
                            path="C:/logs/second",
                            name="second",
                            modified_time="")
        first.set_module_running("module")
        second.set_module_running("module")
        task = TaskInfo(task_id="task",
                        config=TaskConfig(),
                        folders=[])
        controller = SimpleNamespace(
            task_updates_ready=_Signal(),
            task_status_changed=_Signal(),
            task_settings_updated=_Signal(),
            get_task=lambda _task_id: task,
        )

        with patch.object(ModuleRegistry,
                          "discover",
                          autospec=True,
                          return_value=[]):
            tab = TaskFilesTab("task", controller)
            self.addCleanup(tab.close)
            task.folders.extend([first, second])
            controller.task_updates_ready.emit({
                "task": {
                    "changes": frozenset({"folders"}),
                    "folders": [
                        ("added", {
                            "index": 1,
                            "module_update": {
                                "module_name": "module",
                                "action": "start",
                            },
                        }),
                        ("added", {
                            "index": 2,
                            "module_update": {
                                "module_name": "module",
                                "action": "start",
                            },
                        }),
                    ],
                },
            })

            first.set_module_completed("module")
            controller.task_updates_ready.emit({
                "task": {
                    "changes": frozenset({"folders"}),
                    "folders": [("updated", {"index": 1})],
                },
            })

        self.assertEqual(tab.tree.topLevelItemCount(), 2)
        self.assertEqual(tab.tree.topLevelItem(0).text(1), "first")
        self.assertEqual(tab.tree.topLevelItem(1).text(1), "second")
        self.assertIs(tab._folders_by_index[1], first)
        self.assertIn("已完成: 1", tab.stats_label.text())

    def test_many_folder_updates_reuse_module_scan_and_indexed_rows(self):
        folders = [
            FolderInfo(index=index,
                       path=f"C:/logs/{index}",
                       name=f"folder-{index}",
                       modified_time="")
            for index in range(1, 301)
        ]
        task = TaskInfo(task_id="task",
                        config=TaskConfig(),
                        folders=folders)
        controller = SimpleNamespace(
            task_updates_ready=_Signal(),
            task_status_changed=_Signal(),
            task_settings_updated=_Signal(),
            get_task=lambda _task_id: task,
        )

        with patch.object(ModuleRegistry,
                          "discover",
                          autospec=True,
                          return_value=[]) as discover:
            tab = TaskFilesTab("task", controller)
            self.addCleanup(tab.close)
            controller.task_updates_ready.emit({
                "task": {
                    "changes": frozenset({"folders"}),
                    "folders": [
                        ("updated", {
                            "index": folder.index,
                        }) for folder in folders
                    ],
                },
            })

        self.assertEqual(discover.call_count, 1)
        self.assertEqual(tab.tree.topLevelItemCount(), len(folders))
        self.assertIn("总计: 300", tab.stats_label.text())

    def test_folder_statistics_track_status_transitions(self):
        completed = FolderInfo(index=1,
                               path="C:/logs/done",
                               name="done",
                               modified_time="")
        completed.set_module_completed("module")
        failed = FolderInfo(index=2,
                            path="C:/logs/failed",
                            name="failed",
                            modified_time="")
        failed.set_module_failed("module", "error")
        skipped = FolderInfo(index=3,
                             path="C:/logs/skipped",
                             name="skipped",
                             modified_time="")
        skipped.set_module_skipped("module")
        task = TaskInfo(task_id="task",
                        config=TaskConfig(),
                        folders=[completed, failed, skipped])
        controller = SimpleNamespace(
            task_updates_ready=_Signal(),
            task_status_changed=_Signal(),
            task_settings_updated=_Signal(),
            get_task=lambda _task_id: task,
        )
        tab = TaskFilesTab("task", controller)
        self.addCleanup(tab.close)

        self.assertEqual(tab.stats_label.text(),
                         "总计: 3 | 已完成: 2 | 失败: 1 | 跳过: 1")

        failed.set_module_completed("module")
        controller.task_updates_ready.emit({
            "task": {
                "changes": frozenset({"folders"}),
                "folders": [("updated", {"index": 2})],
            },
        })

        self.assertEqual(tab.stats_label.text(),
                         "总计: 3 | 已完成: 3 | 失败: 0 | 跳过: 1")

    def test_time_threshold_skip_is_visible_in_module_column(self):
        wait_message = "未到压缩时间 ( 56.6 min）"
        folder = FolderInfo(index=1,
                            path="C:/logs/folder",
                            name="folder",
                            modified_time="")
        folder.set_module_skipped("File_Archiver", wait_message)
        task = TaskInfo(task_id="task",
                        config=TaskConfig(),
                        folders=[folder])
        controller = SimpleNamespace(
            task_updates_ready=_Signal(),
            task_status_changed=_Signal(),
            task_settings_updated=_Signal(),
            get_task=lambda _task_id: task,
        )

        with patch.object(ModuleRegistry,
                          "discover",
                          autospec=True,
                          return_value=[]):
            tab = TaskFilesTab("task", controller)
        self.addCleanup(tab.close)

        with patch.object(
                tab,
                "_collect_module_names",
                return_value=[("File_Archiver", "文件压缩模块", "enabled")]):
            tab.refresh()

        self.assertEqual(
            tab.tree.topLevelItem(0).text(3),
            f"➦ 此次跳过：{wait_message}",
        )

    def test_module_status_text_uses_qt_translations(self):
        original_language = get_current_language()
        skipped = FolderInfo(index=1,
                             path="C:/logs/skipped",
                             name="skipped",
                             modified_time="")
        skipped.set_module_skipped("module")
        completed = FolderInfo(index=2,
                               path="C:/logs/completed",
                               name="completed",
                               modified_time="")
        completed.set_module_completed("module")
        completed.module_statuses["module"].duration_seconds = 65

        try:
            self.assertTrue(set_language("zh_cn"))
            self.assertEqual(
                skipped.module_statuses["module"].display_text(),
                "➦ 此次跳过：前置不满足！",
            )
            self.assertEqual(
                completed.module_statuses["module"].display_text(),
                "✅︎ 已完成，耗时1min05s",
            )

            self.assertTrue(set_language("en_us"))
            self.assertEqual(
                skipped.module_statuses["module"].display_text(),
                "➦ Skipped this time: Prerequisite not met!",
            )
            self.assertEqual(
                completed.module_statuses["module"].display_text(),
                "✅︎ Completed, took 1 min 05 s",
            )
        finally:
            set_language(original_language)


if __name__ == "__main__":
    unittest.main()
