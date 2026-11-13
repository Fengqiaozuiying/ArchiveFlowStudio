# src/controllers/task_runner.py
"""
任务运行器 - 在独立线程中运行归档任务

暂停/停止采用"请求标记 + 当前模块/文件夹完成后检查"的合作式模型，
避免硬中断造成状态不一致。
"""

import threading
import queue
import logging
import time
from typing import Callable, Optional

from PySide6.QtCore import QCoreApplication

from ..models.task import TaskConfig
from ..models.enums import TaskStatus
from ..core.archive_manager import LogArchiveManager, ModuleContext


def _tr_ph(text: str, *args) -> str:
    for i, arg in enumerate(args, 1):
        text = text.replace(f"%{i}", str(arg))
    return text


class TaskRunner:
    """在独立线程中运行归档任务"""

    def __init__(self,
                 task_config: TaskConfig,
                 task_id: str,
                 status_callback: Callable,
                 log_callback: Callable,
                 folder_callback: Callable,
                 progress_callback: Callable,
                 module_callback: Callable,
                 tick_callback: Optional[Callable] = None,
                 stats_callback: Optional[Callable] = None):
        self.task_config = task_config
        self.task_id = task_id
        self.status_callback = status_callback
        self.log_callback = log_callback
        self.folder_callback = folder_callback
        self.progress_callback = progress_callback
        self.module_callback = module_callback
        self.tick_callback = tick_callback
        self.stats_callback = stats_callback

        self._stop_event = threading.Event()
        self._pause_flag = threading.Event()  # true = 请求暂停, 当前模块完后进入等待
        self._resume_event = threading.Event()  # true = 继续执行
        self._resume_event.set()  # 初始为"不暂停"状态
        self._lam = None
        self._running = False
        self._pause_ack = threading.Event()  # Runner 内部标记：已进入暂停等待
        self._log_queue: queue.Queue = queue.Queue()
        self._log_thread: Optional[threading.Thread] = None
        self._folder_lock = threading.Lock()
        self._modules_done = 0
        self._modules_total = 0
        self._module_stats_accum: dict = {}

    # ------------------------------------------------------------------
    # 外部控制 (线程安全, 可在 GUI 线程调用)
    # ------------------------------------------------------------------

    def stop(self):
        """请求强制停止"""
        self._stop_event.set()
        self._pause_flag.set()
        self._resume_event.set()
        if self._lam:
            try:
                self._lam.interrupted = True
                self._lam.stop_event = self._stop_event
            except Exception:
                pass

    def request_pause(self):
        """发出暂停请求 (当前模块完成后生效)"""
        if not self._running:
            return False
        if self._pause_flag.is_set():
            return True
        self._pause_flag.set()
        self.status_callback(
            self.task_id, TaskStatus.PAUSING,
            QCoreApplication.translate("TaskRunner", "已请求暂停, 当前模块完成后生效"))
        return True

    def cancel_pause(self):
        """取消待暂停状态 → 继续正常运行"""
        if not self._running:
            return False
        if not self._pause_flag.is_set():
            return True
        self._pause_flag.clear()
        self._resume_event.set()
        self.status_callback(
            self.task_id, TaskStatus.RUNNING,
            QCoreApplication.translate("TaskRunner", "已取消暂停, 继续运行"))
        return True

    def resume(self):
        """从 WAITING_RESUME 状态继续"""
        self._pause_flag.clear()
        self._resume_event.set()
        self._pause_ack.clear()
        self.status_callback(
            self.task_id, TaskStatus.RUNNING,
            QCoreApplication.translate("TaskRunner", "任务继续执行"))
        return True

    def is_waiting_resume(self) -> bool:
        """线程是否已进入暂停等待状态"""
        return self._pause_ack.is_set() and not self._stop_event.is_set()

    def update_config(self, new_config: TaskConfig):
        self.task_config = new_config

    # ------------------------------------------------------------------
    # 运行入口 (在独立线程执行)
    # ------------------------------------------------------------------

    def run(self):
        self._running = True
        task_file_handler: Optional[logging.Handler] = None
        self._modules_done = 0
        self._modules_total = self._estimate_total_modules()

        try:
            self.status_callback(
                self.task_id, TaskStatus.RUNNING,
                QCoreApplication.translate("TaskRunner", "任务启动中..."))
            self._emit_log("=" * 60)
            self._emit_log(
                _tr_ph(
                    QCoreApplication.translate("TaskRunner", "任务 [%1] 开始执行"),
                    self.task_config.task_name))
            self._emit_log("=" * 60)

            self._start_log_processor()

            gui_ctx = None
            if self.tick_callback is not None:
                gui_ctx = ModuleContext(logger=None,
                                        backend='gui',
                                        tick_callback=lambda t, x, c="": self.
                                        tick_callback(self.task_id, t, x, c))

            with LogArchiveManager(
                    self.task_config,
                    progress_callback=lambda current, total: self.
                    progress_callback(self.task_id, current, total),
                    module_context=gui_ctx,
                    folder_status_callback=self._on_folder_module_status
            ) as lam:
                self._lam = lam
                lam.stop_event = self._stop_event
                lam.pause_event = self._pause_flag

                lam.logger.addHandler(
                    self._create_queue_handler(debug=self.task_config.debug))

                from ..utils.logger import create_task_log_handler
                task_file_handler = create_task_log_handler(
                    self.task_config.task_name, debug=self.task_config.debug)
                lam.logger.addHandler(task_file_handler)

                if hasattr(lam, 'folder_list'):
                    folders = lam.folder_list
                    for i, folder in enumerate(folders):
                        if self._stop_event.is_set():
                            break

                        folder_info = {
                            'index':
                            i + 1,
                            'name':
                            folder.new_name,
                            'path':
                            folder.orig_path,
                            'modified_time':
                            time.strftime('%Y-%m-%d %H:%M:%S',
                                          time.localtime(folder.m_time))
                        }
                        self.folder_callback(self.task_id, folder_info)

                    self.progress_callback(self.task_id, 0, len(folders))

                    module_count = self._estimate_total_modules()
                    if module_count > 0:
                        max_folders = getattr(self.task_config,
                                              'max_folders_per_run', 0)
                        effective_folders = len(folders)
                        if max_folders and max_folders > 0:
                            effective_folders = min(len(folders), max_folders)
                        self._modules_total = module_count * max(
                            1, effective_folders)
                    if self._modules_total > 0:
                        self.module_callback(
                            self.task_id, {
                                'modules_done': 0,
                                'modules_total': self._modules_total
                            })

                if self._stop_event.is_set():
                    self._finish_interrupted()
                    return

                lam.run()

                self._stop_log_processor()

            if self._stop_event.is_set():
                self._emit_stats()
                self._finish_interrupted()
            else:
                self._emit_stats()
                self.status_callback(
                    self.task_id, TaskStatus.COMPLETED,
                    QCoreApplication.translate("TaskRunner", "任务完成"))
                self._emit_log("=" * 60)
                self._emit_log(
                    _tr_ph(
                        QCoreApplication.translate("TaskRunner",
                                                   "任务 [%1] 执行完成"),
                        self.task_config.task_name))
                self._emit_log("=" * 60)

        except Exception as e:
            import traceback
            error_msg = _tr_ph(
                QCoreApplication.translate("TaskRunner", "任务执行失败: %1"), str(e))
            self._emit_log(error_msg, level='ERROR')
            self._emit_log(traceback.format_exc(), level='ERROR')
            self._emit_stats()
            self.status_callback(self.task_id, TaskStatus.FAILED, error_msg)
        finally:
            if task_file_handler and self._lam:
                try:
                    self._lam.logger.removeHandler(task_file_handler)
                    task_file_handler.close()
                except Exception:
                    pass
            self._running = False
            self._pause_ack.set()

    # ------------------------------------------------------------------
    # 核心 → GUI 桥接 (被 Lam 调用)
    # ------------------------------------------------------------------

    def _on_folder_module_status(self, folder_index: int, module_name: str,
                                 display_name: str, action: str, extra: dict):
        from ..models.enums import ModuleExecStatus
        from datetime import datetime

        if action == "folder_done":
            self.module_callback(
                self.task_id, {
                    'folders_done': extra.get('folders_done', 0),
                    'folders_total': extra.get('folders_total', 0),
                })
            return

        status_value = {
            "start": ModuleExecStatus.RUNNING.value,
            "done": ModuleExecStatus.COMPLETED.value,
            "fail": ModuleExecStatus.FAILED.value,
            "skip": ModuleExecStatus.SKIPPED.value,
            "skip_on_failure": ModuleExecStatus.SKIPPED_ON_FAILURE.value,
            "aborted": ModuleExecStatus.ABORTED.value,
            "skip_after_interrupt":
            ModuleExecStatus.SKIPPED_AFTER_INTERRUPT.value,
        }.get(action, ModuleExecStatus.WAITING.value)

        error_message = extra.get("error_message", "") if isinstance(
            extra, dict) else ""

        if action in ("done", "skip", "skip_on_failure", "fail", "aborted",
                      "skip_after_interrupt"):
            self._modules_done += 1
            self.module_callback(
                self.task_id, {
                    'modules_done': self._modules_done,
                    'modules_total': self._modules_total
                })

            entry = self._get_or_create_stats_entry(module_name, display_name)
            entry["run_count"] = entry.get("run_count", 0) + 1
            if action == "done":
                entry["success_count"] = entry.get("success_count", 0) + 1
            elif action == "fail":
                entry["failed_count"] = entry.get("failed_count", 0) + 1
            elif action == "skip":
                entry["skipped_count"] = entry.get("skipped_count", 0) + 1
            elif action == "skip_on_failure":
                entry["skipped_count"] = entry.get("skipped_count", 0) + 1
            elif action == "aborted":
                entry["aborted_count"] = entry.get("aborted_count", 0) + 1

            if self._pause_flag.is_set() and not self._stop_event.is_set() \
                    and action == "done":
                self.status_callback(
                    self.task_id, TaskStatus.WAITING_RESUME,
                    QCoreApplication.translate("TaskRunner", "当前模块完成, 任务暂停"))
                self._pause_ack.set()

        with self._folder_lock:
            folder_info = {
                'index': folder_index,
                'module_update': {
                    'module_name': module_name,
                    'display_name': display_name,
                    'action': action,
                    'status': status_value,
                    'error_message': error_message,
                    'timestamp': datetime.now().isoformat(),
                }
            }
        self.folder_callback(self.task_id, folder_info)

    def _get_or_create_stats_entry(self, module_name: str,
                                   display_name: str) -> dict:
        if module_name not in self._module_stats_accum:
            self._module_stats_accum[module_name] = {
                "module_name": module_name,
                "display_name": display_name,
                "success_count": 0,
                "failed_count": 0,
                "skipped_count": 0,
                "aborted_count": 0,
                "run_count": 0,
            }
        else:
            if not self._module_stats_accum[module_name].get("display_name"):
                self._module_stats_accum[module_name][
                    "display_name"] = display_name
        return self._module_stats_accum[module_name]

    def _emit_stats(self):
        if self.stats_callback is None:
            return
        if not self._module_stats_accum:
            return
        try:
            self.stats_callback(
                self.task_id,
                list(self._module_stats_accum.values()),
            )
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------

    def _emit_log(self, msg: str, level: str = 'INFO'):
        ts = time.strftime('%Y-%m-%d %H:%M:%S')
        lvl = level.upper()
        self.log_callback(self.task_id, f"[{ts}] [{lvl:<4}]   {msg}")

    def _estimate_total_modules(self) -> int:
        cfg = self.task_config
        names = cfg.module_order or list(cfg.modules.keys())
        enabled = [n for n in names if cfg.is_module_enabled(n)]
        return len(enabled)

    def _finish_interrupted(self):
        self.status_callback(
            self.task_id, TaskStatus.INTERRUPTED,
            QCoreApplication.translate("TaskRunner", "任务被强制中止"))
        self._emit_log("=" * 60, level='WARN')
        self._emit_log(QCoreApplication.translate("TaskRunner", "任务被用户强制中止"),
                       level='WARN')
        self._emit_log("=" * 60, level='WARN')

    def _create_queue_handler(self, debug: bool = False) -> logging.Handler:

        class QueueHandler(logging.Handler):

            def __init__(self, queue, handler_debug=False):
                super().__init__()
                self.queue = queue
                self.setLevel(logging.DEBUG if handler_debug else logging.INFO)
                self.setFormatter(logging.Formatter('%(message)s'))

            def emit(self, record):
                try:
                    if getattr(record, 'store_log', False):
                        return
                    cat = getattr(record, 'category', None)
                    raw_msg = record.getMessage()
                    if cat and not raw_msg.startswith(f'[{cat}]'):
                        record.msg = f'[{cat}] {raw_msg}'
                    msg = self.format(record)
                    if msg and not msg.isspace():
                        ts = time.strftime('%Y-%m-%d %H:%M:%S',
                                           time.localtime(record.created))
                        lvl = logging._levelToName.get(record.levelno,
                                                       record.levelname)
                        self.queue.put_nowait(f"[{ts}] [{lvl:<4}]   {msg}")
                except Exception:
                    pass

        return QueueHandler(self._log_queue, debug)

    def _create_save_file_handler(self, logger: logging.Logger,
                                  save_path: str) -> Optional[logging.Handler]:
        from pathlib import Path

        target = (save_path or "").strip()
        if not target:
            return None

        try:
            base_dir = Path(target)
            today_dir = base_dir / time.strftime('%Y-%m-%d', time.localtime())
            today_dir.mkdir(parents=True, exist_ok=True)
            fname = f"{self.task_config.task_name}_{time.strftime('%H%M%S', time.localtime())}.log"
            target_file = today_dir / fname

            handler = logging.FileHandler(str(target_file), encoding='utf-8')
            handler.setLevel(logging.DEBUG)
            handler.setFormatter(
                logging.Formatter(
                    '[%(asctime)s] [%(levelname)-4s] %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S'))
            return handler

        except Exception as exc:
            try:
                logger.warning(
                    _tr_ph(
                        QCoreApplication.translate(
                            "TaskRunner", "[LogSave] 无法创建额外日志目录 %1: %2"),
                        save_path, exc))
            except Exception:
                pass
            return None

    def _start_log_processor(self):
        self._log_thread = threading.Thread(target=self._process_log_queue,
                                            daemon=True)
        self._log_thread.start()

    def _stop_log_processor(self):
        self._log_queue.put(None)
        if self._log_thread and self._log_thread.is_alive():
            self._log_thread.join(timeout=2.0)

    def _process_log_queue(self):
        while self._running or not self._log_queue.empty():
            try:
                msg = self._log_queue.get(timeout=0.1)
                if msg is None:
                    break
                if msg:
                    self.log_callback(self.task_id, msg)
            except queue.Empty:
                continue
            except Exception:
                break
