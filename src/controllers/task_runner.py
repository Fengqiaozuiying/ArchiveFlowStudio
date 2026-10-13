# src/controllers/task_runner.py
"""
任务运行器 - 在独立线程中运行归档任务
"""

import threading
import queue
import logging
import time
from typing import Callable, Optional

from ..models.task import TaskStatus, TaskConfig
from ..core.archive_manager import LogArchiveManager, ModuleContext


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
        self.status_callback(self.task_id, TaskStatus.PAUSED, "任务将在当前文件夹完成后暂停")
        return True

    def resume(self):
        if not self._running:
            return False
        self._pause_event.clear()
        self.status_callback(self.task_id, TaskStatus.RUNNING, "任务继续执行")
        return True

    def update_config(self, new_config: TaskConfig):
        self.task_config = new_config

    def run(self):
        self._running = True

        try:
            self.status_callback(self.task_id, TaskStatus.RUNNING, "任务启动中...")
            self.log_callback(self.task_id, "=" * 60)
            self.log_callback(self.task_id,
                              f"任务 [{self.task_config.task_name}] 开始执行")
            self.log_callback(self.task_id, "=" * 60)

            self._start_log_processor()

            gui_ctx = None
            if self.tick_callback is not None:
                gui_ctx = ModuleContext(logger=None,
                                        backend='gui',
                                        tick_callback=lambda text: self.
                                        tick_callback(self.task_id, text))

            with LogArchiveManager(
                    self.task_config,
                    progress_callback=lambda current, total: self.
                    progress_callback(self.task_id, current, total),
                    module_context=gui_ctx) as lam:
                self._lam = lam
                lam.stop_event = self._stop_event
                lam.pause_event = self._pause_event
                lam.logger.addHandler(self._create_queue_handler())

                if hasattr(lam, 'folder_list'):
                    folders = lam.folder_list
                    self.log_callback(self.task_id, f"找到 {len(folders)} 个文件夹")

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
                    self.status_callback(self.task_id, TaskStatus.INTERRUPTED,
                                         "任务被中断")
                    self.log_callback(self.task_id, "任务被用户中断")
                    return

                lam.run()

                self._stop_log_processor()

                if self._stop_event.is_set():
                    self.status_callback(self.task_id, TaskStatus.INTERRUPTED,
                                         "任务被中断")
                    self.log_callback(self.task_id, "任务被用户中断")
                else:
                    self.status_callback(self.task_id, TaskStatus.COMPLETED,
                                         "任务完成")
                    self.log_callback(self.task_id, "=" * 60)
                    self.log_callback(
                        self.task_id,
                        f"任务 [{self.task_config.task_name}] 执行完成")
                    self.log_callback(self.task_id, "=" * 60)

        except Exception as e:
            import traceback
            error_msg = f"任务执行失败: {str(e)}"
            self.log_callback(self.task_id, f"错误: {error_msg}")
            self.log_callback(self.task_id, traceback.format_exc())
            self.status_callback(self.task_id, TaskStatus.FAILED, error_msg)
        finally:
            self._running = False

    def _create_queue_handler(self) -> logging.Handler:

        class QueueHandler(logging.Handler):

            def __init__(self, queue):
                super().__init__()
                self.queue = queue
                self.setFormatter(logging.Formatter('%(message)s'))

            def emit(self, record):
                try:
                    msg = self.format(record)
                    if msg and not msg.isspace():
                        self.queue.put_nowait(msg)
                except Exception:
                    pass

        return QueueHandler(self._log_queue)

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
