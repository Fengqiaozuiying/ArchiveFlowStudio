"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Signal
from PySide6.QtWidgets import QApplication

from src.controllers.task_run_reporter import TaskRunReporter
from src.controllers.task_runner import TaskRunner
from src.gui.content.statistics_tab import StatisticsTab
from src.models.task import TaskConfig, TaskInfo


class _StatisticsUpdateSource(QObject):
    statistics_updated = Signal()


class _TrackingList(list):

    def __iter__(self):
        self.iterations += 1
        return super().__iter__()

    def __init__(self):
        super().__init__()
        self.iterations = 0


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

    def test_module_updates_use_folder_index_cache(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        task.folders = _TrackingList()
        reporter = TaskRunReporter({"task": task})
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "name": "folder",
                "path": "C:/logs/folder",
                "modified_time": "",
            })

        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "compress",
                    "action": "start",
                },
            })

        self.assertEqual(task.folders[0].module_statuses["compress"].status,
                         "running")
        self.assertEqual(task.folders.iterations, 1)

    def test_time_threshold_message_is_shown_as_skipped_module_status(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        reporter = TaskRunReporter({"task": task})
        wait_message = "未到压缩时间 ( 56.6 min）"

        reporter._on_folder_info(
            "task", {
                "index": 1,
                "name": "folder",
                "path": "C:/logs/folder",
                "modified_time": "",
            })
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "File_Archiver",
                    "display_name": "文件压缩模块",
                    "action": "start",
                },
            })
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "File_Archiver",
                    "action": "skip",
                    "error_message": wait_message,
                },
            })

        status = task.folders[0].module_statuses["File_Archiver"]
        self.assertEqual(status.status, "skipped")
        self.assertEqual(
            status.display_text(),
            f"➦ 此次跳过：{wait_message}",
        )

    def test_worker_progress_is_coalesced_before_gui_updates(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        reporter = TaskRunReporter({"task": task})
        batches = []
        reporter.task_updates_ready.connect(batches.append)

        def report_progress():
            for current in range(1, 101):
                reporter.queue_progress_from_runner("task", current, 100)
                reporter.queue_module_progress_from_runner(
                    "task", {
                        "modules_done": current / 10,
                        "modules_total": 100,
                    })

        worker = threading.Thread(target=report_progress)
        worker.start()
        worker.join()
        self.app.processEvents()

        self.assertEqual(task.progress_total, 0)
        self.assertEqual(task.current_run_modules_done, 0)
        self.assertEqual(batches, [])

        reporter._flush_task_updates()

        self.assertEqual(task.progress_total, 100)
        self.assertEqual(task.current_run_modules_done, 10)
        self.assertEqual(len(batches), 1)
        entry = batches[0]["task"]
        self.assertEqual(entry["progress"], (100, 100))
        self.assertEqual(entry["module_progress"], (10, 100))
        self.assertEqual(entry["changes"],
                         frozenset({"progress", "module_progress"}))

    def test_folder_completion_does_not_replace_module_completion(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        reporter = TaskRunReporter({"task": task})

        reporter.queue_module_progress_from_runner(
            "task", {
                "modules_done": 2,
                "modules_total": 10,
            })
        reporter.queue_module_progress_from_runner(
            "task", {
                "folders_done": 1,
                "folders_total": 5,
            })
        reporter._flush_task_updates()

        self.assertEqual(task.current_run_modules_done, 2)
        self.assertEqual(task.current_run_total_modules, 10)
        self.assertEqual(task.processed_folders, 1)
        self.assertEqual(task.total_folders, 5)

    def test_module_progress_does_not_replace_folder_total(self):
        task = TaskInfo(task_id="task", config=TaskConfig(),
                        total_folders=5)
        reporter = TaskRunReporter({"task": task})
        runner = TaskRunner(
            task_config=task.config,
            task_id="task",
            status_callback=Mock(),
            log_callback=Mock(),
            folder_callback=Mock(),
            progress_callback=reporter.queue_progress_from_runner,
            module_callback=reporter.queue_module_progress_from_runner,
        )

        runner._on_lam_progress(0.5, 10)
        reporter._flush_task_updates()

        self.assertEqual(task.current_run_modules_done, 0.5)
        self.assertEqual(task.current_run_total_modules, 10)
        self.assertEqual(task.total_folders, 5)

    def test_folder_changes_for_same_index_are_batched_to_latest_state(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        reporter = TaskRunReporter({"task": task})
        batches = []
        reporter.task_updates_ready.connect(batches.append)

        reporter._on_folder_info(
            "task", {
                "index": 1,
                "name": "folder",
                "path": "C:/logs/folder",
                "modified_time": "",
            })
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "compress",
                    "action": "start",
                },
            })
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "compress",
                    "action": "done",
                },
            })

        self.assertEqual(task.folders[0].module_statuses["compress"].status,
                         "completed")
        reporter._flush_task_updates()

        folder_changes = batches[0]["task"]["folders"]
        self.assertEqual(len(folder_changes), 1)
        self.assertEqual(folder_changes[0][0], "added")
        self.assertEqual(folder_changes[0][1]["index"], 1)

    def test_folder_index_cache_rebuilds_after_folder_list_is_cleared(self):
        task = TaskInfo(task_id="task", config=TaskConfig())
        reporter = TaskRunReporter({"task": task})
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "name": "old",
                "path": "C:/logs/old",
                "modified_time": "",
            })
        task.folders = []
        reporter._on_folder_info(
            "task", {
                "index": 1,
                "module_update": {
                    "module_name": "compress",
                    "action": "start",
                },
            })

        self.assertEqual(task.folders, [])

    def test_stats_update_emits_refresh_signal_after_queued_write(self):
        reporter = TaskRunReporter({})
        update_thread_ids = []
        reporter.statistics_updated.connect(
            lambda: update_thread_ids.append(threading.get_ident()))
        module_stats = [{
            "module_name": "compress",
            "display_name": "Compressor",
            "success_count": 1,
        }]

        with patch(
                "src.controllers.task_run_reporter.StatisticsManager"
        ) as manager_class:
            worker = threading.Thread(
                target=lambda: reporter._runner_stats.emit("task",
                                                           module_stats))
            worker.start()
            worker.join()

            manager_class.return_value.record_run.assert_not_called()
            self.assertEqual(update_thread_ids, [])

            self.app.processEvents()

            manager_class.return_value.record_run.assert_called_once_with(
                module_name="compress",
                display_name="Compressor",
                success_count=1,
                failed_count=0,
                skipped_count=0,
                aborted_count=0,
            )

        self.assertEqual(update_thread_ids, [threading.get_ident()])

    def test_statistics_tab_refreshes_on_controller_update_signal(self):
        source = _StatisticsUpdateSource()
        theme_manager = SimpleNamespace(theme_changed=Mock())
        with patch("src.gui.content.statistics_tab.ModuleRegistry"), patch(
                "src.gui.content.statistics_tab.get_theme_manager",
                return_value=theme_manager), patch.object(
                    StatisticsTab,
                    "_get_installed_module_names",
                    return_value=set()), patch.object(
                        StatisticsTab, "_setup_ui"), patch.object(
                            StatisticsTab, "_load_data"), patch.object(
                                StatisticsTab, "_update_buttons"
                            ), patch.object(
                                StatisticsTab, "_equalize_action_buttons"):
            tab = StatisticsTab(source)

        try:
            with patch.object(tab, "_load_data") as load_data, patch.object(
                    tab, "_update_buttons") as update_buttons:
                source.statistics_updated.emit()

                load_data.assert_called_once_with()
                update_buttons.assert_called_once_with()
        finally:
            tab.close()
            tab.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


if __name__ == "__main__":
    unittest.main()
