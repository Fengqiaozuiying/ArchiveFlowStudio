# src/controllers/task_controller.py
"""
任务控制器 - 管理所有任务的创建、运行、监控、销毁

运行状态机 (核心迁移):
    IDLE ──start_task()──▶ PENDING → RUNNING
    RUNNING ──request_pause()──▶ PAUSING ──模块完成──▶ WAITING_RESUME
    PAUSING ──cancel_pause()──▶ RUNNING
    WAITING_RESUME ──resume()──▶ RUNNING
    PENDING/RUNNING/PAUSING/WAITING_RESUME/COUNTDOWN ──stop()──▶ STOPPING → INTERRUPTED
    RUNNING ──正常完成──▶ COMPLETED
    COMPLETED + loop_enabled ──▶ COUNTDOWN ──倒计时到0──▶ PENDING → RUNNING

进度百分比 = (已完成模块数 / 总模块数) × 文件夹数
"""

import uuid
import threading
import time
import os
import json
import shutil
import tempfile
import logging
from typing import Dict, Optional, List
from datetime import datetime

_logger = logging.getLogger(__name__)

from PySide6.QtCore import QObject, Signal

from ..models.task import TaskInfo, TaskConfig, FolderInfo
from ..models.enums import TaskStatus
from ..models.settings import GlobalSettings
from ..models.group import TaskGroup, DEFAULT_GROUP_ID, new_group_id
from ..models.statistics import StatisticsManager
from ..utils.path_utils import get_config_path, get_tasks_dir, LOOP_STATE_PATH, GROUPS_PATH
from ..utils.user_operation_logger import operation_logger
from .task_runner import TaskRunner
from ..core.core_Modules import ModuleRegistry


class TaskController(QObject):
    """任务控制器"""

    task_added = Signal(str)
    task_removed = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_progress_updated = Signal(str, int, int)
    task_log_received = Signal(str, str)
    task_tick_message = Signal(str, str, str, str)
    folder_added = Signal(str, dict)
    folder_updated = Signal(str, dict)
    task_settings_updated = Signal(str)
    task_module_progress = Signal(str, int,
                                  int)  # task_id, modules_done, modules_total

    # 倒计时每秒 tick 信号 — 让 UI 更新剩余秒数
    countdown_tick = Signal(str, int)  # task_id, remaining_seconds

    # 组相关信号
    groups_changed = Signal()
    group_renamed = Signal(str)
    group_collapsed_changed = Signal(str)

    def __init__(self, config_path: str):
        super().__init__()
        self.config_path = config_path
        self.tasks: Dict[str, TaskInfo] = {}
        self.runners: Dict[str, TaskRunner] = {}
        self._schedule_timers: Dict[str, threading.Timer] = {}
        self._countdown_timers: Dict[str, threading.Timer] = {}  # 每秒 tick
        self._countdown_remaining: Dict[str, int] = {}  # 当前剩余秒数
        self._lock = threading.Lock()
        self._machines_cache = None
        self._templates_cache = None
        self._is_cleaning = False
        self._global_settings: Optional[GlobalSettings] = None

        # 并行任务队列
        self._task_queue: List[str] = []  # 等待执行的任务ID队列 (FIFO)
        self._queue_lock = threading.Lock()

        # 组管理
        self.groups: Dict[str, TaskGroup] = {}
        self._load_global_settings()
        self._load_groups()
        self._load_saved_tasks()
        self._rebuild_group_task_orders()

    # ==================================================================
    # 任务增删
    # ==================================================================

    def add_task(self, config: TaskConfig, group_id: str = None) -> str:
        if group_id is not None:
            if group_id in self.groups:
                config.group_id = group_id
            else:
                config.group_id = DEFAULT_GROUP_ID
        elif not config.group_id or config.group_id not in self.groups:
            config.group_id = DEFAULT_GROUP_ID

        tid = self._add_idle_task(config)
        self._cleanup_old_completed_tasks()
        return tid

    def start_task_once(self, task_id: str) -> bool:
        """单次运行 — 从任意可运行状态触发一次执行"""
        task = self.tasks.get(task_id)
        if not task:
            return False
        operation_logger.log_task_start(task_id, "single")
        if task.status == TaskStatus.COUNTDOWN:
            self._stop_countdown(task_id)
        else:
            task.loop_enabled = False
        return self._trigger_run(task_id, loop_mode=task.loop_enabled)

    def start_task_loop(self, task_id: str) -> bool:
        """开启循环运行 — 进入倒计时状态"""
        task = self.tasks.get(task_id)
        if not task:
            return False
        if not task.status.can_start_loop():
            return False
        if not self._validate_task_config(task.config):
            return False

        task.loop_enabled = True
        delay = self._resolve_schedule_time(task)
        task.config.schedule_time = delay
        self.save_task(task_id)
        self._save_loop_state()
        operation_logger.log_task_loop_start(task_id, delay)

        task.status = TaskStatus.COUNTDOWN
        task.error_message = ""
        self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)

        self._start_countdown(task_id, delay)
        return True

    def trigger_run_now(self, task_id: str) -> bool:
        """倒计时中被手动触发 — 立即停止倒计时并执行一轮"""
        task = self.tasks.get(task_id)
        if not task or task.status != TaskStatus.COUNTDOWN:
            return False
        operation_logger.log_manual_trigger(task_id)
        self._stop_countdown(task_id)
        return self._trigger_run(task_id, loop_mode=task.loop_enabled)

    def stop_loop(self, task_id: str) -> bool:
        """停止循环模式 (从 COUNTDOWN 或 RUNNING 等任意状态)"""
        task = self.tasks.get(task_id)
        if not task:
            return False
        task.loop_enabled = False
        self._save_loop_state()
        operation_logger.log_task_loop_stop(task_id)

        if task.status == TaskStatus.COUNTDOWN:
            self._stop_countdown(task_id)
            task.status = TaskStatus.IDLE
            self.task_status_changed.emit(task_id, TaskStatus.IDLE)
            return True
        return self.stop_task(task_id)

    def _trigger_run(self, task_id: str, loop_mode: bool) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        if not self._validate_task_config(task.config):
            return False

        self._cancel_schedule(task_id)
        self._stop_countdown(task_id)

        # 如果任务已在队列中，先移除（稍后根据槽位情况决定是否重新入队或直接启动）
        was_queued = task.status == TaskStatus.QUEUED
        if was_queued:
            with self._queue_lock:
                if task_id in self._task_queue:
                    self._task_queue.remove(task_id)

        # 检查并行槽位 —— 如果已满则进入队列等待
        active_count = self.get_active_count()
        gs = self.get_global_settings()
        max_parallel = max(1, int(getattr(gs, 'max_parallel_tasks', 1) or 1))

        if active_count >= max_parallel:
            # 并行槽位已满，进入队列
            with self._queue_lock:
                if task_id not in self._task_queue:
                    self._task_queue.append(task_id)
            task.status = TaskStatus.QUEUED
            task.start_time = datetime.now()
            task.end_time = None
            task.error_message = ""
            task.loop_enabled = loop_mode
            self.task_status_changed.emit(task_id, TaskStatus.QUEUED)
            return True

        return self._actually_start_run(task_id, loop_mode)

    def _actually_start_run(self, task_id: str, loop_mode: bool) -> bool:
        """实际启动任务（已通过队列检查）"""
        task = self.tasks.get(task_id)
        if not task:
            return False

        task.status = TaskStatus.PENDING
        task.start_time = datetime.now()
        task.end_time = None
        task.running_config = task.config.clone()
        task.current_run_modules_done = 0
        task.current_run_total_modules = 0
        task.forced_interrupted_modules = set()
        task.loop_enabled = loop_mode

        gs = self.get_global_settings()
        limit = max(0, int(getattr(gs, 'max_completed_tasks', 10) or 10))
        if limit > 0 and len(task.folders) > limit:
            task.folders = task.folders[-limit:]

        task._folder_offset = max((f.index for f in task.folders), default=0)
        task.processed_folders = 0
        task.progress_total = 0
        self.task_status_changed.emit(task_id, TaskStatus.PENDING)

        runner = TaskRunner(task_config=task.config,
                            task_id=task_id,
                            status_callback=self._on_status_change,
                            log_callback=self._on_log_received,
                            folder_callback=self._on_folder_info,
                            progress_callback=self._on_progress_update,
                            module_callback=self._on_module_progress,
                            tick_callback=self._on_tick_message,
                            stats_callback=self._on_task_stats)

        self.runners[task_id] = runner
        thread = threading.Thread(target=runner.run, daemon=True)
        thread.start()
        return True

    def _check_and_start_queued(self):
        """检查队列，有空闲并行槽位时启动下一个排队任务"""
        with self._queue_lock:
            if not self._task_queue:
                return
            next_id = self._task_queue[0]

        active_count = self.get_active_count()
        gs = self.get_global_settings()
        max_parallel = max(1, int(getattr(gs, 'max_parallel_tasks', 1) or 1))

        if active_count >= max_parallel:
            return

        # 启动队列中下一个
        with self._queue_lock:
            if self._task_queue and self._task_queue[0] == next_id:
                self._task_queue.pop(0)

        task = self.tasks.get(next_id)
        if not task:
            return

        self._actually_start_run(next_id, task.loop_enabled)

    # ==================================================================
    # 暂停 / 继续 / 停止
    # ==================================================================

    def stop_task(self, task_id: str) -> bool:
        """强制停止 —— 同时清除循环标记，防止重启后又自动开启"""
        self._cancel_schedule(task_id)
        self._stop_countdown(task_id)

        task = self.tasks.get(task_id)
        if task:
            task.loop_enabled = False
            operation_logger.log_task_stop(task_id, "controller.stop_task")

            # 如果是队列中等待的任务，直接从队列移除并设为 IDLE
            if task.status == TaskStatus.QUEUED:
                with self._queue_lock:
                    if task_id in self._task_queue:
                        self._task_queue.remove(task_id)
                task.status = TaskStatus.IDLE
                task.error_message = ""
                self.task_status_changed.emit(task_id, TaskStatus.IDLE)
                self._save_loop_state()
                self._check_and_start_queued()
                return True

            if task.status in (TaskStatus.RUNNING, TaskStatus.PENDING,
                               TaskStatus.PAUSING, TaskStatus.WAITING_RESUME):
                task.status = TaskStatus.STOPPING
                self.task_status_changed.emit(task_id, TaskStatus.STOPPING)
            elif task.status == TaskStatus.COUNTDOWN:
                task.status = TaskStatus.IDLE
                self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        self._save_loop_state()

        runner = self.runners.get(task_id)
        if runner:
            runner.stop()
            return True
        return task is not None

    def remove_task(self, task_id: str) -> bool:
        if task_id in self.tasks:
            self._cancel_schedule(task_id)
            self._stop_countdown(task_id)
            task_name = self.tasks[task_id].config.task_name
            group_id = self.tasks[task_id].config.group_id

            operation_logger.log_task(task_id, "删除任务", f"name={task_name}")

            # 从队列中移除
            with self._queue_lock:
                if task_id in self._task_queue:
                    self._task_queue.remove(task_id)

            with self._lock:
                del self.tasks[task_id]
            if task_id in self.runners:
                self.runners[task_id].stop()
                del self.runners[task_id]
            self._delete_task_file(task_name)
            self._save_loop_state()

            if group_id and group_id in self.groups:
                try:
                    self.groups[group_id].task_order.remove(task_id)
                except ValueError:
                    pass
                self._save_groups()

            self.task_removed.emit(task_id)
            self._check_and_start_queued()
            return True
        return False

    # ==================================================================
    # 简化 API (供 main_window / GUI 层调用)
    # ==================================================================

    def start_task(self, task_id: str) -> bool:
        """单次启动"""
        return self.start_task_once(task_id)

    def start_loop(self, task_id: str) -> bool:
        """启动循环倒计时"""
        return self.start_task_loop(task_id)

    def request_pause(self, task_id: str) -> bool:
        """GUI 层暂停请求"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner:
            return False
        if task.status == TaskStatus.RUNNING:
            task.status = TaskStatus.PAUSING
            self.task_status_changed.emit(task_id, TaskStatus.PAUSING)
            runner.request_pause()
            operation_logger.log_task_pause(task_id)
            return True
        return False

    def request_resume(self, task_id: str) -> bool:
        """GUI 层恢复请求 — WAITING_RESUME → RUNNING"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.WAITING_RESUME:
            return False
        task.status = TaskStatus.RUNNING
        self.task_status_changed.emit(task_id, TaskStatus.RUNNING)
        runner.resume()
        operation_logger.log_task_resume(task_id)
        return True

    def cancel_pause(self, task_id: str) -> bool:
        """GUI 层取消暂停 — PAUSING → RUNNING"""
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.PAUSING:
            return False
        task.status = TaskStatus.RUNNING
        self.task_status_changed.emit(task_id, TaskStatus.RUNNING)
        runner.cancel_pause()
        operation_logger.log_task(task_id, "取消暂停")
        return True

    def update_task_settings(self, task_id: str, config: TaskConfig) -> bool:
        if task_id not in self.tasks:
            return False
        task = self.tasks[task_id]
        task.config = config
        if task_id in self.runners:
            self.runners[task_id].update_config(config)
        self.task_settings_updated.emit(task_id)
        return True

    def rename_task(self, task_id: str, new_name: str) -> bool:
        if task_id not in self.tasks:
            return False
        task = self.tasks[task_id]
        old_name = task.config.task_name
        if old_name == new_name:
            return False
        task.config.task_name = new_name
        self.save_task(task_id)
        self._delete_task_file(old_name)
        return True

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
            for tid, task in self.tasks.items() if task.status.is_active()
        }

    def get_completed_tasks(self) -> Dict[str, TaskInfo]:
        return {
            tid: task
            for tid, task in self.tasks.items() if task.status.is_finished()
        }

    def get_countdown_tasks(self) -> Dict[str, TaskInfo]:
        return {
            tid: task
            for tid, task in self.tasks.items()
            if task.status == TaskStatus.COUNTDOWN
        }

    def get_running_tasks(self) -> Dict[str, TaskInfo]:
        return {
            tid: task
            for tid, task in self.tasks.items()
            if task.status == TaskStatus.RUNNING
        }

    def get_task_count(self) -> int:
        return len(self.tasks)

    def get_active_count(self) -> int:
        return len(self.get_active_tasks())

    # ==================================================================
    # 持久化
    # ==================================================================

    def save_task(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task or not task.config.task_name:
            return False
        task_dir = get_tasks_dir()
        task_dir.mkdir(parents=True, exist_ok=True)
        task_path = task_dir / f"{self._safe_task_filename(task.config.task_name)}.json"
        try:
            task_path.write_text(json.dumps(task.config.to_dict(),
                                            ensure_ascii=False,
                                            indent=2),
                                 encoding="utf-8")
            operation_logger.log_task(task_id, "保存任务",
                                      f"name={task.config.task_name}")
            return True
        except (OSError, TypeError, ValueError) as e:
            operation_logger.log_task(task_id, "保存任务失败", str(e))
            return False

    def _load_saved_tasks(self):
        task_dir = get_tasks_dir()
        if not task_dir.exists():
            return

        loop_state = self._load_loop_state()

        for task_path in sorted(task_dir.glob("*.json")):
            if task_path.name.startswith("_"):
                continue
            try:
                config = TaskConfig.from_dict(
                    json.loads(task_path.read_text(encoding="utf-8")))
            except (OSError, TypeError, ValueError, KeyError):
                continue
            if not config.task_name or config.task_name.startswith(
                    "_") or config.task_name in {
                        t.config.task_name
                        for t in self.tasks.values()
                    }:
                continue
            tid = self._add_idle_task(config, _persist=False)
            if config.last_run_end_time:
                try:
                    self.tasks[tid].end_time = datetime.fromisoformat(
                        config.last_run_end_time)
                except (ValueError, TypeError):
                    pass
            loop_entry = loop_state.get(config.task_name)
            if loop_entry:
                if isinstance(loop_entry, dict):
                    self.tasks[tid].loop_enabled = bool(
                        loop_entry.get('enabled'))
                    saved_interval = loop_entry.get('interval')
                    if saved_interval:
                        config.schedule_time = int(saved_interval)
                else:
                    self.tasks[tid].loop_enabled = True
                if self.tasks[tid].loop_enabled:
                    delayed = threading.Timer(1.0,
                                              self._delayed_start_countdown,
                                              args=(tid, ))
                    delayed.daemon = True
                    self._schedule_timers[tid] = delayed
                    delayed.start()

        self._cleanup_old_completed_tasks()

    def _delayed_start_countdown(self, task_id: str):
        self._schedule_timers.pop(task_id, None)
        task = self.tasks.get(task_id)
        if not task or not task.loop_enabled or task.status != TaskStatus.IDLE:
            return
        delay = self._resolve_schedule_time(task)
        task.config.schedule_time = delay
        task.status = TaskStatus.COUNTDOWN
        self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)
        self._start_countdown(task_id, delay)

    def _add_idle_task(self, config: TaskConfig, _persist: bool = True) -> str:
        task_id = config.task_id or ("t_" + str(uuid.uuid4())[:8])
        config.task_id = task_id

        gid = config.group_id or DEFAULT_GROUP_ID
        if gid not in self.groups:
            gid = DEFAULT_GROUP_ID

        task_info = TaskInfo(task_id=task_id,
                             config=config,
                             machine_name=config.machine_name,
                             status=TaskStatus.IDLE,
                             start_time=None)
        with self._lock:
            self.tasks[task_id] = task_info

        if gid not in self.groups:
            gid = DEFAULT_GROUP_ID
        if task_id not in self.groups[gid].task_order:
            self.groups[gid].task_order.append(task_id)
        if _persist:
            self._save_groups()

        self.task_added.emit(task_id)
        self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        return task_id

    @staticmethod
    def _safe_task_filename(task_name: str) -> str:
        invalid = '<>:"/\\|?*'
        return "".join("_" if c in invalid else c
                       for c in task_name).strip() or "未命名任务"

    def _delete_task_file(self, task_name: str):
        task_dir = get_tasks_dir()
        p = task_dir / f"{self._safe_task_filename(task_name)}.json"
        try:
            if p.exists():
                p.unlink()
        except OSError:
            pass

    def _load_loop_state(self) -> Dict[str, bool]:
        try:
            with open(LOOP_STATE_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return {k: bool(v) for k, v in data.items()}
        except Exception:
            return {}

    def _save_loop_state(self):
        state = {
            t.config.task_name: {
                'enabled': True,
                'interval': self._resolve_schedule_time(t)
            }
            for tid, t in self.tasks.items() if t.loop_enabled
        }
        try:
            p = LOOP_STATE_PATH
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, 'w', encoding='utf-8') as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            operation_logger.log_dbg(f"循环状态已保存 — {len(state)} 个循环任务, "
                                     f"path={os.path.basename(p)}")
        except Exception as e:
            operation_logger.log_error("循环状态保存失败", e)

    # ==================================================================
    # 倒计时调度
    # ==================================================================

    def _start_countdown(self, task_id: str, total_seconds: int):
        self._stop_countdown(task_id)
        self._countdown_remaining[task_id] = total_seconds

        def _tick():
            if task_id not in self._countdown_remaining:
                return
            task = self.tasks.get(task_id)
            if not task or not task.loop_enabled \
                    or task.status != TaskStatus.COUNTDOWN:
                self._countdown_timers.pop(task_id, None)
                self._countdown_remaining.pop(task_id, None)
                return

            remaining = self._countdown_remaining[task_id]
            task.countdown_remaining = remaining
            self.countdown_tick.emit(task_id, remaining)

            if remaining <= 0:
                self._countdown_timers.pop(task_id, None)
                self._countdown_remaining.pop(task_id, None)
                task = self.tasks.get(task_id)
                if task and task.loop_enabled \
                        and task.status == TaskStatus.COUNTDOWN:
                    self._trigger_run(task_id, loop_mode=True)
                return

            if task_id not in self._countdown_remaining:
                return
            task = self.tasks.get(task_id)
            if not task or not task.loop_enabled \
                    or task.status != TaskStatus.COUNTDOWN:
                self._countdown_timers.pop(task_id, None)
                self._countdown_remaining.pop(task_id, None)
                return

            self._countdown_remaining[task_id] = remaining - 1
            t = threading.Timer(1.0, _tick)
            t.daemon = True
            self._countdown_timers[task_id] = t
            t.start()

        _tick()

    def _stop_countdown(self, task_id: str):
        t = self._countdown_timers.pop(task_id, None)
        self._countdown_remaining.pop(task_id, None)
        if t:
            t.cancel()

    def _cancel_schedule(self, task_id: str):
        t = self._schedule_timers.pop(task_id, None)
        if t:
            t.cancel()

    # ==================================================================
    # 机器模板
    # ==================================================================

    def get_machine_templates(self) -> Dict[str, dict]:
        if self._templates_cache is not None:
            return self._templates_cache
        path = get_config_path("machines.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            result = data.get("templates", data) if isinstance(
                data.get("templates"), dict) else data
            self._templates_cache = result
            operation_logger.log_dbg(
                f"载入机器模板 — {len(result)} 个, path={path.name}")
            return result
        except (OSError, TypeError, ValueError):
            self._templates_cache = {}
            return {}

    def get_machine_template(self, name: str) -> Optional[dict]:
        return self.get_machine_templates().get(name)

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
                "list_depth": config.list_depth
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
            self._templates_cache = None
            self._machines_cache = None
            operation_logger.log(
                f"机器模板保存成功 — name={name}, overwrite={overwrite}")
            return "ok"
        except Exception as e:
            operation_logger.log_error(f"机器模板保存失败 — name={name}", e)
            return "invalid"

    def get_machine_names(self) -> List[str]:
        return [
            m.get('machine', f'机器{i}')
            for i, m in enumerate(self.get_machines())
        ]

    def get_machines(self) -> List[dict]:
        if self._machines_cache is None:
            self._machines_cache = list(self.get_machine_templates().values())
        return self._machines_cache

    # ==================================================================
    # 全局设置
    # ==================================================================

    def _load_global_settings(self):
        try:
            from ..models.settings import GlobalSettings
            settings_path = get_config_path("settings.json")
            if settings_path.exists():
                with open(settings_path, 'r', encoding='utf-8') as f:
                    self._global_settings = GlobalSettings.from_dict(
                        json.load(f))
            else:
                self._global_settings = GlobalSettings()
        except Exception:
            self._global_settings = GlobalSettings()

    def get_global_settings(self) -> GlobalSettings:
        self._load_global_settings()
        return self._global_settings or GlobalSettings()

    def _resolve_schedule_time(self, task) -> int:
        if task.config.use_global_schedule:
            gs = self.get_global_settings()
            if gs.global_schedule_time:
                return max(1, int(gs.global_schedule_time))
        ts = task.config.schedule_time
        return max(1, int(ts or 3600))

    # ==================================================================
    # 回调 (全部跨线程, 状态变更需回主线程)
    # ==================================================================

    def _on_status_change(self, task_id: str, status: TaskStatus,
                          message: str):
        task = self.tasks.get(task_id)
        if not task:
            return

        old_status = task.status
        task.status = status
        operation_logger.log_task_status_change(task_id, old_status.value,
                                                status.value, message or "")

        # 状态后处理
        if status in (TaskStatus.RUNNING, TaskStatus.PENDING,
                      TaskStatus.PAUSING, TaskStatus.WAITING_RESUME):
            task.error_message = ""
            if task.start_time is None or old_status.is_finished():
                task.start_time = datetime.now()

        if status.is_finished():
            task.end_time = datetime.now()
            task.running_config = None
            task.config.last_run_end_time = task.end_time.isoformat()
            self.save_task(task_id)

            if status == TaskStatus.COMPLETED:
                if task.current_run_modules_done > 0:
                    task.current_run_total_modules = max(
                        task.current_run_total_modules,
                        task.current_run_modules_done)
                    task.current_run_modules_done = task.current_run_total_modules

            if status == TaskStatus.COMPLETED and task.loop_enabled:
                if not task.loop_enabled \
                        or old_status in (TaskStatus.STOPPING,
                                          TaskStatus.PAUSING):
                    self._check_and_start_queued()
                    return
                delay = self._resolve_schedule_time(task)
                task.status = TaskStatus.COUNTDOWN
                self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)
                self._start_countdown(task_id, delay)
                self._check_and_start_queued()
                return

            # 任务真正释放了执行槽位，检查队列
            self._check_and_start_queued()

        task.error_message = message if status == TaskStatus.FAILED else ""
        self.task_status_changed.emit(task_id, status)

        if status.is_finished():
            self._cleanup_old_completed_tasks()

    def _on_log_received(self, task_id: str, message: str):
        if task_id in self.tasks:
            self.task_log_received.emit(task_id, message)

    def _on_module_progress(self, task_id: str, info: dict):
        if task_id not in self.tasks:
            return
        task = self.tasks[task_id]

        if 'folders_done' in info:
            task.processed_folders = info['folders_done']
            task.total_folders = info.get('folders_total', task.total_folders)
        else:
            task.current_run_modules_done = info.get('modules_done', 0)
            task.current_run_total_modules = info.get('modules_total', 0)

        self.task_module_progress.emit(task_id, task.current_run_modules_done,
                                       task.current_run_total_modules)

    def _on_folder_info(self, task_id: str, folder_info: dict):
        task = self.tasks.get(task_id)
        if not task:
            return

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
                            modified_time=folder_info.get('modified_time', ''))
        task.folders.append(folder)
        self.folder_added.emit(task_id, folder_info)

    def _apply_module_update(self, task, folder_index: int,
                             module_update: dict):
        from ..models.enums import ModuleExecStatus
        folder = next((f for f in task.folders if f.index == folder_index),
                      None)
        if folder is None:
            return

        mod_name = module_update.get('module_name', '')
        action = module_update.get('action', '')
        status_value = module_update.get('status',
                                         ModuleExecStatus.WAITING.value)
        error_message = module_update.get('error_message', '')

        if action == "start":
            folder.set_module_running(mod_name,
                                      module_update.get('display_name', ''))
        elif action == "done":
            folder.set_module_completed(mod_name)
        elif action == "fail":
            folder.set_module_failed(mod_name, error_message)
        elif action == "skip":
            folder.set_module_skipped(mod_name, error_message)
        elif action == "skip_on_failure":
            folder.set_module_skipped_on_failure(mod_name, error_message)
        elif action == "aborted":
            folder.set_module_aborted(mod_name, error_message)
        elif action == "skip_after_interrupt":
            folder.set_module_skipped_after_interrupt(mod_name, error_message)

    def _on_progress_update(self, task_id: str, current: int, total: int):
        task = self.tasks.get(task_id)
        if not task:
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

    def _on_task_stats(self, task_id: str, module_stats: list):
        """收到 TaskRunner 完成后的模块统计数据，持久化累加"""
        stats_mgr = StatisticsManager()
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

    # ==================================================================
    # 验证 / 清理
    # ==================================================================

    def _validate_task_config(self, config: TaskConfig) -> bool:
        if not config.task_name or not config.directory:
            return False
        if not os.path.exists(config.directory):
            return False
        registry = ModuleRegistry()
        registry.discover()
        for module in registry.modules(config.module_order or None):
            if not config.is_module_enabled(module.name):
                continue
            values = config.module_settings(module.name)
            if module.validate(values):
                return False
        return True

    def _cleanup_old_completed_tasks(self):
        gs = self.get_global_settings()
        max_count = max(0, int(getattr(gs, 'max_completed_tasks', 10) or 10))
        if max_count <= 0:
            return

        def _is_removable(t):
            if t.status.is_finished():
                return True
            if t.end_time is not None and not t.status.is_active():
                return True
            return False

        removable = [(tid, t) for tid, t in self.tasks.items()
                     if _is_removable(t)]
        if len(removable) <= max_count:
            return

        removable.sort(
            key=lambda x: x[1].end_time or x[1].start_time or datetime.min)

        to_remove = removable[:len(removable) - max_count]
        for tid, task in to_remove:
            with self._lock:
                self.tasks.pop(tid, None)
            self._delete_task_file(task.config.task_name)
            self.task_removed.emit(tid)
        self._save_loop_state()

    # ==================================================================
    # 组管理
    # ==================================================================

    def _load_groups(self):
        path = GROUPS_PATH
        loaded = False
        try:
            if path.exists():
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    for g in data:
                        grp = TaskGroup.from_dict(g)
                        self.groups[grp.group_id] = grp
                    loaded = True
                elif isinstance(data, dict) and "groups" in data:
                    for g in data["groups"]:
                        grp = TaskGroup.from_dict(g)
                        self.groups[grp.group_id] = grp
                    loaded = True
        except Exception as e:
            _logger.warning("_load_groups 加载失败: %s, 尝试从备份恢复", e)

        if not loaded:
            backup = path.with_suffix(path.suffix + ".bak")
            if backup.exists():
                try:
                    with open(backup, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    if isinstance(data, list):
                        for g in data:
                            grp = TaskGroup.from_dict(g)
                            self.groups[grp.group_id] = grp
                        loaded = True
                    elif isinstance(data, dict) and "groups" in data:
                        for g in data["groups"]:
                            grp = TaskGroup.from_dict(g)
                            self.groups[grp.group_id] = grp
                        loaded = True
                    if loaded:
                        try:
                            shutil.copy2(backup, path)
                        except Exception:
                            pass
                except Exception as e2:
                    _logger.warning("_load_groups 备份也加载失败: %s", e2)

        if DEFAULT_GROUP_ID not in self.groups:
            self.groups[DEFAULT_GROUP_ID] = TaskGroup(
                group_id=DEFAULT_GROUP_ID, name="默认组")

    def _save_groups(self):
        path = GROUPS_PATH
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            data = [g.to_dict() for g in self.groups.values()]
            if path.exists():
                try:
                    shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
                except Exception:
                    pass
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(path),
                                            suffix=".tmp")
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                os.replace(tmp_path, path)
            except Exception:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                raise
        except Exception as e:
            _logger.error("_save_groups 保存失败: %s", e)

    def _rebuild_group_task_orders(self):
        for gid, group in self.groups.items():
            valid_tasks = [
                tid for tid in group.task_order
                if tid in self.tasks and self.tasks[tid].config.group_id == gid
            ]
            extra_tasks = [
                tid for tid, t in self.tasks.items()
                if t.config.group_id == gid and tid not in valid_tasks
            ]
            group.task_order = valid_tasks + extra_tasks

        for tid, t in self.tasks.items():
            if t.config.group_id not in self.groups:
                t.config.group_id = DEFAULT_GROUP_ID
                if tid not in self.groups[DEFAULT_GROUP_ID].task_order:
                    self.groups[DEFAULT_GROUP_ID].task_order.append(tid)

        self._save_groups()

    def create_group(self, name: str) -> str:
        gid = new_group_id()
        counter = 1
        while gid in self.groups:
            gid = new_group_id()
            counter += 1
        self.groups[gid] = TaskGroup(group_id=gid, name=name)
        self._save_groups()
        self.groups_changed.emit()
        operation_logger.log(f"创建分组 — name={name}, id={gid}")
        return gid

    def rename_group(self, group_id: str, new_name: str) -> bool:
        if group_id not in self.groups or not new_name.strip():
            return False
        old_name = self.groups[group_id].name
        self.groups[group_id].name = new_name.strip()
        self._save_groups()
        self.group_renamed.emit(group_id)
        operation_logger.log(
            f"重命名分组 — id={group_id}, {old_name} → {new_name.strip()}")
        return True

    def delete_group(self, group_id: str) -> bool:
        if group_id == DEFAULT_GROUP_ID or group_id not in self.groups:
            return False

        group_name = self.groups[group_id].name
        task_count = len(self.groups[group_id].task_order)

        for tid in list(self.groups[group_id].task_order):
            if tid in self.tasks:
                self.tasks[tid].config.group_id = DEFAULT_GROUP_ID
                if tid not in self.groups[DEFAULT_GROUP_ID].task_order:
                    self.groups[DEFAULT_GROUP_ID].task_order.append(tid)

        del self.groups[group_id]
        self._save_groups()
        self.groups_changed.emit()
        operation_logger.log(f"删除分组 — id={group_id}, name={group_name}, "
                             f"迁移任务数={task_count}")
        return True

    def toggle_group_collapsed(self, group_id: str) -> bool:
        if group_id not in self.groups:
            return False
        self.groups[group_id].collapsed = not self.groups[group_id].collapsed
        self._save_groups()
        self.group_collapsed_changed.emit(group_id)
        return True

    def move_task_to_group(self, task_id: str, target_group_id: str) -> bool:
        if task_id not in self.tasks:
            return False
        if target_group_id not in self.groups:
            return False

        task = self.tasks[task_id]
        old_gid = task.config.group_id
        if old_gid == target_group_id:
            return False

        if old_gid in self.groups:
            try:
                self.groups[old_gid].task_order.remove(task_id)
            except ValueError:
                pass

        task.config.group_id = target_group_id
        self.groups[target_group_id].task_order.append(task_id)
        self._save_groups()
        self.save_task(task_id)
        self.groups_changed.emit()
        return True

    def reorder_tasks_in_group(self, group_id: str,
                               new_order: List[str]) -> bool:
        if group_id not in self.groups:
            return False
        group = self.groups[group_id]
        existing = set(group.task_order)
        incoming = set(new_order)
        if existing != incoming:
            return False
        group.task_order = list(new_order)
        self._save_groups()
        self.groups_changed.emit()
        return True

    def reorder_groups(self, new_order: List[str]) -> bool:
        incoming = set(new_order)
        existing = set(self.groups.keys())
        if incoming != existing:
            return False
        self._group_order = list(new_order)
        self._save_groups()
        self.groups_changed.emit()
        return True

    def get_group(self, group_id: str) -> Optional[TaskGroup]:
        return self.groups.get(group_id)

    def get_all_groups(self) -> Dict[str, TaskGroup]:
        return self.groups.copy()

    def get_task_order_in_group(self, group_id: str) -> List[str]:
        group = self.groups.get(group_id)
        if not group:
            return []
        return [tid for tid in group.task_order if tid in self.tasks]

    def clone_task(self, task_id: str) -> Optional[str]:
        task = self.tasks.get(task_id)
        if not task:
            return None
        import copy
        new_config = copy.deepcopy(task.config)
        new_config.task_name = self._next_duplicate_name(task.config.task_name)
        tid = self.add_task(new_config, group_id=task.config.group_id)
        if tid:
            self.save_task(tid)
        return tid

    def _next_duplicate_name(self, original: str) -> str:
        existing = {t.config.task_name for t in self.tasks.values()}
        index = 1
        while f"{original} ({index})" in existing:
            index += 1
        return f"{original} ({index})"

    def cleanup(self):
        if self._is_cleaning:
            return
        self._is_cleaning = True

        for task_id in list(self._schedule_timers):
            self._cancel_schedule(task_id)
        for task_id in list(self._countdown_timers):
            self._stop_countdown(task_id)

        for task_id, runner in list(self.runners.items()):
            try:
                runner.stop()
            except Exception:
                pass

        active = self.get_active_tasks()
        wait_count = 0
        while wait_count < 50 and self.get_active_tasks():
            time.sleep(0.1)
            wait_count += 1

        self._save_loop_state()
        self.runners.clear()
        self.tasks.clear()
        self._is_cleaning = False
