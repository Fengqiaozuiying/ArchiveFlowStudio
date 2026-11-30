# src/controllers/task_run_reporter.py
"""接收任务运行回调并更新运行时任务数据。"""

from typing import Dict, Any, List, Optional

from PySide6.QtCore import QObject, Qt, Signal

from ..models.folder import FolderInfo
from ..models.task import TaskInfo
from ..models.statistics import StatisticsManager


class TaskRunReporter(QObject):
    """在所属 Qt 线程中处理 TaskRunner 的日志、进度及文件夹回调。"""

    task_log_received = Signal(str, str)
    task_tick_message = Signal(str, str, str, str)
    folder_added = Signal(str, dict)
    folder_updated = Signal(str, dict)
    task_progress_updated = Signal(str, int, int)
    task_module_progress = Signal(str, int, int)
    statistics_updated = Signal()
    task_notification_requested = Signal(str, str)

    _runner_log_message = Signal(str, str)
    _runner_folder_update = Signal(str, object)
    _runner_progress_update = Signal(str, int, int)
    _runner_module_progress = Signal(str, object)
    _runner_tick_message = Signal(str, str, str, str)
    _runner_stats = Signal(str, object)
    _runner_notification = Signal(str, str)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self._notifications_enabled = False
        self._runner_log_message.connect(self._on_log_received,
                                         Qt.ConnectionType.QueuedConnection)
        self._runner_folder_update.connect(self._on_folder_info,
                                           Qt.ConnectionType.QueuedConnection)
        self._runner_progress_update.connect(
            self._on_progress_update, Qt.ConnectionType.QueuedConnection)
        self._runner_module_progress.connect(
            self._on_module_progress, Qt.ConnectionType.QueuedConnection)
        self._runner_tick_message.connect(self._on_tick_message,
                                          Qt.ConnectionType.QueuedConnection)
        self._runner_stats.connect(self._on_task_stats,
                                   Qt.ConnectionType.QueuedConnection)
        self._runner_notification.connect(self._on_notification_requested,
                                          Qt.ConnectionType.QueuedConnection)

    def set_notifications_enabled(self, enabled: bool):
        self._notifications_enabled = enabled

    def notify_from_runner(self, title: str, message: str) -> bool:
        if not self._notifications_enabled:
            return False
        self._runner_notification.emit(title, message)
        return True

    def _on_notification_requested(self, title: str, message: str):
        if self._notifications_enabled:
            self.task_notification_requested.emit(title, message)

    def _on_log_received(self, task_id: str, message: str):
        if task_id in self.tasks:
            self.task_log_received.emit(task_id, message)

    def _on_module_progress(self, task_id: str, info: dict):
        task = self.tasks.get(task_id)
        if task is None:
            return

        if "folders_done" in info:
            task.processed_folders = info["folders_done"]
            task.total_folders = info.get("folders_total", task.total_folders)
        else:
            task.current_run_modules_done = info.get("modules_done", 0)
            task.current_run_total_modules = info.get("modules_total", 0)

        self.task_module_progress.emit(task_id, task.current_run_modules_done,
                                       task.current_run_total_modules)

    def _on_folder_info(self, task_id: str, folder_info: dict):
        task = self.tasks.get(task_id)
        if task is None:
            return

        offset = getattr(task, "_folder_offset", 0)
        module_update = folder_info.get("module_update")
        index = folder_info.get("index", 0) + offset

        if module_update is not None:
            self._apply_module_update(task, index, module_update)
            folder_info["index"] = index
            self.folder_updated.emit(task_id, folder_info)
            return

        folder_info["index"] = index
        folder = FolderInfo(index=index,
                            path=folder_info.get("path", ""),
                            name=folder_info.get("name", ""),
                            modified_time=folder_info.get("modified_time", ""))
        task.folders.append(folder)
        self.folder_added.emit(task_id, folder_info)

    def _apply_module_update(self, task: TaskInfo, folder_index: int,
                             module_update: dict):
        folder = next(
            (item for item in task.folders if item.index == folder_index),
            None)
        if folder is None:
            return

        module_name = module_update.get("module_name", "")
        action = module_update.get("action", "")
        error_message = module_update.get("error_message", "")

        if action == "start":
            task.current_file = folder.name or folder.path
            task.current_module = (module_update.get("display_name", "")
                                   or module_name)
            folder.set_module_running(module_name,
                                      module_update.get("display_name", ""))
        elif action == "done":
            folder.set_module_completed(module_name)
        elif action == "fail":
            folder.set_module_failed(module_name, error_message)
        elif action == "skip":
            folder.set_module_skipped(module_name, error_message)
        elif action == "skip_on_failure":
            folder.set_module_skipped_on_failure(module_name, error_message)
        elif action == "aborted":
            folder.set_module_aborted(module_name, error_message)
        elif action == "skip_after_interrupt":
            folder.set_module_skipped_after_interrupt(module_name,
                                                      error_message)

    def _on_progress_update(self, task_id: str, current: int, total: int):
        task = self.tasks.get(task_id)
        if task is None:
            return
        task.progress_total = total
        if total > 0:
            task.total_folders = total
        self.task_progress_updated.emit(task_id, current, total)

    def _on_tick_message(self,
                         task_id: str,
                         msg_type: str,
                         text: str,
                         color: str = ""):
        self.task_tick_message.emit(task_id, msg_type, text, color or "")

    def _on_task_stats(self, task_id: str, module_stats: List[Dict[str, Any]]):
        stats_mgr = StatisticsManager()
        updated = False
        for entry in module_stats:
            if not isinstance(entry, dict):
                continue
            stats_mgr.record_run(
                module_name=entry.get("module_name", ""),
                display_name=entry.get("display_name", ""),
                success_count=entry.get("success_count", 0),
                failed_count=entry.get("failed_count", 0),
                skipped_count=entry.get("skipped_count", 0),
                aborted_count=entry.get("aborted_count", 0),
            )
            updated = True
        if updated:
            self.statistics_updated.emit()
