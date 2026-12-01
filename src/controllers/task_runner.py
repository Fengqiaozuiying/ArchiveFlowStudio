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
from ..core.archive_manager import LogArchiveManager
from ..core.control_event import ControlEvent
from ..core.module_context import ModuleContext


def _tr_ph(text: str, *args) -> str:
    for i, arg in enumerate(args, 1):
        text = text.replace(f"%{i}", str(arg))
    return text


class TaskRunner:
    """在独立线程中运行归档任务"""

    # Shared across runners and released as soon as LogArchiveManager scans.
    _folder_scan_lock = threading.Lock()

    def __init__(self,
                 task_config: TaskConfig,
                 task_id: str,
                 status_callback: Callable,
                 log_callback: Callable,
                 folder_callback: Callable,
                 progress_callback: Callable,
                 module_callback: Callable,
                 tick_callback: Optional[Callable] = None,
                 stats_callback: Optional[Callable] = None,
                 notification_callback: Optional[Callable[[str, str],
                                                          bool]] = None,
                 serialize_task_scans: bool = True):
        self.task_config = task_config
        self.task_id = task_id
        self.status_callback = status_callback
        self.log_callback = log_callback
        self.folder_callback = folder_callback
        self.progress_callback = progress_callback
        self.module_callback = module_callback
        self.tick_callback = tick_callback
        self.stats_callback = stats_callback
        self.notification_callback = notification_callback
        self.serialize_task_scans = serialize_task_scans

        self._control = ControlEvent()
        self._lam = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_called = False
        self._log_queue: queue.Queue = queue.Queue()
        self._log_thread: Optional[threading.Thread] = None
        self._folder_lock = threading.Lock()
        self._modules_done = 0
        self._modules_total = 0
        self._module_stats_accum: dict = {}

    # ------------------------------------------------------------------
    # 外部控制 (线程安全, 可在 GUI 线程调用)
    # ------------------------------------------------------------------

    def stop(self, timeout: float = 30.0):
        """请求强制停止，带超时兜底。

        先发合作式停止信号，然后由后台监督线程等待最多 timeout 秒。
        如果超时仍未退出（说明某个模块忘了检查中断标志），
        打 Error 日志、强制标记 _running=False，外部 TaskController 会将状态置为 INTERRUPTED。
        本方法不会阻塞 GUI 或调用线程。
        """
        self._stop_called = True
        self._control.request_stop()

        t = self._thread
        if t is not None and t.is_alive():

            def watch_stop():
                t.join(timeout=timeout)
                if t.is_alive():
                    self._emit_log(QCoreApplication.translate(
                        "TaskRunner",
                        "警告: 合作式停止超时 (%1s), 线程仍未退出. 状态已强制标记, 线程将在后台被清理.").
                                   replace("%1", f"{timeout:.0f}"),
                                   level='ERROR')
                    self._running = False

            threading.Thread(
                target=watch_stop,
                name=f"TaskStopWatch-{self.task_id}",
                daemon=True,
            ).start()

    def request_pause(self):
        """发出暂停请求 (当前模块完成后生效)"""
        if not self._running:
            return False
        if self._control.pause_requested:
            return True
        self._control.request_pause()
        self._call_callback(
            self.status_callback, self.task_id, TaskStatus.PAUSING,
            QCoreApplication.translate("TaskRunner", "已请求暂停, 当前模块完成后生效"))
        return True

    def cancel_pause(self):
        """取消待暂停状态 → 继续正常运行"""
        if not self._running:
            return False
        if not self._control.pause_requested:
            return True
        self._control.cancel_pause()
        self._call_callback(
            self.status_callback, self.task_id, TaskStatus.RUNNING,
            QCoreApplication.translate("TaskRunner", "已取消暂停, 继续运行"))
        return True

    def resume(self):
        """从 WAITING_RESUME 状态继续"""
        self._control.resume()
        self._call_callback(self.status_callback, self.task_id,
                            TaskStatus.RUNNING,
                            QCoreApplication.translate("TaskRunner", "任务继续执行"))
        return True

    def is_waiting_resume(self) -> bool:
        """线程是否已进入暂停等待状态"""
        return self._control.is_paused

    def update_config(self, new_config: TaskConfig):
        self.task_config = new_config

    # ------------------------------------------------------------------
    # 文件夹级别控制 (线程安全, 供 GUI 右键菜单调用)
    # ------------------------------------------------------------------

    def mark_folder_skip(self, index: int):
        """标记某文件夹"此次跳过"。"""
        self._control.mark_folder_skip(index)

    def cancel_folder_skip(self, index: int):
        """取消某文件夹的"此次跳过"。"""
        self._control.cancel_folder_skip(index)

    def mark_folder_priority(self, index: int):
        """标记某文件夹"优先处理"，同时取消其"此次跳过"状态。"""
        self._control.cancel_folder_skip(index)
        self._control.mark_folder_priority(index)

    def mark_folder_pause_before(self, index: int):
        """标记某文件夹"处理前暂停"。"""
        self._control.mark_folder_pause_before(index)

    def cancel_folder_pause_before(self, index: int):
        """取消某文件夹的"处理前暂停"。"""
        self._control.cancel_folder_pause_before(index)

    def _create_task_file_handler(self) -> Optional[logging.Handler]:
        if not self.task_config.log_save_enabled:
            return None

        from ..utils.logger import create_task_log_handler
        return create_task_log_handler(
            self.task_config.task_name,
            debug=self.task_config.debug,
            log_dir=(self.task_config.log_save_path or "").strip() or None,
        )

    # ------------------------------------------------------------------
    # 运行入口 (在独立线程执行)
    # ------------------------------------------------------------------

    def run(self):
        self._thread = threading.current_thread()
        self._running = True
        self._stop_called = False
        scan_lock_acquired = False
        task_file_handler: Optional[logging.Handler] = None
        self._modules_done = 0
        self._modules_total = self._estimate_total_modules()

        try:
            self._call_callback(
                self.status_callback, self.task_id, TaskStatus.RUNNING,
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
                _tick = self.tick_callback
                gui_ctx = ModuleContext(
                    logger=None,
                    backend='gui',
                    tick_callback=lambda t, x, c="": _tick(
                        self.task_id, t, x, c),
                    notification_callback=(self.notification_callback))

            if self.serialize_task_scans:
                scan_lock_acquired = self._acquire_scan_lock()
                if not scan_lock_acquired:
                    self._stop_log_processor()
                    self._finish_interrupted()
                    return

            with LogArchiveManager(
                    self.task_config,
                    progress_callback=self._on_lam_progress,
                    module_context=gui_ctx,
                    folder_status_callback=self._on_folder_module_status,
                    control=self._control) as lam:
                self._lam = lam
                if scan_lock_acquired:
                    self._folder_scan_lock.release()
                    scan_lock_acquired = False

                for h in list(lam.logger.handlers):
                    try:
                        lam.logger.removeHandler(h)
                        h.close()
                    except Exception:
                        pass

                lam.logger.addHandler(
                    self._create_queue_handler(debug=self.task_config.debug))

                task_file_handler = self._create_task_file_handler()
                if task_file_handler is not None:
                    lam.logger.addHandler(task_file_handler)

                if hasattr(lam, 'folder_list'):
                    folders = lam.folder_list
                    for i, folder in enumerate(folders):
                        if self._control.stop_requested:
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
                        self._call_callback(self.folder_callback, self.task_id,
                                            folder_info)

                    self._call_callback(self.progress_callback, self.task_id,
                                        0, len(folders))

                    module_count = self._estimate_total_modules()
                    if module_count > 0:
                        self._modules_total = module_count * len(folders)
                    if self._modules_total > 0:
                        self._call_callback(
                            self.module_callback, self.task_id, {
                                'modules_done': 0,
                                'modules_total': self._modules_total
                            })

                if self._control.stop_requested:
                    self._finish_interrupted()
                    return

                lam.run()

                self._stop_log_processor()

            if self._control.stop_requested:
                self._emit_stats()
                self._finish_interrupted()
            else:
                self._emit_stats()
                self._call_callback(
                    self.status_callback, self.task_id, TaskStatus.COMPLETED,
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
            self._call_callback(self.status_callback, self.task_id,
                                TaskStatus.FAILED, error_msg)
        finally:
            if scan_lock_acquired:
                self._folder_scan_lock.release()
            if self._lam is not None:
                for h in list(self._lam.logger.handlers):
                    try:
                        self._lam.logger.removeHandler(h)
                        h.close()
                    except Exception:
                        pass
            self._running = False
            self._control.ack_paused()

    # ------------------------------------------------------------------
    # 核心 → GUI 桥接 (被 Lam 调用)
    # ------------------------------------------------------------------

    def _on_lam_progress(self, current, total):
        self._modules_done = float(current)
        if total > 0:
            self._modules_total = int(total)
        self._call_callback(self.progress_callback, self.task_id, current,
                            total)
        if total > 0:
            self._call_callback(
                self.module_callback, self.task_id, {
                    'modules_done': self._modules_done,
                    'modules_total': self._modules_total
                })

    def _on_folder_module_status(self, folder_index: int, module_name: str,
                                 display_name: str, action: str, extra: dict):
        from ..models.enums import ModuleExecStatus
        from datetime import datetime

        if action == "folder_done":
            self._call_callback(
                self.module_callback, self.task_id, {
                    'folders_done': extra.get('folders_done', 0),
                    'folders_total': extra.get('folders_total', 0),
                })
            return

        if action == "folder_pause_before":
            # 处理前暂停：进入等待继续状态，直到用户点击"继续"。
            self._call_callback(
                self.status_callback, self.task_id, TaskStatus.WAITING_RESUME,
                QCoreApplication.translate("TaskRunner", "已暂停, 等待继续"))
            self._control.ack_paused()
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

            if self._control.pause_requested and action == "done":
                self._call_callback(
                    self.status_callback, self.task_id,
                    TaskStatus.WAITING_RESUME,
                    QCoreApplication.translate("TaskRunner", "当前模块完成, 任务暂停"))
                self._control.ack_paused()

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
        self._call_callback(self.folder_callback, self.task_id, folder_info)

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
        self._call_callback(
            self.stats_callback,
            self.task_id,
            list(self._module_stats_accum.values()),
        )

    # ------------------------------------------------------------------
    # 辅助
    # ------------------------------------------------------------------

    def _acquire_scan_lock(self) -> bool:
        while not self._control.stop_requested:
            if self._folder_scan_lock.acquire(timeout=0.1):
                return True
        return False

    def _call_callback(self, callback: Optional[Callable], *args) -> bool:
        """安全调用外部回调；Qt 对象销毁或调用方关闭时静默忽略。"""
        if callback is None:
            return False
        try:
            callback(*args)
            return True
        except RuntimeError:
            return False
        except Exception:
            return False

    def _emit_log(self, msg: str, level: str = 'INFO'):
        ts = time.strftime('%Y-%m-%d %H:%M:%S')
        lvl = level.upper()
        self._call_callback(
            self.log_callback,
            self.task_id,
            f"[{ts}] [{lvl:<4}]   {msg}",
        )

    def _estimate_total_modules(self) -> int:
        cfg = self.task_config
        names = cfg.module_order or list(cfg.modules.keys())
        enabled = [n for n in names if cfg.is_module_enabled(n)]
        return len(enabled)

    def _finish_interrupted(self):
        self._call_callback(
            self.status_callback, self.task_id, TaskStatus.INTERRUPTED,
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
                    self._call_callback(self.log_callback, self.task_id, msg)
            except queue.Empty:
                continue
            except Exception:
                break
