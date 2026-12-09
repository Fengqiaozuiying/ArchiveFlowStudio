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
from collections import deque
from typing import Optional, Callable


class ControlEvent:
    """
    统一控制事件 — 封装 stop / pause / resume / ack 的完整状态机，
    以及文件夹级别的"优先处理 / 处理前暂停 / 此次跳过"控制。

    线程安全：所有内部状态由 threading.Event / threading.Lock 保护，
    查询可在任意线程调用。
    """

    def __init__(self):
        self._stop_requested = threading.Event()
        self._pause_requested = threading.Event()
        self._resume_event = threading.Event()
        self._resume_event.set()
        self._pause_ack = threading.Event()

        # ---- 文件夹级别控制状态 (由右键菜单写入, 执行线程读取) ----
        self._folder_lock = threading.Lock()
        self._skip_folders: set = set()
        self._pause_before_folders: set = set()
        self._priority_queue: deque = deque()
        self._priority_pending: set = set()

        # ---- 中断回调钩子 (由业务模块注册, request_stop()时调用) ----
        self._cancel_hooks_lock = threading.Lock()
        self._cancel_hooks: list[Callable[[], None]] = []

    def register_cancel_hook(self, hook_fn: Callable[[], None]):
        """注册一个取消时触发的回调函数（例如 `proc.kill()`）。"""
        with self._cancel_hooks_lock:
            if hook_fn not in self._cancel_hooks:
                self._cancel_hooks.append(hook_fn)

    def unregister_cancel_hook(self, hook_fn: Callable[[], None]):
        """注销一个已注册的回调函数。"""
        with self._cancel_hooks_lock:
            try:
                self._cancel_hooks.remove(hook_fn)
            except ValueError:
                pass  # Hook 可能已被移除，忽略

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
        """请求强制停止 — 同时清除暂停状态并触发所有取消钩子。"""
        if self._stop_requested.is_set():
            return
        
        self._stop_requested.set()
        self._pause_requested.clear()
        self._resume_event.set()

        with self._cancel_hooks_lock:
            for hook in self._cancel_hooks:
                try:
                    hook()
                except Exception:
                    # 忽略单个钩子执行异常，确保所有钩子都被尝试
                    pass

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
        self.reset_folder_control()

        with self._cancel_hooks_lock:
            self._cancel_hooks.clear()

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

    # ------------------------------------------------------------------
    # 文件夹级别控制 (线程安全, 由右键菜单写入 / 执行线程读取)
    # ------------------------------------------------------------------

    def mark_folder_skip(self, index: int):
        """标记某文件夹"此次跳过"。"""
        with self._folder_lock:
            self._skip_folders.add(index)

    def cancel_folder_skip(self, index: int):
        """取消某文件夹的"此次跳过"标记。"""
        with self._folder_lock:
            self._skip_folders.discard(index)

    def is_folder_skipped(self, index: int) -> bool:
        with self._folder_lock:
            return index in self._skip_folders

    def mark_folder_pause_before(self, index: int):
        """标记某文件夹"处理前暂停"。"""
        with self._folder_lock:
            self._pause_before_folders.add(index)

    def cancel_folder_pause_before(self, index: int):
        """取消某文件夹的"处理前暂停"标记。"""
        with self._folder_lock:
            self._pause_before_folders.discard(index)

    def is_folder_pause_before(self, index: int) -> bool:
        with self._folder_lock:
            return index in self._pause_before_folders

    def mark_folder_priority(self, index: int):
        """把某文件夹放入"优先处理"队列 (去重, 避免重复入队)。"""
        with self._folder_lock:
            if index not in self._priority_pending:
                self._priority_pending.add(index)
                self._priority_queue.append(index)

    def pop_next_priority(self) -> Optional[int]:
        """取出下一个待优先处理的文件夹序号, 队列为空返回 None。"""
        with self._folder_lock:
            if not self._priority_queue:
                return None
            index = self._priority_queue.popleft()
            self._priority_pending.discard(index)
            return index

    def reset_folder_control(self):
        """清空所有文件夹级别控制状态。"""
        with self._folder_lock:
            self._skip_folders.clear()
            self._pause_before_folders.clear()
            self._priority_queue.clear()
            self._priority_pending.clear()
