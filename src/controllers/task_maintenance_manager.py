# src/controllers/task_maintenance_manager.py
"""任务注册、恢复、持久化及完成任务清理。"""

import copy
import threading
from datetime import datetime
from typing import Callable, Dict, Optional
import uuid

from PySide6.QtCore import QObject, Signal

from ..models.enums import TaskStatus
from ..models.settings import GlobalSettings
from ..models.task import TaskConfig, TaskInfo
from .task_group_manager import TaskGroupManager
from .task_store import TaskStore


class TaskMaintenanceManager(QObject):
    """管理任务对象注册及其配置文件生命周期。"""

    task_added = Signal(str)
    task_removed = Signal(str)
    task_status_changed = Signal(str, TaskStatus)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 task_store: TaskStore,
                 group_manager: TaskGroupManager,
                 get_global_settings: Callable[[], GlobalSettings],
                 load_loop_state: Callable[[], Dict[str, object]],
                 schedule_restored_loop: Callable[[str], None],
                 save_loop_state: Callable[[], None],
                 lock: Optional[threading.Lock] = None,
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self._task_store = task_store
        self._group_manager = group_manager
        self._get_global_settings = get_global_settings
        self._load_loop_state = load_loop_state
        self._schedule_restored_loop = schedule_restored_loop
        self._save_loop_state = save_loop_state
        self._lock = lock or threading.Lock()

    def add_task(self,
                 config: TaskConfig,
                 group_id: Optional[str] = None) -> str:
        config.group_id = self._group_manager.resolve_group_id(
            group_id if group_id is not None else config.group_id)
        return self._register_task(config, persist=True)

    def _register_task(self, config: TaskConfig, persist: bool) -> str:
        task_id = config.task_id or ("t_" + str(uuid.uuid4())[:8])
        config.task_id = task_id

        task = TaskInfo(task_id=task_id,
                        config=config,
                        machine_name=config.machine_name,
                        status=TaskStatus.IDLE,
                        start_time=None)
        with self._lock:
            self.tasks[task_id] = task

        self._group_manager.add_task(task_id, config.group_id, persist=persist)
        self.task_added.emit(task_id)
        self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        return task_id

    def save_task(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task or not task.config.task_name:
            return False
        return self._task_store.save_config(task_id, task.config)

    def delete_task_file(self, task_name: str):
        self._task_store.delete_config(task_name)

    def rename_task(self, task_id: str, new_name: str) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        old_name = task.config.task_name
        if old_name == new_name:
            return False
        task.config.task_name = new_name
        self.save_task(task_id)
        self.delete_task_file(old_name)
        return True

    def clone_task(self, task_id: str) -> Optional[str]:
        task = self.tasks.get(task_id)
        if not task:
            return None

        config = copy.deepcopy(task.config)
        config.task_name = self._next_duplicate_name(config.task_name)
        config.task_id = ""
        config.last_run_end_time = None
        clone_id = self.add_task(config, group_id=task.config.group_id)
        if clone_id:
            self.cleanup_old_completed_tasks()
            self.save_task(clone_id)
        return clone_id

    def _next_duplicate_name(self, original: str) -> str:
        existing_names = {
            task.config.task_name
            for task in self.tasks.values()
        }
        index = 1
        while f"{original} ({index})" in existing_names:
            index += 1
        return f"{original} ({index})"

    def load_saved_tasks(self):
        loop_state = self._load_loop_state()
        existing_names = {
            task.config.task_name
            for task in self.tasks.values()
        }

        for config in self._task_store.load_configs():
            if config.task_name in existing_names:
                continue
            task_id = self._register_task(config, persist=False)
            existing_names.add(config.task_name)
            if config.last_run_end_time:
                try:
                    self.tasks[task_id].end_time = datetime.fromisoformat(
                        config.last_run_end_time)
                except (ValueError, TypeError):
                    pass

            loop_entry = loop_state.get(config.task_name)
            if loop_entry:
                if isinstance(loop_entry, dict):
                    self.tasks[task_id].loop_enabled = bool(
                        loop_entry.get("enabled"))
                    saved_interval = loop_entry.get("interval")
                    if saved_interval:
                        config.schedule_time = int(saved_interval)
                else:
                    self.tasks[task_id].loop_enabled = True
                if self.tasks[task_id].loop_enabled:
                    self._schedule_restored_loop(task_id)

        self.cleanup_old_completed_tasks()

    def cleanup_old_completed_tasks(self):
        settings = self._get_global_settings()
        configured_limit = getattr(settings, "max_completed_tasks", 10)
        max_count = max(
            0, int(10 if configured_limit is None else configured_limit))
        if max_count <= 0:
            return

        removable = [
            (task_id, task) for task_id, task in self.tasks.items()
            if task.status.is_finished() or (
                task.end_time is not None and not task.status.is_active())
        ]
        if len(removable) <= max_count:
            return

        removable.sort(key=lambda item: item[1].end_time or item[1].start_time
                       or datetime.min)

        to_remove = removable[:len(removable) - max_count]
        for task_id, task in to_remove:
            with self._lock:
                self.tasks.pop(task_id, None)
            self._group_manager.remove_task(task_id, task.config.group_id)
            self.delete_task_file(task.config.task_name)
            self.task_removed.emit(task_id)
        self._save_loop_state()
