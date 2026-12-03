# src/controllers/task_run_reporter.py
"""接收任务运行回调并更新运行时任务数据。"""

import threading
from typing import Dict, Any, List, Optional

from PySide6.QtCore import QObject, Qt, QTimer, Signal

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
    task_updates_ready = Signal(object)
    statistics_updated = Signal()
    task_notification_requested = Signal(str, str)

    _runner_log_message = Signal(str, str)
    _runner_folder_update = Signal(str, object)
    _runner_progress_wakeup = Signal()
    _runner_tick_message = Signal(str, str, str, str)
    _runner_stats = Signal(str, object)
    _runner_notification = Signal(str, str)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self._preflight_logs: Dict[str, List[str]] = {}
        self._folder_indexes: Dict[str, Dict[int, int]] = {}
        self._folder_index_generations: Dict[str, tuple[object, int, object]] = {}
        self._pending_task_updates: Dict[str, Dict[str, Any]] = {}
        self._progress_lock = threading.Lock()
        self._pending_progress: Dict[str, tuple[int, int]] = {}
        self._pending_module_progress: Dict[str, dict] = {}
        self._pending_folder_progress: Dict[str, dict] = {}
        self._progress_wakeup_pending = False
        self._update_timer = QTimer(self)
        self._update_timer.setSingleShot(True)
        self._update_timer.setInterval(33)
        self._update_timer.timeout.connect(self._flush_task_updates)
        self._runner_progress_wakeup.connect(
            self._on_progress_wakeup, Qt.ConnectionType.QueuedConnection)
        self._notifications_enabled = False
        self._runner_log_message.connect(self._on_log_received,
                                         Qt.ConnectionType.QueuedConnection)
        self._runner_folder_update.connect(self._on_folder_info,
                                           Qt.ConnectionType.QueuedConnection)
        self._runner_tick_message.connect(self._on_tick_message,
                                          Qt.ConnectionType.QueuedConnection)
        self._runner_stats.connect(self._on_task_stats,
                                   Qt.ConnectionType.QueuedConnection)
        self._runner_notification.connect(self._on_notification_requested,
                                          Qt.ConnectionType.QueuedConnection)

    def set_notifications_enabled(self, enabled: bool):
        self._notifications_enabled = enabled

    def queue_progress_from_runner(self, task_id: str, current: int,
                                   total: int):
        """只保留最新进度，并将跨线程唤醒合并为一个待处理事件。"""
        should_wake = False
        with self._progress_lock:
            self._pending_progress[task_id] = (current, total)
            if not self._progress_wakeup_pending:
                self._progress_wakeup_pending = True
                should_wake = True
        if should_wake:
            self._runner_progress_wakeup.emit()

    def queue_module_progress_from_runner(self, task_id: str, info: dict):
        should_wake = False
        with self._progress_lock:
            pending = (self._pending_folder_progress
                       if "folders_done" in info else
                       self._pending_module_progress)
            pending[task_id] = dict(info)
            if not self._progress_wakeup_pending:
                self._progress_wakeup_pending = True
                should_wake = True
        if should_wake:
            self._runner_progress_wakeup.emit()

    def _on_progress_wakeup(self):
        if not self._update_timer.isActive():
            self._update_timer.start()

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

    def report_task_log(self, task_id: str, message: str):
        """Publish a controller-side message to the task's live run log."""
        if task_id not in self.tasks:
            return
        self._preflight_logs.setdefault(task_id, []).append(message)
        self._preflight_logs[task_id] = self._preflight_logs[task_id][-50:]
        self._on_log_received(task_id, message)

    def preflight_logs(self, task_id: str) -> List[str]:
        return list(self._preflight_logs.get(task_id, []))

    def clear_preflight_logs(self, task_id: str):
        self._preflight_logs.pop(task_id, None)

    def _on_module_progress(self, task_id: str, info: dict):
        task = self.tasks.get(task_id)
        if task is None:
            return

        if "folders_done" in info:
            task.processed_folders = info["folders_done"]
            task.total_folders = info.get("folders_total", task.total_folders)
            self._queue_task_update(task_id, "progress")
        else:
            task.current_run_modules_done = info.get("modules_done", 0)
            task.current_run_total_modules = info.get("modules_total", 0)
            self._queue_task_update(
                task_id, "module_progress",
                (task.current_run_modules_done,
                 task.current_run_total_modules))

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
            self._apply_module_update(task_id, task, index, module_update)
            folder_info["index"] = index
            self.folder_updated.emit(task_id, folder_info)
            self._queue_task_update(task_id, "task_info")
            self._queue_task_update(task_id, "folder_updated", folder_info)
            return

        folder_indexes = self._folder_index(task_id, task)
        folder_info["index"] = index
        folder = FolderInfo(index=index,
                            path=folder_info.get("path", ""),
                            name=folder_info.get("name", ""),
                            modified_time=folder_info.get("modified_time", ""))
        task.folders.append(folder)
        folder_indexes[index] = len(task.folders) - 1
        self.folder_added.emit(task_id, folder_info)
        self._queue_task_update(task_id, "folder_added", folder_info)

    def _folder_index(self, task_id: str,
                      task: TaskInfo) -> Dict[int, int]:
        offset = getattr(task, "_folder_offset", 0)
        generation = (task.start_time, offset, task.folders)
        previous = self._folder_index_generations.get(task_id)
        if (previous is None or previous[0] is not task.start_time
                or previous[1] != offset or previous[2] is not task.folders):
            self._folder_indexes[task_id] = {
                folder.index: position
                for position, folder in enumerate(task.folders)
            }
            self._folder_index_generations[task_id] = generation
        return self._folder_indexes[task_id]

    def _apply_module_update(self, task_id: str, task: TaskInfo,
                             folder_index: int,
                             module_update: dict):
        folder_indexes = self._folder_index(task_id, task)
        position = folder_indexes.get(folder_index)
        folder = (task.folders[position]
                  if position is not None and position < len(task.folders) and
                  task.folders[position].index == folder_index else None)
        if folder is None:
            for position, item in enumerate(task.folders):
                if item.index == folder_index:
                    folder = item
                    folder_indexes[folder_index] = position
                    break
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
        self._queue_task_update(task_id, "progress", (current, total))

    def _queue_task_update(self,
                           task_id: str,
                           change: str,
                           payload: Any = None):
        pending = self._pending_task_updates.setdefault(
            task_id, {
                "changes": set(),
                "folders": {},
            })
        pending["changes"].add(change)

        if change in ("progress", "module_progress"):
            if payload is not None:
                pending[change] = payload
        elif change in ("folder_added", "folder_updated"):
            folder_info = dict(payload)
            index = folder_info.get("index")
            existing = pending["folders"].get(index)
            kind = ("added" if change == "folder_added"
                    or (existing and existing[0] == "added") else "updated")
            pending["folders"][index] = (kind, folder_info)
            pending["changes"].add("folders")
            if change == "folder_added":
                pending["changes"].add("progress")

        if not self._update_timer.isActive():
            self._update_timer.start()

    def _flush_task_updates(self):
        if self._update_timer.isActive():
            self._update_timer.stop()

        with self._progress_lock:
            pending_progress = self._pending_progress
            pending_module_progress = self._pending_module_progress
            pending_folder_progress = self._pending_folder_progress
            self._pending_progress = {}
            self._pending_module_progress = {}
            self._pending_folder_progress = {}
            self._progress_wakeup_pending = False

        for task_id, (current, total) in pending_progress.items():
            self._on_progress_update(task_id, current, total)
        for task_id, info in pending_module_progress.items():
            self._on_module_progress(task_id, info)
        for task_id, info in pending_folder_progress.items():
            self._on_module_progress(task_id, info)

        if self._update_timer.isActive():
            self._update_timer.stop()
        if not self._pending_task_updates:
            return

        pending = self._pending_task_updates
        self._pending_task_updates = {}
        batch = {}
        for task_id, update in pending.items():
            entry = {
                "changes": frozenset(update["changes"]),
            }
            for key in ("progress", "module_progress"):
                if key in update:
                    entry[key] = update[key]
            folders = update["folders"]
            if folders:
                entry["folders"] = list(folders.values())
            batch[task_id] = entry

        self.task_updates_ready.emit(batch)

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
