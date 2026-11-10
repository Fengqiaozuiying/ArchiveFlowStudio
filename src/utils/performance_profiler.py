# src/utils/performance_profiler.py
"""
性能追踪器 — 开发期卡顿排查用

启用方式:
    设置环境变量 DEBUG_PERF=1  (或 LOG_PERF=1 / DEBUG=1)
    程序启动时自动检测并启用，所有 trace 输出到终端 (console)。

不需要打包、不需要改代码，打包前只要不设 DEBUG_PERF 环境变量就行。

使用示例:
    from src.utils.performance_profiler import profiler

    @profiler.trace("加载配置文件")
    def load_config():
        ...

    with profiler.trace_block("初始化模块发现"):
        ...
"""

import os
import sys
import time
import logging
import functools
import traceback
from typing import Optional, Callable, Any
from contextlib import contextmanager


def _check_env_flag() -> bool:
    val = os.environ.get(
        'DEBUG_PERF', os.environ.get('LOG_PERF', os.environ.get('DEBUG', '')))
    return val.strip().lower() in ('1', 'true', 'yes', 'on')


class PerformanceProfiler:
    """
    性能追踪器 (单例)

    默认关闭。构造时自动检测 DEBUG_PERF 环境变量，若开启则自动 enable()。
    输出到终端 (stdout) 以及主日志系统 (logging.getLogger("PerfProfiler"))。
    """

    _instance = None

    def __new__(cls) -> "PerformanceProfiler":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        self._enabled: bool = False
        self._start_time: float = time.time()
        self._logger: Optional[logging.Logger] = None
        self._console_enabled: bool = True

        if _check_env_flag():
            self.enable()

    # ------------------------------------------------------------------
    # 启用 / 禁用
    # ------------------------------------------------------------------

    def enable(self):
        """启用性能追踪"""
        if self._enabled:
            return
        self._enabled = True
        self._start_time = time.time()

        self._logger = logging.getLogger("PerfProfiler")
        self._logger.setLevel(logging.DEBUG)
        self._logger.propagate = False

        if not self._logger.handlers:
            fmt = logging.Formatter(
                '[%(asctime)s.%(msecs)03d] PERF %(message)s',
                datefmt='%H:%M:%S')
            ch = logging.StreamHandler(sys.stdout)
            ch.setLevel(logging.DEBUG)
            ch.setFormatter(fmt)
            self._logger.addHandler(ch)

        self._header("=" * 60)
        self._header(
            f"▶ Performance Profiler 已启用 (DEBUG_PERF={os.environ.get('DEBUG_PERF', '未设置')})"
        )
        self._header("=" * 60)

    def disable(self):
        if not self._enabled:
            return
        self._header("=" * 60)
        self._header("▶ Performance Profiler 已禁用")
        self._header("=" * 60)
        self._enabled = False
        self._logger = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    # ------------------------------------------------------------------
    # 记录方法
    # ------------------------------------------------------------------

    def _log(self, msg: str, level: int = logging.DEBUG):
        if self._enabled and self._logger:
            elapsed = (time.time() - self._start_time) * 1000
            self._logger.log(level, f"[+{elapsed:10.2f} ms]  {msg}")

    def _header(self, msg: str):
        if self._enabled and self._logger:
            self._logger.info(f"  {msg}")

    def info(self, msg: str):
        self._log(msg)

    def warning(self, msg: str):
        self._log(f"⚠ {msg}", logging.WARNING)

    def error(self, msg: str):
        self._log(f"✖ {msg}", logging.ERROR)

    def section(self, title: str):
        self._log(f"─── {title} ───")

    # ------------------------------------------------------------------
    # 装饰器 & 上下文管理器
    # ------------------------------------------------------------------

    def trace(self, name: Optional[str] = None) -> Callable:
        """装饰器: 追踪函数执行时间"""

        def decorator(func: Callable) -> Callable:
            trace_name = name or f"{func.__module__}.{func.__name__}"

            @functools.wraps(func)
            def wrapper(*args, **kwargs) -> Any:
                if not self._enabled:
                    return func(*args, **kwargs)

                self.info(f"▶ 开始: {trace_name}")
                t0 = time.time()
                try:
                    result = func(*args, **kwargs)
                except Exception as e:
                    dt = (time.time() - t0) * 1000
                    self.error(
                        f"✖ 失败: {trace_name} — 耗时 {dt:.2f} ms — {type(e).__name__}: {e}"
                    )
                    self.error(traceback.format_exc().strip())
                    raise
                dt = (time.time() - t0) * 1000
                self.info(f"✓ 完成: {trace_name} — 耗时 {dt:.2f} ms")
                return result

            return wrapper

        return decorator

    @contextmanager
    def trace_block(self, name: str):
        """上下文管理器: 追踪代码块执行时间"""
        if not self._enabled:
            yield
            return

        self.info(f"▶ 开始: {name}")
        t0 = time.time()
        try:
            yield
        except Exception as e:
            dt = (time.time() - t0) * 1000
            self.error(
                f"✖ 失败: {name} — 耗时 {dt:.2f} ms — {type(e).__name__}: {e}")
            self.error(traceback.format_exc().strip())
            raise
        dt = (time.time() - t0) * 1000
        self.info(f"✓ 完成: {name} — 耗时 {dt:.2f} ms")


profiler = PerformanceProfiler()
