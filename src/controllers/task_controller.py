# src/controllers/task_controller.py
"""
任务控制器 - 管理所有任务的创建、运行、监控和销毁
"""

import uuid
import threading
import time
import os
import json
from typing import Dict, Optional, List
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from ..models.task import TaskInfo, TaskConfig, TaskStatus, FolderInfo, TaskMode
from ..models.settings import GlobalSettings
from ..utils.path_utils import get_config_path
from .task_runner import TaskRunner
from ..core.core_Modules import ModuleRegistry


class TaskController(QObject):
    """任务控制器 - 管理所有任务"""

    task_added = Signal(str)
    task_removed = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_progress_updated = Signal(str, int, int)
    task_log_received = Signal(str, str)
    task_tick_message = Signal(str, str, str, str)
    folder_added = Signal(str, dict)
    folder_updated = Signal(str, dict)
    task_settings_updated = Signal(str)

    def __init__(self, config_path: str):
        super().__init__()
        self.config_path = config_path
        self.tasks: Dict[str, TaskInfo] = {}
        self.runners: Dict[str, TaskRunner] = {}
        self._schedule_timers: Dict[str, threading.Timer] = {}
        self._lock = threading.Lock()
        self._machines_cache = None
        self._is_cleaning = False
        self._global_settings: Optional[GlobalSettings] = None

        self._load_global_settings()
        self._load_saved_tasks()

    # ==================================================================
    # 任务增删
    # ==================================================================

    def add_task(self, config: TaskConfig) -> str:
        """添加任务为 IDLE 状态"""
        return self._add_idle_task(config)

    def start_task(self, task_id: str) -> bool:
        """从 IDLE/PAUSED 启动任务"""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if task.status == TaskStatus.PAUSED:
            return self.resume_task(task_id)
        self._cancel_schedule(task_id)

        if not self._validate_task_config(task.config):
            return False

        task.status = TaskStatus.PENDING
        task.start_time = datetime.now()
        task.running_config = task.config.clone()
        task._folder_offset = len(task.folders)
        self.task_status_changed.emit(task_id, TaskStatus.PENDING)

        runner = TaskRunner(task_config=task.config,
                            task_id=task_id,
                            status_callback=self._on_status_change,
                            log_callback=self._on_log_received,
                            folder_callback=self._on_folder_info,
                            progress_callback=self._on_progress_update,
                            tick_callback=self._on_tick_message)

        self.runners[task_id] = runner
        thread = threading.Thread(target=runner.run, daemon=True)
        thread.start()

        return True

    def stop_task(self, task_id: str) -> bool:
        """停止任务"""
        self._cancel_schedule(task_id)
        if task_id in self.runners:
            self.runners[task_id].stop()
            return True
        return False

    def pause_task(self, task_id: str) -> bool:
        """暂停任务"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.RUNNING:
            return False
        return runner.pause()

    def resume_task(self, task_id: str) -> bool:
        """继续暂停任务"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.PAUSED:
            return False
        return runner.resume()

    def remove_task(self, task_id: str) -> bool:
        """移除任务"""
        if task_id in self.tasks:
            self._cancel_schedule(task_id)
            task_name = self.tasks[task_id].config.task_name
            with self._lock:
                del self.tasks[task_id]
            if task_id in self.runners:
                self.runners[task_id].stop()
                del self.runners[task_id]
            self._delete_task_file(task_name)
            self.task_removed.emit(task_id)
            return True
        return False

    def update_task_settings(self, task_id: str, config: TaskConfig) -> bool:
        """更新任务设置"""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        task.config = config

        if task_id in self.runners:
            self.runners[task_id].update_config(config)

        self.task_settings_updated.emit(task_id)
        return True

    def clear_completed_tasks(self) -> int:
        """清除已完成任务"""
        completed = self.get_completed_tasks()
        for task_id in list(completed.keys()):
            self.remove_task(task_id)
        return len(completed)

    # ==================================================================
    # 任务查询
    # ==================================================================

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> Dict[str, TaskInfo]:
        return self.tasks.copy()

    def get_active_tasks(self) -> Dict[str, TaskInfo]:
        return {
            tid: task
            for tid, task in self.tasks.items() if task.status in
            [TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.PAUSED]
        }

    def get_completed_tasks(self) -> Dict[str, TaskInfo]:
        return {
            tid: task
            for tid, task in self.tasks.items() if task.status in
            [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.INTERRUPTED]
        }

    def get_task_count(self) -> int:
        return len(self.tasks)

    def get_active_count(self) -> int:
        return len(self.get_active_tasks())

    def get_completed_count(self) -> int:
        return len(self.get_completed_tasks())

    # ==================================================================
    # 持久化
    # ==================================================================

    def save_task(self, task_id: str) -> bool:
        """将任务配置保存到 tasks/ 目录。"""
        task = self.tasks.get(task_id)
        if not task or not task.config.task_name:
            return False

        task_dir = get_config_path("tasks").parent / "tasks"
        task_dir.mkdir(parents=True, exist_ok=True)
        task_path = task_dir / f"{self._safe_task_filename(task.config.task_name)}.json"
        try:
            task_path.write_text(json.dumps(task.config.to_dict(),
                                            ensure_ascii=False,
                                            indent=2),
                                 encoding="utf-8")
            return True
        except (OSError, TypeError, ValueError) as error:
            print(f"保存任务失败: {error}")
            return False

    def _load_saved_tasks(self):
        task_dir = get_config_path("tasks").parent / "tasks"
        if not task_dir.exists():
            return

        for task_path in sorted(task_dir.glob("*.json")):
            try:
                config = TaskConfig.from_dict(
                    json.loads(task_path.read_text(encoding="utf-8")))
            except (OSError, TypeError, ValueError, KeyError) as error:
                print(f"跳过无效任务文件 {task_path.name}: {error}")
                continue
            if not config.task_name or config.task_name in {
                    task.config.task_name
                    for task in self.tasks.values()
            }:
                continue
            self._add_idle_task(config)

    def _add_idle_task(self, config: TaskConfig) -> str:
        task_id = str(uuid.uuid4())[:8]
        task_info = TaskInfo(task_id=task_id,
                             config=config,
                             status=TaskStatus.IDLE,
                             start_time=None)
        with self._lock:
            self.tasks[task_id] = task_info
        self.task_added.emit(task_id)
        self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        return task_id

    @staticmethod
    def _safe_task_filename(task_name: str) -> str:
        invalid = '<>:"/\\|?*'
        safe_name = "".join("_" if char in invalid else char
                            for char in task_name).strip()
        return safe_name or "未命名任务"

    def _delete_task_file(self, task_name: str):
        task_dir = get_config_path("tasks").parent / "tasks"
        task_path = task_dir / f"{self._safe_task_filename(task_name)}.json"
        try:
            if task_path.exists():
                task_path.unlink()
        except OSError as error:
            print(f"删除任务文件失败: {error}")

    # ==================================================================
    # 机器模板
    # ==================================================================

    def get_machine_templates(self) -> Dict[str, dict]:
        path = get_config_path("machines.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            templates = data.get("templates", data)
            return templates if isinstance(templates, dict) else {}
        except (OSError, TypeError, ValueError):
            return {}

    def save_machine_template(self,
                              name: str,
                              config: TaskConfig,
                              overwrite: bool = False) -> str:
        name = name.strip()
        if not name:
            return "invalid"

        templates = self.get_machine_templates()
        if name in templates and not overwrite:
            return "exists"

        from ..core.core_Modules import ModuleRegistry
        registry = ModuleRegistry()
        registry.discover()
        versions = {m.name: m.version for m in registry.modules()}

        serialized_modules = {}
        for mod_name, mod_vals in (config.modules or {}).items():
            entry = dict(mod_vals) if isinstance(mod_vals, dict) else {}
            entry["_version"] = versions.get(mod_name, "unknown")
            serialized_modules[mod_name] = entry

        templates[name] = {
            "schema_version": 2,
            "machine": name,
            "start": {
                "directory": config.directory,
                "list_depth": config.list_depth,
            },
            "modules": serialized_modules,
            "module_order": config.module_order,
            "end": {
                "cleanup_enabled": config.cleanup_enabled,
                "cleanup_depth": config.cleanup_depth,
                "cleanup_blacklist": config.cleanup_blacklist,
                "log_save_enabled": config.log_save_enabled,
                "log_save_path": config.log_save_path,
            },
        }
        path = get_config_path("machines.json")
        try:
            path.write_text(json.dumps({"templates": templates},
                                       ensure_ascii=False,
                                       indent=2),
                            encoding="utf-8")
            return "ok"
        except (OSError, TypeError, ValueError):
            return "invalid"

    def get_machine_template(self, name: str) -> Optional[dict]:
        return self.get_machine_templates().get(name)

    def get_machines(self) -> List[dict]:
        if self._machines_cache is None:
            self._load_machines()
        return self._machines_cache or []

    def get_machine_names(self) -> List[str]:
        return [
            m.get('machine', f'机器{i}')
            for i, m in enumerate(self.get_machines())
        ]

    def _load_machines(self):
        try:
            path = get_config_path("machines.json")
            if path.exists():
                data = json.loads(path.read_text(encoding="utf-8"))
                templates = data.get("templates", data)
                if isinstance(templates, dict):
                    self._machines_cache = [{
                        "machine": name,
                        **template
                    } for name, template in templates.items()]
        except Exception as e:
            print(f"加载机器配置失败: {e}")

        if self._machines_cache is None:
            self._machines_cache = []

    # ==================================================================
    # 全局设置
    # ==================================================================

    def _load_global_settings(self):
        try:
            settings_path = get_config_path("settings.json")
            if settings_path.exists():
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._global_settings = GlobalSettings.from_dict(data)
            else:
                self._global_settings = GlobalSettings()
        except Exception as e:
            print(f"加载全局设置失败: {e}")
            self._global_settings = GlobalSettings()

    def get_global_settings(self) -> GlobalSettings:
        self._load_global_settings()
        return self._global_settings or GlobalSettings()

    # ==================================================================
    # 调度
    # ==================================================================

    def _cancel_schedule(self, task_id: str):
        timer = self._schedule_timers.pop(task_id, None)
        if timer:
            timer.cancel()

    def _schedule_next_run(self, task_id: str, delay: Optional[int]):
        self._cancel_schedule(task_id)
        seconds = max(1, int(delay or 3600))
        timer = threading.Timer(seconds,
                                self._start_scheduled_task,
                                args=(task_id, ))
        timer.daemon = True
        self._schedule_timers[task_id] = timer
        timer.start()

    def _start_scheduled_task(self, task_id: str):
        self._schedule_timers.pop(task_id, None)
        if task_id in self.tasks and not self._is_cleaning:
            self.start_task(task_id)

    # ==================================================================
    # 回调
    # ==================================================================

    def _on_status_change(self, task_id: str, status: TaskStatus,
                          message: str):
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.status = status
            if status in [
                    TaskStatus.COMPLETED, TaskStatus.FAILED,
                    TaskStatus.INTERRUPTED
            ]:
                task.end_time = datetime.now()
                task.running_config = None
            task.error_message = message if status == TaskStatus.FAILED else ""
            self.task_status_changed.emit(task_id, status)
            if status == TaskStatus.COMPLETED and task.config.task_mode == TaskMode.SCHEDULED:
                self._schedule_next_run(task_id, task.config.schedule_time)

    def _on_log_received(self, task_id: str, message: str):
        if task_id in self.tasks:
            self.task_log_received.emit(task_id, message)

    def _on_folder_info(self, task_id: str, folder_info: dict):
        if task_id in self.tasks:
            task = self.tasks[task_id]
            offset = getattr(task, '_folder_offset', 0)

            module_update = folder_info.get('module_update')
            index = folder_info.get('index', 0) + offset

            if module_update is not None:
                self._apply_module_update(task, index, module_update)
                folder_info['index'] = index
                self.folder_updated.emit(task_id, folder_info)
                return

            folder_info['index'] = index
            folder = FolderInfo(index=index,
                                path=folder_info.get('path', ''),
                                name=folder_info.get('name', ''),
                                modified_time=folder_info.get(
                                    'modified_time', ''))
            task.folders.append(folder)
            task.total_folders = len(task.folders)
            self.folder_added.emit(task_id, folder_info)

    def _apply_module_update(self, task, folder_index: int,
                             module_update: dict):
        """将模块状态更新应用到 task.folders 中对应的 FolderInfo"""
        from ..models.enums import ModuleExecStatus
        from datetime import datetime

        folder = next((f for f in task.folders if f.index == folder_index),
                      None)
        if folder is None:
            return

        mod_name = module_update.get('module_name', '')
        display_name = module_update.get('display_name', '')
        action = module_update.get('action', '')
        status_value = module_update.get('status',
                                         ModuleExecStatus.WAITING.value)
        error_message = module_update.get('error_message', '')

        if action == "start":
            folder.set_module_running(mod_name, display_name)
        elif action == "done":
            folder.set_module_completed(mod_name)
        elif action == "fail":
            folder.set_module_failed(mod_name, error_message)
        elif action == "skip":
            folder.set_module_skipped(mod_name, error_message)

    def _on_progress_update(self, task_id: str, current: int, total: int):
        if task_id in self.tasks:
            task = self.tasks[task_id]
            offset = getattr(task, '_folder_offset', 0)
            task.processed_folders = offset + current
            task.progress_total = total
            task.total_folders = len(task.folders)
            self.task_progress_updated.emit(task_id, current, total)

    def _on_tick_message(self,
                         task_id: str,
                         msg_type: str,
                         text: str,
                         color: str = ""):
        self.task_tick_message.emit(task_id, msg_type, text, color or "")

    # ==================================================================
    # 验证
    # ==================================================================

    def _validate_task_config(self, config: TaskConfig) -> bool:
        if not config.task_name:
            return False
        if not config.directory:
            return False
        if not os.path.exists(config.directory):
            return False
        registry = ModuleRegistry()
        registry.discover()
        for module in registry.modules(config.module_order or None):
            values = config.module_settings(module.name)
            errors = module.validate(values)
            if errors:
                return False
        return True

    # ==================================================================
    # 清理
    # ==================================================================

    def cleanup(self):
        if self._is_cleaning:
            return

        self._is_cleaning = True
        for task_id in list(self._schedule_timers):
            self._cancel_schedule(task_id)

        active_tasks = self.get_active_tasks()
        for task_id in active_tasks.keys():
            if task_id in self.runners:
                try:
                    self.runners[task_id].stop()
                except Exception as e:
                    print(f"停止任务 {task_id} 时出错: {e}")

        wait_count = 0
        while wait_count < 50:
            active = self.get_active_tasks()
            if not active:
                break
            time.sleep(0.1)
            wait_count += 1

        for task_id in list(self.tasks.keys()):
            if task_id in self.runners:
                try:
                    del self.runners[task_id]
                except KeyError:
                    pass

        self.tasks.clear()
        self._is_cleaning = False
