# src/controllers/task_group_manager.py
"""任务分组管理与持久化。"""

import json
import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QObject, Signal

from ..models.enums import TaskStatus
from ..models.group import (DEFAULT_GROUP_ID, SORT_MODE_CREATED,
                            SORT_MODE_NAME, SORT_MODE_STATUS, SORT_MODES,
                            TaskGroup, new_group_id)
from ..models.task import TaskInfo
from ..utils.path_utils import GROUPS_PATH
from ..utils.user_operation_logger import operation_logger

_logger = logging.getLogger(__name__)

# 组内按状态排序时使用的顺序（运行中的排在前面）
STATUS_SORT_ORDER = [
    TaskStatus.RUNNING,
    TaskStatus.PAUSING,
    TaskStatus.STOPPING,
    TaskStatus.PENDING,
    TaskStatus.QUEUED,
    TaskStatus.WAITING_RESUME,
    TaskStatus.COUNTDOWN,
    TaskStatus.COMPLETED,
    TaskStatus.IDLE,
    TaskStatus.FAILED,
    TaskStatus.INTERRUPTED,
]


class TaskGroupManager(QObject):
    """管理分组、分组内任务顺序及对应持久化。"""

    groups_changed = Signal()
    group_renamed = Signal(str)
    group_collapsed_changed = Signal(str)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 save_task: Callable[[str], bool],
                 path: Path = GROUPS_PATH,
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self._save_task = save_task
        self._path = path
        self.groups: Dict[str, TaskGroup] = {}
        self._group_order: List[str] = []

    def load(self):
        loaded = False
        try:
            if self._path.exists():
                loaded = self._read_groups(self._path)
        except Exception as e:
            _logger.warning("_load_groups 加载失败: %s, 尝试从备份恢复", e)

        if not loaded:
            backup = self._path.with_suffix(self._path.suffix + ".bak")
            if backup.exists():
                try:
                    loaded = self._read_groups(backup)
                    if loaded:
                        try:
                            shutil.copy2(backup, self._path)
                        except Exception:
                            pass
                except Exception as e:
                    _logger.warning("_load_groups 备份也加载失败: %s", e)

        if DEFAULT_GROUP_ID not in self.groups:
            self.groups[DEFAULT_GROUP_ID] = TaskGroup(
                group_id=DEFAULT_GROUP_ID, name="默认组")

    def _read_groups(self, path: Path) -> bool:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        if isinstance(data, list):
            entries = data
        elif isinstance(data, dict) and "groups" in data:
            entries = data["groups"]
        else:
            return False
        for entry in entries:
            group = TaskGroup.from_dict(entry)
            self.groups[group.group_id] = group
        return True

    def save(self):
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            data = [group.to_dict() for group in self.groups.values()]
            if self._path.exists():
                try:
                    shutil.copy2(
                        self._path,
                        self._path.with_suffix(self._path.suffix + ".bak"))
                except Exception:
                    pass
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(self._path),
                                            suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as file:
                    json.dump(data, file, ensure_ascii=False, indent=2)
                os.replace(tmp_path, self._path)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                raise
        except Exception as e:
            _logger.error("_save_groups 保存失败: %s", e)

    def resolve_group_id(self, group_id: Optional[str]) -> str:
        return group_id if group_id in self.groups else DEFAULT_GROUP_ID

    def add_task(self,
                 task_id: str,
                 group_id: Optional[str],
                 persist: bool = True) -> str:
        group_id = self.resolve_group_id(group_id)
        group = self.groups[group_id]
        if task_id not in group.task_order:
            group.task_order.append(task_id)
        if persist:
            self.save()
        return group_id

    def remove_task(self, task_id: str, group_id: Optional[str]):
        group = self.groups.get(group_id) if group_id else None
        if group is None:
            return
        try:
            group.task_order.remove(task_id)
        except ValueError:
            pass
        self.save()

    def rebuild_task_orders(self):
        for group_id, group in self.groups.items():
            valid_tasks = [
                task_id for task_id in group.task_order
                if task_id in self.tasks
                and self.tasks[task_id].config.group_id == group_id
            ]
            extra_tasks = [
                task_id for task_id, task in self.tasks.items() if
                task.config.group_id == group_id and task_id not in valid_tasks
            ]
            group.task_order = valid_tasks + extra_tasks

        for task_id, task in self.tasks.items():
            if task.config.group_id not in self.groups:
                task.config.group_id = DEFAULT_GROUP_ID
                if task_id not in self.groups[DEFAULT_GROUP_ID].task_order:
                    self.groups[DEFAULT_GROUP_ID].task_order.append(task_id)

        self.save()

    def create_group(self, name: str) -> str:
        group_id = new_group_id()
        while group_id in self.groups:
            group_id = new_group_id()
        self.groups[group_id] = TaskGroup(group_id=group_id, name=name)
        self.save()
        self.groups_changed.emit()
        operation_logger.log(f"创建分组 — name={name}, id={group_id}")
        return group_id

    def rename_group(self, group_id: str, new_name: str) -> bool:
        if group_id not in self.groups or not new_name.strip():
            return False
        old_name = self.groups[group_id].name
        self.groups[group_id].name = new_name.strip()
        self.save()
        self.group_renamed.emit(group_id)
        operation_logger.log(
            f"重命名分组 — id={group_id}, {old_name} → {new_name.strip()}")
        return True

    def delete_group(self, group_id: str) -> bool:
        if group_id == DEFAULT_GROUP_ID or group_id not in self.groups:
            return False

        group = self.groups[group_id]
        group_name = group.name
        task_count = len(group.task_order)
        default_group = self.groups[DEFAULT_GROUP_ID]
        for task_id in list(group.task_order):
            task = self.tasks.get(task_id)
            if task is None:
                continue
            task.config.group_id = DEFAULT_GROUP_ID
            if task_id not in default_group.task_order:
                default_group.task_order.append(task_id)

        del self.groups[group_id]
        self.save()
        self.groups_changed.emit()
        operation_logger.log(f"删除分组 — id={group_id}, name={group_name}, "
                             f"迁移任务数={task_count}")
        return True

    def toggle_group_collapsed(self, group_id: str) -> bool:
        group = self.groups.get(group_id)
        if group is None:
            return False
        group.collapsed = not group.collapsed
        self.save()
        self.group_collapsed_changed.emit(group_id)
        return True

    def move_task_to_group(self, task_id: str, target_group_id: str) -> bool:
        task = self.tasks.get(task_id)
        target_group = self.groups.get(target_group_id)
        if task is None or target_group is None:
            return False

        old_group_id = task.config.group_id
        if old_group_id == target_group_id:
            return False

        old_group = self.groups.get(old_group_id)
        if old_group is not None:
            try:
                old_group.task_order.remove(task_id)
            except ValueError:
                pass

        task.config.group_id = target_group_id
        target_group.task_order.append(task_id)
        self.save()
        self._save_task(task_id)
        self.groups_changed.emit()
        return True

    def reorder_tasks(self, group_id: str, new_order: List[str]) -> bool:
        group = self.groups.get(group_id)
        if group is None or set(group.task_order) != set(new_order):
            return False
        group.task_order = list(new_order)
        self.save()
        self.groups_changed.emit()
        return True

    def reorder_groups(self, new_order: List[str]) -> bool:
        if set(new_order) != set(self.groups):
            return False
        # 必须原地更新，保证 TaskController.groups 仍指向同一字典对象
        reordered = {gid: self.groups[gid] for gid in new_order}
        self.groups.clear()
        self.groups.update(reordered)
        self._group_order = list(new_order)
        self.save()
        self.groups_changed.emit()
        return True

    def sort_group_tasks(self, group_id: str, sort_mode: str) -> bool:
        group = self.groups.get(group_id)
        if group is None or sort_mode not in SORT_MODES:
            return False
        group.task_order = self._sorted_task_order(group, sort_mode)
        self.save()
        self.groups_changed.emit()
        return True

    def move_task(self, task_id: str, group_id: str, direction: int) -> bool:
        """在组内上下移动任务。"""
        group = self.groups.get(group_id)
        if group is None:
            return False
        try:
            idx = group.task_order.index(task_id)
        except ValueError:
            return False
        new_idx = idx + direction
        if new_idx < 0 or new_idx >= len(group.task_order):
            return False
        group.task_order[idx], group.task_order[new_idx] = (
            group.task_order[new_idx], group.task_order[idx])
        self.save()
        self.groups_changed.emit()
        return True

    def _sorted_task_order(self, group: TaskGroup,
                           sort_mode: str) -> List[str]:
        valid = [tid for tid in group.task_order if tid in self.tasks]
        invalid = [tid for tid in group.task_order if tid not in self.tasks]

        def name_key(tid: str):
            return self.tasks[tid].config.task_name.lower()

        def created_key(tid: str):
            return self.tasks[tid].created_at

        def status_key(tid: str):
            status = self.tasks[tid].status
            try:
                idx = STATUS_SORT_ORDER.index(status)
            except ValueError:
                idx = len(STATUS_SORT_ORDER)
            return (idx, self.tasks[tid].config.task_name.lower())

        if sort_mode == SORT_MODE_NAME:
            valid.sort(key=name_key)
        elif sort_mode == SORT_MODE_CREATED:
            valid.sort(key=created_key)
        elif sort_mode == SORT_MODE_STATUS:
            valid.sort(key=status_key)
        return valid + invalid

    def get_group(self, group_id: str) -> Optional[TaskGroup]:
        return self.groups.get(group_id)

    def get_all_groups(self) -> Dict[str, TaskGroup]:
        return self.groups.copy()

    def get_task_order(self, group_id: str) -> List[str]:
        group = self.groups.get(group_id)
        if group is None:
            return []
        return [
            task_id for task_id in group.task_order if task_id in self.tasks
        ]
