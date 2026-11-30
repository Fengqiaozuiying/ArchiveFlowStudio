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

import threading
from typing import Dict, Optional, List

from PySide6.QtCore import QObject, Signal

from ..models.task import TaskInfo, TaskConfig
from ..models.enums import TaskStatus
from ..models.settings import GlobalSettings
from ..models.group import TaskGroup
from ..utils.user_operation_logger import operation_logger
from .task_configuration_manager import TaskConfigurationManager
from .task_scheduler import TaskScheduler
from .task_store import TaskStore
from .task_group_manager import TaskGroupManager
from .task_lifecycle_coordinator import TaskLifecycleCoordinator
from .task_maintenance_manager import TaskMaintenanceManager
from .task_query_manager import TaskQueryManager
from .task_run_reporter import TaskRunReporter
from .task_template_manager import TaskTemplateManager
from .task_runner import TaskRunner


class TaskController(QObject):
    """任务控制器"""

    task_added = Signal(str)
    task_removed = Signal(str)
    task_status_changed = Signal(str, TaskStatus)
    task_progress_updated = Signal(str, int, int)
    task_log_received = Signal(str, str)
    task_tick_message = Signal(str, str, str, str)
    task_notification_requested = Signal(str, str)
    folder_added = Signal(str, dict)
    folder_updated = Signal(str, dict)
    task_settings_updated = Signal(str)
    task_module_progress = Signal(str, int,
                                  int)  # task_id, modules_done, modules_total
    statistics_updated = Signal()

    # 倒计时每秒 tick 信号 — 让 UI 更新剩余秒数
    countdown_tick = Signal(str, int)  # task_id, remaining_seconds

    # 组相关信号
    groups_changed = Signal()
    group_renamed = Signal(str)
    group_collapsed_changed = Signal(str)

    def __init__(
            self,
            config_path: str,
            configuration_manager: Optional[TaskConfigurationManager] = None):
        super().__init__()

        self.config_path = config_path
        self.tasks: Dict[str, TaskInfo] = {}
        self.runners: Dict[str, TaskRunner] = {}
        self._query_manager = TaskQueryManager(self.tasks)
        self._task_store = TaskStore()
        self._configuration_manager = (configuration_manager
                                       or TaskConfigurationManager())
        if configuration_manager is None:
            self._configuration_manager.load_global_settings()
        self._run_reporter = TaskRunReporter(self.tasks, self)
        self._run_reporter.task_log_received.connect(
            self.task_log_received.emit)
        self._run_reporter.task_tick_message.connect(
            self.task_tick_message.emit)
        self._run_reporter.task_notification_requested.connect(
            self.task_notification_requested.emit)
        self._run_reporter.folder_added.connect(self.folder_added.emit)
        self._run_reporter.folder_updated.connect(self.folder_updated.emit)
        self._run_reporter.task_progress_updated.connect(
            self.task_progress_updated.emit)
        self._run_reporter.task_module_progress.connect(
            self.task_module_progress.emit)
        self._run_reporter.statistics_updated.connect(
            self.statistics_updated.emit)
        self._scheduler = TaskScheduler(self)
        self._lock = threading.Lock()
        self._template_manager = TaskTemplateManager()
        self._is_cleaning = False

        self._group_manager = TaskGroupManager(self.tasks,
                                               self.save_task,
                                               parent=self)
        self.groups: Dict[str, TaskGroup] = self._group_manager.groups
        self._group_manager.groups_changed.connect(self.groups_changed.emit)
        self._group_manager.group_renamed.connect(self.group_renamed.emit)
        self._group_manager.group_collapsed_changed.connect(
            self.group_collapsed_changed.emit)
        self._lifecycle = TaskLifecycleCoordinator(
            tasks=self.tasks,
            runners=self.runners,
            scheduler=self._scheduler,
            task_store=self._task_store,
            run_reporter=self._run_reporter,
            get_global_settings=self._configuration_manager.
            get_global_settings,
            validate_task_config=(
                self._configuration_manager.validate_task_config),
            parent=self,
        )
        self._lifecycle.countdown_tick.connect(self.countdown_tick.emit)
        self._lifecycle.task_status_changed.connect(
            self.task_status_changed.emit)
        self._maintenance = TaskMaintenanceManager(
            tasks=self.tasks,
            task_store=self._task_store,
            group_manager=self._group_manager,
            get_global_settings=(
                self._configuration_manager.get_global_settings),
            load_loop_state=self._lifecycle.load_loop_state,
            schedule_restored_loop=self._lifecycle.schedule_restored_loop,
            save_loop_state=self._lifecycle.save_loop_state,
            lock=self._lock,
            parent=self,
        )
        self._maintenance.task_added.connect(self.task_added.emit)
        self._maintenance.task_removed.connect(self.task_removed.emit)
        self._maintenance.task_status_changed.connect(
            self.task_status_changed.emit)
        self._lifecycle.tasks_finished.connect(
            self._maintenance.cleanup_old_completed_tasks)
        self._load_groups()
        self._maintenance.load_saved_tasks()
        self._rebuild_group_task_orders()

    def set_notifications_enabled(self, enabled: bool):
        self._run_reporter.set_notifications_enabled(enabled)

    # ==================================================================
    # 任务增删
    # ==================================================================

    def add_task(self, config: TaskConfig, group_id: str | None = None) -> str:
        tid = self._maintenance.add_task(config, group_id)
        self._maintenance.cleanup_old_completed_tasks()
        return tid

    def start_task_once(self, task_id: str) -> bool:
        return self._lifecycle.start_task_once(task_id)

    def start_task_loop(self, task_id: str) -> bool:
        return self._lifecycle.start_task_loop(task_id)

    def trigger_run_now(self, task_id: str) -> bool:
        return self._lifecycle.trigger_run_now(task_id)

    def stop_loop(self, task_id: str) -> bool:
        return self._lifecycle.stop_loop(task_id)

    # ==================================================================
    # 暂停 / 继续 / 停止
    # ==================================================================

    def stop_task(self, task_id: str) -> bool:
        return self._lifecycle.stop_task(task_id)

    def remove_task(self, task_id: str) -> bool:
        if task_id in self.tasks:
            self._scheduler.cancel_scheduled(task_id)
            self._scheduler.stop_countdown(task_id)
            task_name = self.tasks[task_id].config.task_name
            group_id = self.tasks[task_id].config.group_id

            operation_logger.log_task(task_id, "删除任务", f"name={task_name}")

            # 从队列中移除
            self._scheduler.remove_queued(task_id)

            with self._lock:
                del self.tasks[task_id]
            self._lifecycle.remove_runner(task_id)
            self._maintenance.delete_task_file(task_name)
            self._lifecycle.save_loop_state()

            self._group_manager.remove_task(task_id, group_id)

            self.task_removed.emit(task_id)
            self._lifecycle.check_and_start_queued()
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
        return self._lifecycle.request_pause(task_id)

    def request_resume(self, task_id: str) -> bool:
        return self._lifecycle.request_resume(task_id)

    def cancel_pause(self, task_id: str) -> bool:
        return self._lifecycle.cancel_pause(task_id)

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
        renamed = self._maintenance.rename_task(task_id, new_name)
        if renamed:
            self.task_settings_updated.emit(task_id)
        return renamed

    # ==================================================================
    # 任务查询
    # ==================================================================

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self._query_manager.get_task(task_id)

    def get_all_tasks(self) -> Dict[str, TaskInfo]:
        return self._query_manager.get_all_tasks()

    def get_active_tasks(self) -> Dict[str, TaskInfo]:
        return self._query_manager.get_active_tasks()

    def get_completed_tasks(self) -> Dict[str, TaskInfo]:
        return self._query_manager.get_completed_tasks()

    def get_countdown_tasks(self) -> Dict[str, TaskInfo]:
        return self._query_manager.get_countdown_tasks()

    def get_queued_task_ids(self) -> List[str]:
        return self._scheduler.queued_task_ids()

    def get_running_tasks(self) -> Dict[str, TaskInfo]:
        return self._query_manager.get_running_tasks()

    def get_task_count(self) -> int:
        return self._query_manager.get_task_count()

    def get_active_count(self) -> int:
        return self._query_manager.get_active_count()

    # ==================================================================
    # 持久化
    # ==================================================================

    def save_task(self, task_id: str) -> bool:
        return self._maintenance.save_task(task_id)

    # ==================================================================
    # 文件夹列表
    # ==================================================================

    def clear_task_folders(self, task_id: str) -> bool:
        """清空任务的文件夹列表（仅运行时数据，不影响已保存的配置）。"""
        task = self.tasks.get(task_id)
        if task is None:
            return False
        task.folders = []
        task.total_folders = 0
        task.processed_folders = 0
        task.progress_total = 0
        task._folder_offset = 0
        task.stats.total = 0
        task.stats.processed = 0
        return True

    # ==================================================================
    # 文件夹右键菜单控制 (优先处理 / 处理前暂停 / 此次跳过 / 恢复处理)
    # ==================================================================

    def _folder_runner_index(self, task_id: str, gui_index: int):
        """把界面上的文件夹序号映射到当前运行器 folder_list 的原始序号。"""
        task = self.tasks.get(task_id)
        if task is None:
            return None
        offset = getattr(task, "_folder_offset", 0)
        raw_index = gui_index - offset
        if raw_index < 1:
            return None
        return raw_index

    def mark_folder_skip(self, task_id: str, gui_index: int) -> bool:
        runner = self.runners.get(task_id)
        raw_index = self._folder_runner_index(task_id, gui_index)
        if runner is None or raw_index is None:
            return False
        runner.mark_folder_skip(raw_index)
        return True

    def cancel_folder_skip(self, task_id: str, gui_index: int) -> bool:
        runner = self.runners.get(task_id)
        raw_index = self._folder_runner_index(task_id, gui_index)
        if runner is None or raw_index is None:
            return False
        runner.cancel_folder_skip(raw_index)
        return True

    def mark_folder_priority(self, task_id: str, gui_index: int) -> bool:
        runner = self.runners.get(task_id)
        raw_index = self._folder_runner_index(task_id, gui_index)
        if runner is None or raw_index is None:
            return False
        runner.mark_folder_priority(raw_index)
        return True

    def mark_folder_pause_before(self, task_id: str, gui_index: int) -> bool:
        runner = self.runners.get(task_id)
        raw_index = self._folder_runner_index(task_id, gui_index)
        if runner is None or raw_index is None:
            return False
        runner.mark_folder_pause_before(raw_index)
        return True

    def cancel_folder_pause_before(self, task_id: str, gui_index: int) -> bool:
        runner = self.runners.get(task_id)
        raw_index = self._folder_runner_index(task_id, gui_index)
        if runner is None or raw_index is None:
            return False
        runner.cancel_folder_pause_before(raw_index)
        return True

    # ==================================================================
    # 机器模板
    # ==================================================================

    def get_machine_templates(self) -> Dict[str, dict]:
        return self._template_manager.get_machine_templates()

    def get_machine_template(self, name: str) -> Optional[dict]:
        return self._template_manager.get_machine_template(name)

    def save_machine_template(self,
                              name: str,
                              config: TaskConfig,
                              overwrite: bool = False) -> str:
        return self._template_manager.save_machine_template(
            name, config, overwrite)

    def get_machine_names(self) -> List[str]:
        return self._template_manager.get_machine_names()

    def get_machines(self) -> List[dict]:
        return self._template_manager.get_machines()

    # ==================================================================
    # 全局设置
    # ==================================================================

    def get_global_settings(self) -> GlobalSettings:
        return self._configuration_manager.get_global_settings()

    # ==================================================================
    # 组管理
    # ==================================================================

    def _load_groups(self):
        self._group_manager.load()

    def _save_groups(self):
        self._group_manager.save()

    def _rebuild_group_task_orders(self):
        self._group_manager.rebuild_task_orders()

    def create_group(self, name: str) -> str:
        return self._group_manager.create_group(name)

    def rename_group(self, group_id: str, new_name: str) -> bool:
        return self._group_manager.rename_group(group_id, new_name)

    def delete_group(self, group_id: str) -> bool:
        return self._group_manager.delete_group(group_id)

    def toggle_group_collapsed(self, group_id: str) -> bool:
        return self._group_manager.toggle_group_collapsed(group_id)

    def move_task_to_group(self, task_id: str, target_group_id: str) -> bool:
        return self._group_manager.move_task_to_group(task_id, target_group_id)

    def reorder_tasks_in_group(self, group_id: str,
                               new_order: List[str]) -> bool:
        return self._group_manager.reorder_tasks(group_id, new_order)

    def reorder_groups(self, new_order: List[str]) -> bool:
        return self._group_manager.reorder_groups(new_order)

    def sort_group_tasks(self, group_id: str, sort_mode: str) -> bool:
        return self._group_manager.sort_group_tasks(group_id, sort_mode)

    def move_task_in_group(self, task_id: str, group_id: str,
                           direction: int) -> bool:
        return self._group_manager.move_task(task_id, group_id, direction)

    def get_group(self, group_id: str) -> Optional[TaskGroup]:
        return self._group_manager.get_group(group_id)

    def get_all_groups(self) -> Dict[str, TaskGroup]:
        return self._group_manager.get_all_groups()

    def get_task_order_in_group(self, group_id: str) -> List[str]:
        return self._group_manager.get_task_order(group_id)

    def clone_task(self, task_id: str) -> Optional[str]:
        return self._maintenance.clone_task(task_id)

    def cleanup(self):
        if self._is_cleaning:
            return
        self._is_cleaning = True

        self._lifecycle.cleanup()
        self.tasks.clear()
        self._is_cleaning = False
