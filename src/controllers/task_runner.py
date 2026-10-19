# src/controllers/task_runner.py
"""
任务运行器 - 在独立线程中运行归档任务
"""

import threading
import queue
import logging
import time
from typing import Callable, Optional

from PySide6.QtCore import QCoreApplication

from ..models.task import TaskStatus, TaskConfig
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
                 tick_callback: Optional[Callable] = None):
        self.task_config = task_config
        self.task_id = task_id
        self.status_callback = status_callback
        self.log_callback = log_callback
        self.folder_callback = folder_callback
        self.progress_callback = progress_callback
        self.tick_callback = tick_callback
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._lam = None
        self._running = False
        self._log_queue: queue.Queue = queue.Queue()
        self._log_thread: Optional[threading.Thread] = None
        self._folder_lock = threading.Lock()

    def stop(self):
        self._stop_event.set()
        if self._lam:
            try:
                self._lam.interrupted = True
                self._lam.stop_event = self._stop_event
            except Exception:
                pass

    def pause(self):
        if not self._running:
            return False
        self._pause_event.set()
        self.status_callback(
            self.task_id, TaskStatus.PAUSED,
            QCoreApplication.translate("TaskRunner", "任务将在当前文件夹完成后暂停"))
        return True

    def resume(self):
        if not self._running:
            return False
        self._pause_event.clear()
        self.status_callback(
            self.task_id, TaskStatus.RUNNING,
            QCoreApplication.translate("TaskRunner", "任务继续执行"))
        return True

    def update_config(self, new_config: TaskConfig):
        self.task_config = new_config

    def _on_folder_module_status(self, folder_index: int, module_name: str,
                                 display_name: str, action: str, extra: dict):
        """核心层 → GUI 层的文件夹模块状态桥接"""
        from ..models.enums import ModuleExecStatus
        from datetime import datetime

        status_value = {
            "start": ModuleExecStatus.RUNNING.value,
            "done": ModuleExecStatus.COMPLETED.value,
            "fail": ModuleExecStatus.FAILED.value,
            "skip": ModuleExecStatus.SKIPPED.value,
        }.get(action, ModuleExecStatus.WAITING.value)

        error_message = extra.get("error_message", "") if isinstance(
            extra, dict) else ""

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

    def run(self):
        self._running = True
        save_handler: Optional[logging.Handler] = None

        try:
            self.status_callback(
                self.task_id, TaskStatus.RUNNING,
                QCoreApplication.translate("TaskRunner", "任务启动中..."))
            self.log_callback(self.task_id, "=" * 60)
            self.log_callback(
                self.task_id,
                _tr_ph(
                    QCoreApplication.translate("TaskRunner", "任务 [%1] 开始执行"),
                    self.task_config.task_name))
            self.log_callback(self.task_id, "=" * 60)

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
                lam.pause_event = self._pause_event
                lam.logger.addHandler(self._create_queue_handler())

                if self.task_config.log_save_enabled:
                    save_handler = self._create_save_file_handler(
                        lam.logger, self.task_config.log_save_path)
                    if save_handler:
                        lam.logger.addHandler(save_handler)
                        # lam.logger.info(
                        #     _tr_ph(
                        #         QCoreApplication.translate(
                        #             "TaskRunner", "[LogSave]  启用额外日志保存 -> %1"),
                        #         self.task_config.log_save_path))

                if hasattr(lam, 'folder_list'):
                    folders = lam.folder_list
                    # self.log_callback(
                    #     self.task_id,
                    #     _tr_ph(
                    #         QCoreApplication.translate("TaskRunner",
                    #                                    "找到 %1 个文件夹"),
                    #         len(folders)))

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

                if self._stop_event.is_set():
                    self.status_callback(
                        self.task_id, TaskStatus.INTERRUPTED,
                        QCoreApplication.translate("TaskRunner", "任务被中断"))
                    self.log_callback(
                        self.task_id,
                        QCoreApplication.translate("TaskRunner", "任务被用户中断"))
                    return

                lam.run()

                self._stop_log_processor()

                if self._stop_event.is_set():
                    self.status_callback(
                        self.task_id, TaskStatus.INTERRUPTED,
                        QCoreApplication.translate("TaskRunner", "任务被中断"))
                    self.log_callback(
                        self.task_id,
                        QCoreApplication.translate("TaskRunner", "任务被用户中断"))
                else:
                    self.status_callback(
                        self.task_id, TaskStatus.COMPLETED,
                        QCoreApplication.translate("TaskRunner", "任务完成"))
                    self.log_callback(self.task_id, "=" * 60)
                    self.log_callback(
                        self.task_id,
                        _tr_ph(
                            QCoreApplication.translate("TaskRunner",
                                                       "任务 [%1] 执行完成"),
                            self.task_config.task_name))
                    self.log_callback(self.task_id, "=" * 60)

        except Exception as e:
            import traceback
            error_msg = _tr_ph(
                QCoreApplication.translate("TaskRunner", "任务执行失败: %1"), str(e))
            self.log_callback(
                self.task_id,
                _tr_ph(QCoreApplication.translate("TaskRunner", "错误: %1"),
                       error_msg))
            self.log_callback(self.task_id, traceback.format_exc())
            self.status_callback(self.task_id, TaskStatus.FAILED, error_msg)
        finally:
            if save_handler and self._lam:
                try:
                    self._lam.logger.removeHandler(save_handler)
                    save_handler.close()
                except Exception:
                    pass
            self._running = False

    def _create_queue_handler(self) -> logging.Handler:

        class QueueHandler(logging.Handler):

            def __init__(self, queue):
                super().__init__()
                self.queue = queue
                self.setFormatter(logging.Formatter('%(message)s'))

            def emit(self, record):
                try:
                    if getattr(record, 'store_log', False):
                        return
                    msg = self.format(record)
                    module_name = getattr(record, 'from_module', None)
                    if module_name:
                        ts = time.strftime('%H:%M:%S',
                                           time.localtime(record.created))
                        msg = f"<{ts}> [{module_name}] {msg}"
                    if msg and not msg.isspace():
                        self.queue.put_nowait(msg)
                except Exception:
                    pass

        return QueueHandler(self._log_queue)

    def _create_save_file_handler(self, logger: logging.Logger,
                                  save_path: str) -> Optional[logging.Handler]:
        """
        创建额外的文件保存 Handler。

        save_path 始终当作目录处理 — 在里面自动按 YYYY-MM-DD 创建子文件夹,
        文件名 TaskName_HHMMSS.log。任何异常只打 warning,
        不影响主任务。
        """
        import time as _time
        from pathlib import Path

        target = (save_path or "").strip()
        if not target:
            return None

        try:
            base_dir = Path(target)
            today_dir = base_dir / _time.strftime('%Y-%m-%d',
                                                  _time.localtime())
            today_dir.mkdir(parents=True, exist_ok=True)
            fname = f"{self.task_config.task_name}_{_time.strftime('%H%M%S', _time.localtime())}.log"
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
