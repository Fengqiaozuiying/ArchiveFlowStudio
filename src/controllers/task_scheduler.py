# src/controllers/task_scheduler.py
"""并行任务队列与循环倒计时调度。"""

import threading
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QObject, QTimer, Signal


class TaskScheduler(QObject):
    """管理排队任务及运行于所属 Qt 线程的任务定时器。"""

    countdown_tick = Signal(str, int)
    countdown_finished = Signal(str)

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._queue: List[str] = []
        self._queue_lock = threading.Lock()
        self._scheduled_timers: Dict[str, QTimer] = {}
        self._scheduled_callbacks: Dict[str, Callable[[], None]] = {}
        self._countdown_timers: Dict[str, QTimer] = {}
        self._countdown_remaining: Dict[str, int] = {}

    def enqueue(self, task_id: str) -> bool:
        with self._queue_lock:
            if task_id in self._queue:
                return False
            self._queue.append(task_id)
            return True

    def remove_queued(self, task_id: str) -> bool:
        with self._queue_lock:
            try:
                self._queue.remove(task_id)
                return True
            except ValueError:
                return False

    def peek_queued(self) -> Optional[str]:
        with self._queue_lock:
            return self._queue[0] if self._queue else None

    def queued_task_ids(self) -> List[str]:
        with self._queue_lock:
            return list(self._queue)

    def pop_queued(self, task_id: str) -> bool:
        with self._queue_lock:
            if not self._queue or self._queue[0] != task_id:
                return False
            self._queue.pop(0)
            return True

    def schedule_once(self, task_id: str, delay_ms: int,
                      callback: Callable[[], None]):
        self.cancel_scheduled(task_id)
        timer = QTimer(self)
        timer.setSingleShot(True)
        self._scheduled_timers[task_id] = timer
        self._scheduled_callbacks[task_id] = callback
        timer.timeout.connect(
            lambda task_id=task_id: self._fire_scheduled(task_id))
        timer.start(max(0, delay_ms))

    def cancel_scheduled(self, task_id: str):
        timer = self._scheduled_timers.pop(task_id, None)
        self._scheduled_callbacks.pop(task_id, None)
        if timer is not None:
            timer.stop()
            timer.timeout.disconnect()
            timer.deleteLater()

    def _fire_scheduled(self, task_id: str):
        timer = self._scheduled_timers.pop(task_id, None)
        callback = self._scheduled_callbacks.pop(task_id, None)
        if timer is None:
            return
        timer.stop()
        timer.timeout.disconnect()
        timer.deleteLater()
        if callback is not None:
            callback()

    def start_countdown(self, task_id: str, total_seconds: int):
        self.stop_countdown(task_id)
        self._countdown_remaining[task_id] = total_seconds
        self.countdown_tick.emit(task_id, total_seconds)
        if total_seconds <= 0:
            self._finish_countdown(task_id)
            return

        timer = QTimer(self)
        timer.setInterval(1000)
        self._countdown_timers[task_id] = timer
        timer.timeout.connect(
            lambda task_id=task_id: self._tick_countdown(task_id))
        timer.start()

    def stop_countdown(self, task_id: str):
        timer = self._countdown_timers.pop(task_id, None)
        self._countdown_remaining.pop(task_id, None)
        if timer is not None:
            timer.stop()
            timer.timeout.disconnect()
            timer.deleteLater()

    def _tick_countdown(self, task_id: str):
        if task_id not in self._countdown_timers:
            return
        if task_id not in self._countdown_remaining:
            self.stop_countdown(task_id)
            return

        remaining = self._countdown_remaining[task_id] - 1
        self._countdown_remaining[task_id] = remaining
        self.countdown_tick.emit(task_id, remaining)
        if remaining <= 0:
            self._finish_countdown(task_id)

    def _finish_countdown(self, task_id: str):
        timer = self._countdown_timers.pop(task_id, None)
        self._countdown_remaining.pop(task_id, None)
        if timer is not None:
            timer.stop()
            timer.timeout.disconnect()
            timer.deleteLater()
        self.countdown_finished.emit(task_id)

    def shutdown(self):
        with self._queue_lock:
            self._queue.clear()
        for task_id in list(self._scheduled_timers):
            self.cancel_scheduled(task_id)
        for task_id in list(self._countdown_timers):
            self.stop_countdown(task_id)
