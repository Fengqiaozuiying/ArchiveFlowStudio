# src/controllers/task_controller.py
"""
任务控制器 - 管理所有任务的创建、运行、监控和销毁
"""

import uuid
import threading
import queue
import time
import yaml
import os
import sys
import json
from pathlib import Path  # ← 添加 Path 导入
from typing import Dict, Optional, Callable, Any, List
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from ..models.task import TaskInfo, TaskConfig, TaskStatus, FolderInfo, TaskMode
from ..models.settings import GlobalSettings
from ..utils.path_utils import get_config_path, MACHINES_CONFIG_PATH
from .task_runner import TaskRunner
from ..core.core_Modules import ModuleRegistry


class TaskController(QObject):
    """任务控制器 - 管理所有任务"""

    # 信号
    task_added = Signal(str)  # task_id
    task_removed = Signal(str)  # task_id
    task_status_changed = Signal(str, TaskStatus)  # task_id, status
    task_progress_updated = Signal(str, int, int)  # task_id, current, total
    task_log_received = Signal(str, str)  # task_id, log_message
    folder_added = Signal(str, dict)  # task_id, folder_info
    folder_updated = Signal(str, dict)  # task_id, folder_info
    task_settings_updated = Signal(str)  # task_id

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

        # 加载全局设置
        self._load_global_settings()
        self._load_saved_tasks()

    def add_task(self, config: TaskConfig) -> str:
        """添加并启动任务"""
        task_id = str(uuid.uuid4())[:8]

        # 创建任务信息
        task_info = TaskInfo(task_id=task_id,
                             config=config,
                             machine_name=self._get_machine_name(
                                 config.machine_index),
                             status=TaskStatus.PENDING,
                             start_time=datetime.now())

        with self._lock:
            self.tasks[task_id] = task_info

        self.task_added.emit(task_id)

        # 创建并启动任务运行器
        runner = TaskRunner(config_path=self.config_path,
                            task_config=config,
                            task_id=task_id,
                            status_callback=self._on_status_change,
                            log_callback=self._on_log_received,
                            folder_callback=self._on_folder_info,
                            progress_callback=self._on_progress_update)

        self.runners[task_id] = runner
        thread = threading.Thread(target=runner.run, daemon=True)
        thread.start()

        return task_id

    def stop_task(self, task_id: str) -> bool:
        """停止任务"""
        self._cancel_schedule(task_id)
        if task_id in self.runners:
            self.runners[task_id].stop()
            return True
        return False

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

    def save_task(self, task_id: str) -> bool:
        """将任务配置保存到 resources/configs/tasks。"""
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

    def get_machine_templates(self) -> Dict[str, dict]:
        """读取机器模板，不存在时返回空字典。"""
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
        """保存机器模板，返回 ok、exists 或 invalid。"""
        name = name.strip()
        if not name:
            return "invalid"

        templates = self.get_machine_templates()
        if name in templates and not overwrite:
            return "exists"
        templates[name] = {
            "machine": name,
            "start": {
                "directory": config.directory,
                "list_depth": config.list_depth,
            },
            "processing": {
                "cc_enabled": not config.ccdisable,
                "cc_time": config.cc_time,
                "cc_tasks": config.cc_tasks,
                "archive_enabled": not config.ardisable,
                "zip_time": config.zip_time,
                "zip_qty": config.zip_qty,
                "zip_args": config.zip_args,
                "save_depth": config.save_depth,
                "module_settings": config.module_settings,
                "module_order": config.module_order,
            },
            "end": {
                "clean_depth": config.clean_depth,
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
        """获取指定机器模板。"""
        return self.get_machine_templates().get(name)

    def _load_saved_tasks(self):
        """启动时恢复已保存的任务配置。"""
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
        """添加恢复任务，不启动后台线程。"""
        task_id = str(uuid.uuid4())[:8]
        task_info = TaskInfo(task_id=task_id,
                             config=config,
                             machine_name=self._get_machine_name(
                                 config.machine_index),
                             status=TaskStatus.IDLE,
                             start_time=None)
        with self._lock:
            self.tasks[task_id] = task_info
        self.task_added.emit(task_id)
        self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        return task_id

    @staticmethod
    def _safe_task_filename(task_name: str) -> str:
        """生成适用于 Windows 文件名的任务名。"""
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

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        """获取任务信息"""
        return self.tasks.get(task_id)

    def get_all_tasks(self) -> Dict[str, TaskInfo]:
        """获取所有任务"""
        return self.tasks.copy()

    def get_active_tasks(self) -> Dict[str, TaskInfo]:
        """获取活动任务"""
        return {
            tid: task
            for tid, task in self.tasks.items() if task.status in
            [TaskStatus.PENDING, TaskStatus.RUNNING, TaskStatus.PAUSED]
        }

    def get_completed_tasks(self) -> Dict[str, TaskInfo]:
        """获取已完成任务"""
        return {
            tid: task
            for tid, task in self.tasks.items() if task.status in
            [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.INTERRUPTED]
        }

    def clear_completed_tasks(self) -> int:
        """清除已完成任务"""
        completed = self.get_completed_tasks()
        for task_id in list(completed.keys()):
            self.remove_task(task_id)
        return len(completed)

    def update_task_settings(self, task_id: str, config: TaskConfig) -> bool:
        """更新任务设置"""
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]

        # 更新配置
        task.config = config

        # 如果任务正在运行，通知运行器更新
        if task_id in self.runners:
            self.runners[task_id].update_config(config)

        self.task_settings_updated.emit(task_id)
        return True

    def cleanup(self):
        """清理资源 - 停止所有正在运行的任务"""
        if self._is_cleaning:
            return

        self._is_cleaning = True
        for task_id in list(self._schedule_timers):
            self._cancel_schedule(task_id)

        # 停止所有正在运行的任务
        active_tasks = self.get_active_tasks()
        for task_id in active_tasks.keys():
            if task_id in self.runners:
                try:
                    self.runners[task_id].stop()
                except Exception as e:
                    print(f"停止任务 {task_id} 时出错: {e}")

        # 等待所有任务结束 (最多等待5秒)
        wait_count = 0
        while wait_count < 50:  # 5秒
            active = self.get_active_tasks()
            if not active:
                break
            time.sleep(0.1)
            wait_count += 1

        # 清理所有任务
        for task_id in list(self.tasks.keys()):
            if task_id in self.runners:
                try:
                    del self.runners[task_id]
                except KeyError:
                    pass

        self.tasks.clear()
        self._is_cleaning = False

    def _load_global_settings(self):
        """加载全局设置 - 确保从文件正确加载"""
        try:
            from ..utils.path_utils import get_config_path
            import json

            settings_path = get_config_path("settings.json")

            if settings_path.exists():
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._global_settings = GlobalSettings.from_dict(data)
                    print(f"[DEBUG] 全局设置加载成功: {data}")
            else:
                self._global_settings = GlobalSettings()
                print("[DEBUG] 使用默认全局设置")
        except Exception as e:
            print(f"[ERROR] 加载全局设置失败: {e}")
            self._global_settings = GlobalSettings()

    def get_global_settings(self) -> GlobalSettings:
        """获取全局设置 - 每次都重新加载确保最新"""
        self._load_global_settings()
        return self._global_settings or GlobalSettings()

    def _on_status_change(self, task_id: str, status: TaskStatus,
                          message: str):
        """状态变化回调"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.status = status
            if status in [
                    TaskStatus.COMPLETED, TaskStatus.FAILED,
                    TaskStatus.INTERRUPTED
            ]:
                task.end_time = datetime.now()
            task.error_message = message if status == TaskStatus.FAILED else ""
            self.task_status_changed.emit(task_id, status)
            if status == TaskStatus.COMPLETED and task.config.task_mode == TaskMode.SCHEDULED:
                self._schedule_next_run(task_id, task.config.schedule_time)

    def _schedule_next_run(self, task_id: str, delay: Optional[int]):
        """为定时任务安排下一次运行。"""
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

    def _cancel_schedule(self, task_id: str):
        timer = self._schedule_timers.pop(task_id, None)
        if timer:
            timer.cancel()

    def _on_log_received(self, task_id: str, message: str):
        """日志回调"""
        if task_id in self.tasks:
            self.task_log_received.emit(task_id, message)

    def _on_folder_info(self, task_id: str, folder_info: dict):
        """文件夹信息回调"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            folder = FolderInfo(index=folder_info.get('index', 0),
                                path=folder_info.get('path', ''),
                                name=folder_info.get('name', ''),
                                modified_time=folder_info.get(
                                    'modified_time', ''))
            task.folders.append(folder)
            task.total_folders = len(task.folders)
            self.folder_added.emit(task_id, folder_info)

    def _on_progress_update(self, task_id: str, current: int, total: int):
        """进度更新回调"""
        if task_id in self.tasks:
            task = self.tasks[task_id]
            task.processed_folders = current
            task.progress_total = total
            task.total_folders = max(task.total_folders, len(task.folders))
            self.task_progress_updated.emit(task_id, current, total)

    def _get_machine_name(self, index: int) -> str:
        """获取机器名称"""
        if self._machines_cache is None:
            self._load_machines()

        if self._machines_cache and 0 <= index < len(self._machines_cache):
            return self._machines_cache[index].get('machine', f'机器{index}')
        return f'机器{index}'

    def _load_machines(self):
        """加载机器配置"""
        try:
            config_path = Path(self.config_path)
            if config_path.exists():
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    if config and 'machines' in config:
                        self._machines_cache = config['machines']
        except Exception as e:
            print(f"加载机器配置失败: {e}")

        if self._machines_cache is None:
            self._machines_cache = []

    def get_machines(self) -> List[dict]:
        """获取机器列表"""
        if self._machines_cache is None:
            self._load_machines()
        return self._machines_cache or []

    def get_machine_names(self) -> List[str]:
        """获取机器名称列表"""
        return [
            m.get('machine', f'机器{i}')
            for i, m in enumerate(self.get_machines())
        ]

    def get_task_count(self) -> int:
        """获取任务总数"""
        return len(self.tasks)

    def get_active_count(self) -> int:
        """获取活动任务数"""
        return len(self.get_active_tasks())

    def get_completed_count(self) -> int:
        """获取已完成任务数"""
        return len(self.get_completed_tasks())

    def start_task(self, task_id: str) -> bool:
        """
        启动任务 - 从 IDLE 状态启动
        
        Args:
            task_id: 任务ID
            
        Returns:
            bool: 是否成功启动
        """
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if task.status == TaskStatus.PAUSED:
            return self.resume_task(task_id)
        self._cancel_schedule(task_id)

        # 检查是否可以启动
        if not task.can_start():
            return False

        # 验证配置是否完整
        if not self._validate_task_config(task.config):
            return False

        # 更新状态为 PENDING
        task.status = TaskStatus.PENDING
        task.start_time = datetime.now()
        self.task_status_changed.emit(task_id, TaskStatus.PENDING)

        # 创建并启动任务运行器
        runner = TaskRunner(config_path=self.config_path,
                            task_config=task.config,
                            task_id=task_id,
                            status_callback=self._on_status_change,
                            log_callback=self._on_log_received,
                            folder_callback=self._on_folder_info,
                            progress_callback=self._on_progress_update)

        self.runners[task_id] = runner
        thread = threading.Thread(target=runner.run, daemon=True)
        thread.start()

        return True

    def _validate_task_config(self, config: TaskConfig) -> bool:
        """验证任务配置是否完整"""
        if not config.task_name:
            return False
        if not config.directory:
            return False
        if not os.path.exists(config.directory):
            return False
        registry = ModuleRegistry()
        registry.discover()
        for module in registry.modules(config.module_order or None):
            values = config.module_settings.get(module.name, {})
            if values.get("enabled", True) and module.validate(values):
                return False
        return True

    def stop_task(self, task_id: str) -> bool:
        """停止正在运行的任务"""
        if task_id not in self.runners:
            return False

        task = self.tasks.get(task_id)
        if not task or not task.can_stop():
            return False

        self.runners[task_id].stop()
        return True

    def pause_task(self, task_id: str) -> bool:
        """暂停任务，当前文件夹完成后生效。"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.RUNNING:
            return False
        return runner.pause()

    def resume_task(self, task_id: str) -> bool:
        """继续执行暂停任务。"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.PAUSED:
            return False
        return runner.resume()

    def add_task(self, config: TaskConfig) -> str:
        """添加并启动任务 - 创建为 IDLE 状态"""
        return self._add_idle_task(config)
