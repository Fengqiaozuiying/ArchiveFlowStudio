# src/controllers/task_lifecycle_coordinator.py
"""任务启动、控制及运行状态迁移。"""

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, Optional

from PySide6.QtCore import QObject, Qt, Signal

from ..models.enums import TaskStatus
from ..models.settings import GlobalSettings
from ..models.task import TaskConfig, TaskInfo
from ..utils.path_utils import LOOP_STATE_PATH
from ..utils.user_operation_logger import operation_logger
from .task_runner import TaskRunner
from .task_run_reporter import TaskRunReporter
from .task_scheduler import TaskScheduler
from .task_store import TaskStore

class TaskLifecycleCoordinator(QObject):
    """协调任务状态、并行运行器及循环执行。"""

    task_status_changed = Signal(str, TaskStatus)
    run_finished = Signal(str, TaskStatus)
    tasks_finished = Signal()
    countdown_tick = Signal(str, int)
    task_validation_failed = Signal(str, str)

    _runner_status_update = Signal(str, object, str)

    def __init__(self,
                 tasks: Dict[str, TaskInfo],
                 runners: Dict[str, TaskRunner],
                 scheduler: TaskScheduler,
                 task_store: TaskStore,
                 run_reporter: TaskRunReporter,
                 get_global_settings: Callable[[], GlobalSettings],
                 validate_task_config: Callable[[TaskConfig], bool],
                 get_task_config_errors: Optional[
                     Callable[[TaskConfig], list[str]]] = None,
                 loop_state_path: Path = LOOP_STATE_PATH,
                 parent: Optional[QObject] = None):
        super().__init__(parent)
        self.tasks = tasks
        self.runners = runners
        self._scheduler = scheduler
        self._task_store = task_store
        self._run_reporter = run_reporter
        self._get_global_settings = get_global_settings
        self._validate_task_config = validate_task_config
        self._get_task_config_errors = get_task_config_errors
        self._loop_state_path = loop_state_path

        self._runner_status_update.connect(self._on_status_change,
                                           Qt.ConnectionType.QueuedConnection)
        self._scheduler.countdown_tick.connect(self._on_countdown_tick)
        self._scheduler.countdown_finished.connect(self._on_countdown_finished)

    def _task_config_errors(self, config: TaskConfig) -> list[str]:
        if self._get_task_config_errors is not None:
            return self._get_task_config_errors(config)
        if self._validate_task_config(config):
            return []
        return ["任务配置无效"]

    def _report_task_config_errors(self, task_id: str,
                                   errors: list[str]) -> str:
        detail = "；".join(errors)
        message = f"启动前参数校验失败：{detail}"
        task = self.tasks.get(task_id)
        task_name = task.config.task_name if task else task_id
        self._run_reporter.report_task_log(task_id, f"[ERROR] {message}")
        operation_logger.log_error(
            "任务启动前参数校验失败",
            f"任务={task_name} ({task_id})；{detail}",
        )
        self.task_validation_failed.emit(task_id, message)
        return message

    def start_task_once(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        operation_logger.log_task_start(task_id, "single")
        if task.status == TaskStatus.COUNTDOWN:
            self._scheduler.stop_countdown(task_id)
        else:
            task.loop_enabled = False
        return self._trigger_run(task_id, loop_mode=task.loop_enabled)

    def start_task_loop(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        if not task.status.can_toggle_loop():
            return False
        errors = self._task_config_errors(task.config)
        if errors:
            self._report_task_config_errors(task_id, errors)
            return False

        task.loop_enabled = True
        delay = self._resolve_schedule_time(task)
        task.config.schedule_time = delay
        self._task_store.save_config(task_id, task.config)
        self.save_loop_state()
        operation_logger.log_task_loop_start(task_id, delay)

        if task.status.can_start_loop():
            task.status = TaskStatus.COUNTDOWN
            task.error_message = ""
            self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)
            self._scheduler.start_countdown(task_id, delay)
        else:
            self.task_status_changed.emit(task_id, task.status)
        return True

    def trigger_run_now(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task or task.status != TaskStatus.COUNTDOWN:
            return False
        operation_logger.log_manual_trigger(task_id)
        self._scheduler.stop_countdown(task_id)
        return self._trigger_run(task_id, loop_mode=task.loop_enabled)

    def stop_loop(self, task_id: str) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        task.loop_enabled = False
        self.save_loop_state()
        operation_logger.log_task_loop_stop(task_id)

        if task.status == TaskStatus.COUNTDOWN:
            self._scheduler.stop_countdown(task_id)
            task.status = TaskStatus.IDLE
            self.task_status_changed.emit(task_id, TaskStatus.IDLE)
            return True
        self.task_status_changed.emit(task_id, task.status)
        return True

    def _trigger_run(self, task_id: str, loop_mode: bool) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False
        errors = self._task_config_errors(task.config)
        if errors:
            self._report_task_config_errors(task_id, errors)
            return False

        self._scheduler.cancel_scheduled(task_id)
        self._scheduler.stop_countdown(task_id)

        was_queued = task.status == TaskStatus.QUEUED
        if was_queued:
            self._scheduler.remove_queued(task_id)

        active_count = sum(1 for item in self.tasks.values()
                           if item.status.is_active())
        settings = self._get_global_settings()
        max_parallel = max(
            1, int(getattr(settings, "max_parallel_tasks", 1) or 1))

        if active_count >= max_parallel:
            self._scheduler.enqueue(task_id)
            task.status = TaskStatus.QUEUED
            task.start_time = datetime.now()
            task.end_time = None
            task.error_message = ""
            task.loop_enabled = loop_mode
            self.task_status_changed.emit(task_id, TaskStatus.QUEUED)
            return True

        return self._actually_start_run(task_id, loop_mode)

    def _actually_start_run(self, task_id: str, loop_mode: bool) -> bool:
        task = self.tasks.get(task_id)
        if not task:
            return False

        # 排队期间任务配置可能已失效(源目录被清空/删除), 启动前再校验一次,
        # 避免带着无效目录去运行。
        errors = self._task_config_errors(task.config)
        if errors:
            task.loop_enabled = False
            task.status = TaskStatus.FAILED
            task.error_message = self._report_task_config_errors(
                task_id, errors)
            self._scheduler.remove_queued(task_id)
            self.save_loop_state()
            operation_logger.log_task_stop(task_id, "invalid config")
            self.task_status_changed.emit(task_id, TaskStatus.FAILED)
            return False

        self._run_reporter.clear_preflight_logs(task_id)
        task.status = TaskStatus.PENDING
        task.start_time = datetime.now()
        task.end_time = None
        task.running_config = task.config.clone()
        task.current_run_modules_done = 0
        task.current_run_total_modules = 0
        task.forced_interrupted_modules = set()
        task.loop_enabled = loop_mode

        task.folders = []

        settings = self._get_global_settings()
        serialize_task_scans = getattr(settings, "serialize_task_scans", True)

        task._folder_offset = 0
        task.processed_folders = 0
        task.progress_total = 0
        self.task_status_changed.emit(task_id, TaskStatus.PENDING)

        reporter = self._run_reporter
        runner = TaskRunner(
            task_config=task.config,
            task_id=task_id,
            status_callback=self._runner_status_update.emit,
            log_callback=reporter._runner_log_message.emit,
            folder_callback=reporter._runner_folder_update.emit,
            progress_callback=reporter.queue_progress_from_runner,
            module_callback=reporter.queue_module_progress_from_runner,
            tick_callback=reporter._runner_tick_message.emit,
            stats_callback=reporter._runner_stats.emit,
            notification_callback=reporter.notify_from_runner,
            serialize_task_scans=serialize_task_scans,
        )
        self.runners[task_id] = runner
        threading.Thread(target=runner.run, daemon=True).start()
        return True

    def _check_and_start_queued(self):
        task_id = self._scheduler.peek_queued()
        if task_id is None:
            return

        active_count = sum(1 for task in self.tasks.values()
                           if task.status.is_active())
        settings = self._get_global_settings()
        max_parallel = max(
            1, int(getattr(settings, "max_parallel_tasks", 1) or 1))
        if active_count >= max_parallel:
            return
        if not self._scheduler.pop_queued(task_id):
            return

        task = self.tasks.get(task_id)
        if task is not None:
            self._actually_start_run(task_id, task.loop_enabled)

    def stop_task(self, task_id: str) -> bool:
        self._scheduler.cancel_scheduled(task_id)
        self._scheduler.stop_countdown(task_id)

        task = self.tasks.get(task_id)
        if task:
            task.loop_enabled = False
            operation_logger.log_task_stop(task_id, "controller.stop_task")

            if task.status == TaskStatus.QUEUED:
                self._scheduler.remove_queued(task_id)
                task.status = TaskStatus.IDLE
                task.error_message = ""
                self.task_status_changed.emit(task_id, TaskStatus.IDLE)
                self.save_loop_state()
                self.check_and_start_queued()
                return True

            if task.status in (TaskStatus.RUNNING, TaskStatus.PENDING,
                               TaskStatus.PAUSING, TaskStatus.WAITING_RESUME):
                task.status = TaskStatus.STOPPING
                self.task_status_changed.emit(task_id, TaskStatus.STOPPING)
            elif task.status == TaskStatus.COUNTDOWN:
                task.status = TaskStatus.IDLE
                self.task_status_changed.emit(task_id, TaskStatus.IDLE)
        self.save_loop_state()

        runner = self.runners.get(task_id)
        if runner:
            runner.stop()
            return True
        return task is not None

    def remove_runner(self, task_id: str):
        runner = self.runners.get(task_id)
        if runner is not None:
            runner.stop()
            worker = runner._thread
            if worker is not None and worker is not threading.current_thread():
                worker.join(timeout=0.5)
            self.runners.pop(task_id, None)

    def check_and_start_queued(self):
        self._check_and_start_queued()

    def request_pause(self, task_id: str) -> bool:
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
        task = self.tasks.get(task_id)
        runner = self.runners.get(task_id)
        if not task or not runner or task.status != TaskStatus.PAUSING:
            return False
        task.status = TaskStatus.RUNNING
        self.task_status_changed.emit(task_id, TaskStatus.RUNNING)
        runner.cancel_pause()
        operation_logger.log_task(task_id, "取消暂停")
        return True

    def load_loop_state(self) -> Dict[str, object]:
        try:
            with self._loop_state_path.open("r", encoding="utf-8") as file:
                data = json.load(file)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def schedule_restored_loop(self, task_id: str):
        self._scheduler.schedule_once(
            task_id,
            1000,
            lambda task_id=task_id: self._start_restored_loop(task_id))

    def _start_restored_loop(self, task_id: str):
        task = self.tasks.get(task_id)
        if not task or not task.loop_enabled or task.status != TaskStatus.IDLE:
            return
        delay = self._resolve_schedule_time(task)
        task.config.schedule_time = delay
        task.status = TaskStatus.COUNTDOWN
        self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)
        self._scheduler.start_countdown(task_id, delay)

    def _on_countdown_finished(self, task_id: str):
        task = self.tasks.get(task_id)
        if task and task.loop_enabled \
                and task.status == TaskStatus.COUNTDOWN:
            self._trigger_run(task_id, loop_mode=True)

    def _on_countdown_tick(self, task_id: str, remaining: int):
        task = self.tasks.get(task_id)
        if not task or not task.loop_enabled \
                or task.status != TaskStatus.COUNTDOWN:
            self._scheduler.stop_countdown(task_id)
            return
        task.countdown_remaining = remaining
        self.countdown_tick.emit(task_id, remaining)

    def _on_status_change(self, task_id: str, status: TaskStatus,
                          message: str):
        task = self.tasks.get(task_id)
        if task is None:
            return

        old_status = task.status
        task.status = status
        operation_logger.log_task_status_change(task_id, old_status.value,
                                                status.value, message or "")

        if status in (TaskStatus.RUNNING, TaskStatus.PENDING,
                      TaskStatus.PAUSING, TaskStatus.WAITING_RESUME):
            task.error_message = ""
            if task.start_time is None or old_status.is_finished():
                task.start_time = datetime.now()

        if status.is_finished():
            task.end_time = datetime.now()
            task.running_config = None
            task.config.last_run_end_time = task.end_time.isoformat()
            self._task_store.save_config(task_id, task.config)

            if status == TaskStatus.COMPLETED:
                if task.current_run_modules_done > 0:
                    task.current_run_total_modules = max(
                        task.current_run_total_modules,
                        task.current_run_modules_done)
                    task.current_run_modules_done = (
                        task.current_run_total_modules)

            self.run_finished.emit(task_id, status)

            if status == TaskStatus.COMPLETED and task.loop_enabled:
                if old_status in (TaskStatus.STOPPING, TaskStatus.PAUSING):
                    self.check_and_start_queued()
                    return
                delay = self._resolve_schedule_time(task)
                task.status = TaskStatus.COUNTDOWN
                self.task_status_changed.emit(task_id, TaskStatus.COUNTDOWN)
                self._scheduler.start_countdown(task_id, delay)
                self.check_and_start_queued()
                return

            self.check_and_start_queued()

        task.error_message = message if status == TaskStatus.FAILED else ""
        self.task_status_changed.emit(task_id, status)

        if status.is_finished():
            self.tasks_finished.emit()

    def _resolve_schedule_time(self, task: TaskInfo) -> int:
        if task.config.use_global_schedule:
            settings = self._get_global_settings()
            if settings.global_schedule_time:
                return max(1, int(settings.global_schedule_time))
        return max(1, int(task.config.schedule_time or 3600))

    def save_loop_state(self):
        state = {
            task.config.task_name: {
                "enabled": True,
                "interval": self._resolve_schedule_time(task),
            }
            for task in self.tasks.values() if task.loop_enabled
        }
        try:
            os.makedirs(os.path.dirname(self._loop_state_path), exist_ok=True)
            with self._loop_state_path.open("w", encoding="utf-8") as file:
                json.dump(state, file, ensure_ascii=False, indent=2)
            operation_logger.log_dbg(
                f"循环状态已保存 — {len(state)} 个循环任务, "
                f"path={os.path.basename(self._loop_state_path)}")
        except Exception as e:
            operation_logger.log_error("循环状态保存失败", exc=e)

    def cleanup(self):
        self._scheduler.shutdown()
        for runner in list(self.runners.values()):
            try:
                runner.stop()
            except Exception:
                pass

        wait_count = 0
        while wait_count < 50 and any(task.status.is_active()
                                      for task in self.tasks.values()):
            time.sleep(0.1)
            wait_count += 1

        self.save_loop_state()
        self.runners.clear()

