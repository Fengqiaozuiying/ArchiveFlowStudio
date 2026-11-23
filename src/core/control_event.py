# src/core/control_event.py
"""
统一的停止/暂停控制事件对象。

取代 TaskRunner 与 LogArchiveManager 各自维护的多套 Event，
所有模块通过同一个 control 对象查询控制状态。

用法:
    control = ControlEvent()
    control.request_stop()          # 外部调用（GUI 线程）
    if control.stop_requested:     # 内部查询（任意线程）
        ...
    control.request_pause()
    control.resume()
"""

import threading
from typing import Optional


class ControlEvent:
    """
    统一控制事件 — 封装 stop / pause / resume / ack 的完整状态机。

    线程安全：所有内部状态由 threading.Event 保护，查询可在任意线程调用。
    """

    def __init__(self):
        self._stop_requested = threading.Event()
        self._pause_requested = threading.Event()
        self._resume_event = threading.Event()
        self._resume_event.set()
        self._pause_ack = threading.Event()

    # ------------------------------------------------------------------
    # 只读查询属性 (任意线程安全)
    # ------------------------------------------------------------------

    @property
    def stop_requested(self) -> bool:
        """是否收到停止请求"""
        return self._stop_requested.is_set()

    @property
    def pause_requested(self) -> bool:
        """是否收到暂停请求"""
        return self._pause_requested.is_set(
        ) and not self._stop_requested.is_set()

    @property
    def is_stopped(self) -> bool:
        """等价于 stop_requested，供 LogArchiveManager._check_interrupted() 替换用"""
        return self._stop_requested.is_set()

    @property
    def is_paused(self) -> bool:
        """是否已进入暂停等待状态"""
        return self._pause_ack.is_set() and not self._stop_requested.is_set()

    @property
    def should_break_for_pause(self) -> bool:
        """模块完成后查询：是否应该进入暂停等待"""
        return self._pause_requested.is_set(
        ) and not self._stop_requested.is_set()

    # ------------------------------------------------------------------
    # 写操作 (外部控制)
    # ------------------------------------------------------------------

    def request_stop(self):
        """请求强制停止 — 同时清除暂停状态"""
        self._stop_requested.set()
        self._pause_requested.clear()
        self._resume_event.set()

    def request_pause(self) -> bool:
        """请求暂停 — 当前模块完成后生效。如果已停止则返回 False。"""
        if self._stop_requested.is_set():
            return False
        self._resume_event.clear()
        self._pause_requested.set()
        return True

    def cancel_pause(self):
        """取消待暂停状态 → 继续正常运行"""
        self._pause_requested.clear()
        self._resume_event.set()

    def resume(self):
        """从 WAITING_RESUME 状态继续"""
        self._pause_requested.clear()
        self._resume_event.set()
        self._pause_ack.clear()

    def reset(self):
        """重置所有状态 — 新任务开始前调用"""
        self._stop_requested.clear()
        self._pause_requested.clear()
        self._resume_event.set()
        self._pause_ack.clear()

    # ------------------------------------------------------------------
    # Runner 内部协作 (暂停等待流程)
    # ------------------------------------------------------------------

    def ack_paused(self):
        """Runner 确认已进入暂停等待 — 供 TaskRunner._on_folder_module_status 使用"""
        self._pause_ack.set()

    def wait_resume(self, timeout: Optional[float] = None) -> bool:
        """
        阻塞等待直到被恢复或停止。

        Returns:
            True  — 被恢复 (resume)
            False — 因为停止请求而退出等待
        """
        while True:
            if self._stop_requested.is_set():
                return False
            if not self._pause_requested.is_set():
                return True
            self._resume_event.wait(timeout=timeout if timeout else 0.2)
            if self._stop_requested.is_set():
                return False
            if not self._pause_requested.is_set():
                self._resume_event.set()
                return True
