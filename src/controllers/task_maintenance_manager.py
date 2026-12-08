# src/controllers/task_maintenance_manager.py
"""任务注册、恢复和持久化。"""

import copy
import json
import logging
from datetime import datetime
from pathlib import Path
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from PySide6.QtCore import QObject, Signal

from ..models.enums import TaskStatus
from ..models.group import DEFAULT_GROUP_ID
from ..models.task import ImportResult, TaskConfig, TaskInfo
from ..utils.user_operation_logger import operation_logger
from .task_group_manager import TaskGroupManager
from .task_store import TaskStore

_logger = logging.getLogger(__name__)


class TaskMaintenanceManager(QObject):
    """管理任务对象注册、恢复及配置持久化。"""

    task_added = Signal(str)
    task_removed = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_settings_updated = Signal(str)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 task_store: TaskStore,
                 group_manager: TaskGroupManager,
                 load_loop_state: Callable[[], Dict[str, object]],
                 schedule_restored_loop: Callable[[str], None],
                 lock: Optional[threading.Lock] = None,
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self._task_store = task_store
        self._group_manager = group_manager
        self._load_loop_state = load_loop_state
        self._schedule_restored_loop = schedule_restored_loop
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
        clone_id = self.add_task(config, group_id=task.config.group_id)
        if clone_id:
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

    def next_duplicate_name(self, original: str) -> str:
        return self._next_duplicate_name(original)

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

            loop_entry = loop_state.get(config.task_name)
            if loop_entry:
                if isinstance(loop_entry, dict):
                    self.tasks[task_id].loop_enabled = bool(
                        loop_entry.get("enabled"))
                else:
                    self.tasks[task_id].loop_enabled = True
                if self.tasks[task_id].loop_enabled:
                    self._schedule_restored_loop(task_id)

    # ==================================================================
    # 导入 / 导出
    # ==================================================================

    def export_task(self, task_id: str, file_path: str | Path) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            _logger.warning("导出任务失败: 未找到任务 %s", task_id)
            return False
        path = Path(file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "export_type": "archiveflow_task",
                "schema_version": 1,
                "exported_at": datetime.now().isoformat(),
                "task": task.config.to_dict(),
            }
            with path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            operation_logger.log_task(task_id, "导出任务", f"path={path}")
            return True
        except Exception as exc:
            _logger.error("导出任务失败 %s: %s", path, exc)
            return False

    def export_group(self, group_id: str, file_path: str | Path) -> bool:
        group = self._group_manager.groups.get(group_id)
        if not group:
            _logger.warning("导出分组失败: 未找到分组 %s", group_id)
            return False
        path = Path(file_path)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            order = self._group_manager.get_task_order(group_id)
            tasks_data = []
            for tid in order:
                t = self.tasks.get(tid)
                if t:
                    tasks_data.append(t.config.to_dict())
            for tid, t in self.tasks.items():
                if t.config.group_id == group_id and tid not in order:
                    tasks_data.append(t.config.to_dict())

            data = {
                "export_type": "archiveflow_group",
                "schema_version": 1,
                "exported_at": datetime.now().isoformat(),
                "group": group.to_dict(),
                "tasks": tasks_data,
            }
            with path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            operation_logger.log(
                f"导出分组 — id={group_id}, name={group.name}, tasks_count={len(tasks_data)}, path={path}"
            )
            return True
        except Exception as exc:
            _logger.error("导出分组失败 %s: %s", path, exc)
            return False

    @staticmethod
    def _parse_import_payload(data: Any) -> Tuple[Optional[dict], List[dict]]:
        if isinstance(data, list):
            return None, [item for item in data if isinstance(item, dict)]
        if not isinstance(data, dict):
            raise TypeError("导入数据必须是 JSON 对象或列表")

        export_type = data.get("export_type")
        if export_type == "archiveflow_group" or ("group" in data and "tasks" in data):
            group_dict = data.get("group")
            raw_tasks = data.get("tasks", [])
            tasks_list = [t for t in raw_tasks if isinstance(t, dict)] if isinstance(raw_tasks, list) else []
            return group_dict if isinstance(group_dict, dict) else None, tasks_list
        if export_type == "archiveflow_task" or "task" in data:
            task_dict = data.get("task")
            if isinstance(task_dict, dict):
                return None, [task_dict]
            raise ValueError("单任务配置数据缺少有效的 'task' 对象")
        if "task_name" in data:
            # 直接为纯 TaskConfig 字典
            return None, [data]
        if "tasks" in data and isinstance(data["tasks"], list):
            group_dict = data.get("group")
            return group_dict if isinstance(group_dict, dict) else None, [
                t for t in data["tasks"] if isinstance(t, dict)
            ]

        raise ValueError("无法识别的配置格式，未找到任务或分组数据")

    def preview_import_conflicts(self, file_path: str | Path) -> List[str]:
        path = Path(file_path)
        if not path.exists():
            return []
        try:
            content = path.read_text(encoding="utf-8")
            data = json.loads(content)
            _, task_datas = self._parse_import_payload(data)
        except Exception:
            return []

        existing_names = {t.config.task_name for t in self.tasks.values()}
        conflicts = []
        for item in task_datas:
            if isinstance(item, dict):
                name = item.get("task_name")
                if name and name in existing_names and name not in conflicts:
                    conflicts.append(name)
        return conflicts

    def import_tasks_from_dict(
        self,
        data: Any,
        conflict_policy: str = "rename",
        target_group_id: Optional[str] = None,
    ) -> ImportResult:
        if conflict_policy not in ("rename", "overwrite", "skip"):
            raise ValueError(
                f"未知的冲突策略: {conflict_policy!r}，可选策略为: 'rename', 'overwrite', 'skip'"
            )

        result = ImportResult()
        try:
            group_data, task_datas = self._parse_import_payload(data)
        except Exception as exc:
            result.success = False
            result.errors.append(f"解析配置内容失败: {exc}")
            return result

        if not task_datas and group_data is None:
            result.success = False
            result.errors.append("未在导入数据中找到任何任务或分组配置")
            return result

        effective_group_id: Optional[str] = None
        if target_group_id is not None:
            effective_group_id = self._group_manager.resolve_group_id(target_group_id)
        elif group_data is not None:
            grp_name = str(group_data.get("name", "")).strip()
            grp_id = group_data.get("group_id", "")
            if grp_id == DEFAULT_GROUP_ID or grp_name == "默认组":
                effective_group_id = DEFAULT_GROUP_ID
            elif grp_name:
                existing_gid = None
                for gid, grp in self._group_manager.groups.items():
                    if grp.name == grp_name:
                        existing_gid = gid
                        break
                if existing_gid:
                    effective_group_id = existing_gid
                else:
                    effective_group_id = self._group_manager.create_group(grp_name)
                    result.imported_group_ids.append(effective_group_id)

        for item in task_datas:
            try:
                config = TaskConfig.from_dict(item)
            except Exception as exc:
                result.errors.append(
                    f"解析任务配置 '{item.get('task_name', '未知')}' 失败: {exc}"
                )
                continue

            target_gid = (
                effective_group_id
                if effective_group_id is not None
                else self._group_manager.resolve_group_id(config.group_id)
            )

            existing_task: Optional[TaskInfo] = None
            for t in self.tasks.values():
                if t.config.task_name == config.task_name:
                    existing_task = t
                    break

            imported_id: Optional[str] = None
            if existing_task is not None:
                if conflict_policy == "skip":
                    result.skipped_tasks.append(config.task_name)
                    continue
                elif conflict_policy == "overwrite":
                    if existing_task.status.is_active() or existing_task.status.is_queued():
                        result.errors.append(
                            f"任务 '{config.task_name}' 正在运行或处于活动状态，无法覆盖"
                        )
                        continue

                    config.task_id = existing_task.task_id
                    config.group_id = target_gid
                    if existing_task.config.group_id != target_gid:
                        self._group_manager.move_task_to_group(
                            existing_task.task_id, target_gid
                        )
                    existing_task.config = config
                    self.save_task(existing_task.task_id)
                    self.task_settings_updated.emit(existing_task.task_id)
                    result.overwritten_tasks.append(config.task_name)
                    imported_id = existing_task.task_id
                elif conflict_policy == "rename":
                    orig_name = config.task_name
                    new_name = self._next_duplicate_name(orig_name)
                    config.task_name = new_name
                    config.task_id = ""
                    new_id = self.add_task(config, group_id=target_gid)
                    self.save_task(new_id)
                    result.renamed_tasks[orig_name] = new_name
                    imported_id = new_id
            else:
                if not config.task_id or config.task_id in self.tasks:
                    config.task_id = ""
                new_id = self.add_task(config, group_id=target_gid)
                self.save_task(new_id)
                imported_id = new_id

            if imported_id:
                result.imported_task_ids.append(imported_id)

            # 路径可用性校验
            path_exists = False
            dir_str = config.directory.strip() if isinstance(config.directory, str) else ""
            try:
                if dir_str and Path(dir_str).exists():
                    path_exists = True
            except (OSError, ValueError):
                path_exists = False

            if not path_exists:
                dir_display = dir_str if dir_str else "<未配置>"
                result.invalid_path_warnings.append(
                    f"任务 '{config.task_name}' 的源目录在当前系统不存在: '{dir_display}'"
                )

        if result.errors and not result.imported_task_ids and not result.skipped_tasks:
            result.success = False
        else:
            result.success = True

        return result

    def import_tasks_from_file(
        self,
        file_path: str | Path,
        conflict_policy: str = "rename",
        target_group_id: Optional[str] = None,
    ) -> ImportResult:
        path = Path(file_path)
        result = ImportResult()
        if not path.exists():
            result.success = False
            result.errors.append(f"配置文件不存在: {path}")
            return result
        try:
            content = path.read_text(encoding="utf-8")
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            result.success = False
            result.errors.append(f"JSON 格式解析失败: {exc}")
            return result
        except Exception as exc:
            result.success = False
            result.errors.append(f"读取文件失败: {exc}")
            return result

        return self.import_tasks_from_dict(data, conflict_policy, target_group_id)

