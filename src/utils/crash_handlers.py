"""Install process-wide crash, exception, signal, and shutdown logging."""

import atexit
import faulthandler
import logging
import os
import signal
import sys
import threading
import time
import traceback
from datetime import datetime

_crash_faulthandler_file = None
_system_monitor = None


# ==========================================================================
# 系统状态心跳监控 — 独立守护线程, 每秒写一行快照, 崩溃时日志里最后几行
#                   就是崩溃前的真实状态, 不再是一片空白
# ==========================================================================

class SystemMonitor:
    """每秒往 system_state/YYYY/MM/DD/system_state_<pid>.log 写状态快照。"""

    def __init__(self):
        from .constants import LOG_DIR_SYSTEM_STATE
        from .path_utils import get_log_date_dir

        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._file = None
        self._task_controller = None
        self._log_path = (get_log_date_dir(LOG_DIR_SYSTEM_STATE) /
                          f"system_state_{os.getpid()}.log")
        self._proc = None
        try:
            import psutil
            self._proc = psutil.Process(os.getpid())
            self._proc.cpu_percent(interval=None)
        except Exception:
            self._proc = None

    def set_task_controller(self, controller):
        self._task_controller = controller

    def start(self):
        self._thread = threading.Thread(
            target=self._run,
            name="SysStateMonitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        self._stop.set()
        try:
            if self._thread is not None:
                self._thread.join(timeout=3)
        except Exception:
            pass
        self._close_file()

    def _close_file(self):
        f = self._file
        if f is not None:
            try:
                f.flush()
                f.close()
            except Exception:
                pass
            self._file = None

    def _run(self):
        logger = logging.getLogger()
        try:
            self._file = open(
                str(self._log_path), "a", encoding="utf-8", buffering=1)
        except Exception as exc:
            logger.warning("[System] 状态监控日志打开失败: %s", exc)
            return

        header = (
            "\n"
            "========================================\n"
            f"系统状态心跳日志 — PID={os.getpid()}\n"
            f"启动时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            "列: time | cpu% | memMB | threads | handles | tasks(total/running/queued/pending/completed/failed/idle/countdown) | note\n"
            "========================================\n"
        )
        try:
            self._file.write(header)
            self._file.flush()
        except Exception:
            pass

        while not self._stop.is_set():
            try:
                self._tick()
            except Exception as exc:
                try:
                    self._file.write(f"[ERROR] monitor tick failed: {exc}\n")
                    self._file.flush()
                except Exception:
                    pass
            if self._stop.wait(1.0):
                break

        self._close_file()

    def _tick(self):
        import threading as _th

        now = datetime.now().strftime("%H:%M:%S")
        cpu_pct = 0.0
        mem_mb = 0.0
        handles = 0

        if self._proc is not None:
            try:
                cpu_pct = self._proc.cpu_percent(interval=None)
            except Exception:
                cpu_pct = -1.0
            try:
                mem_info = self._proc.memory_info()
                mem_mb = mem_info.rss / (1024 * 1024)
            except Exception:
                mem_mb = -1.0
            try:
                handles = self._proc.num_handles()
            except Exception:
                handles = -1

        th_count = threading.active_count()

        task_part = "T=-"
        if self._task_controller is not None:
            try:
                tasks = self._task_controller.tasks
                total = len(tasks)
                status_counts = {}
                for t in tasks.values():
                    s = t.status.value
                    status_counts[s] = status_counts.get(s, 0) + 1
                task_part = (
                    f"T={total}/"
                    f"{status_counts.get('running', 0)}/"
                    f"{status_counts.get('queued', 0)}/"
                    f"{status_counts.get('pending', 0)}/"
                    f"{status_counts.get('completed', 0)}/"
                    f"{status_counts.get('failed', 0)}/"
                    f"{status_counts.get('idle', 0)}/"
                    f"{status_counts.get('countdown', 0)}"
                )
            except Exception:
                task_part = "T=ERR"

        note = self._collect_running_threads()

        line = (
            f"{now} | CPU={cpu_pct:5.1f}% | MEM={mem_mb:7.1f}MB | "
            f"TH={th_count:2d} | HDL={handles:5d} | {task_part} | {note}\n"
        )

        f = self._file
        if f is not None:
            try:
                f.write(line)
                f.flush()
            except Exception:
                pass

    def _collect_running_threads(self) -> str:
        parts = []
        for t in threading.enumerate():
            name = t.name
            if name in ("SysStateMonitor", "MainThread"):
                continue
            if t.is_alive():
                parts.append(name)
            if len(parts) >= 5:
                break
        if not parts:
            return "-"
        return ",".join(parts)


# ==========================================================================
# 全局 API
# ==========================================================================

def install_fault_handlers():
    """Install process diagnostics after application logging is configured."""
    global _crash_faulthandler_file, _system_monitor

    from .constants import LOG_DIR_CRASH
    from .path_utils import get_log_date_dir

    logger = logging.getLogger()
    crash_file_path = (get_log_date_dir(LOG_DIR_CRASH) /
                       f"crash_{os.getpid()}.log")
    try:
        _crash_faulthandler_file = open(str(crash_file_path),
                                        "a",
                                        encoding="utf-8")
        faulthandler.enable(file=_crash_faulthandler_file, all_threads=True)
        logger.info("[System] 诊断设施已安装 — faulthandler→%s",
                    crash_file_path.name)
    except Exception as exc:
        logger.warning("[System] faulthandler 安装失败: %s", exc)

    _system_monitor = SystemMonitor()
    _system_monitor.start()
    logger.info("[System] 系统状态心跳已启动 — system_state_%s.log (每秒写一行)",
                os.getpid())

    original_excepthook = sys.excepthook

    def excepthook(exc_type, exc_value, exc_tb):
        logger.error(
            "[System] ❌ 未捕获异常 — %s: %s\n%s", exc_type.__name__, exc_value,
            "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        _force_flush_all()
        if original_excepthook is not None:
            original_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

    def sigterm_handler(signum, _frame):
        logger.warning(
            "[System] ⚠️ 收到终止信号 (signum=%s) — 可能被任务管理器/taskkill 强制结束",
            signum)
        _force_flush_all()
        sys.exit(128 + signum)

    def sigint_handler(signum, _frame):
        logger.warning("[System] ⚠️ 收到 SIGINT (Ctrl+C, signum=%s)", signum)
        _force_flush_all()
        sys.exit(128 + signum)

    try:
        signal.signal(signal.SIGTERM, sigterm_handler)
    except Exception as exc:
        logger.debug("SIGTERM 注册失败: %s", exc)

    try:
        signal.signal(signal.SIGINT, sigint_handler)
    except Exception as exc:
        logger.debug("SIGINT 注册失败: %s", exc)

    def atexit_handler():
        try:
            logger.info("[System] 程序正常退出 — PID=%s", os.getpid())
        except Exception:
            pass
        _stop_system_monitor()
        _force_flush_all()

    atexit.register(atexit_handler)


def set_monitor_task_controller(controller):
    """让心跳日志能采集到任务状态。在主窗口构建完成后调用。"""
    if _system_monitor is not None:
        _system_monitor.set_task_controller(controller)


def _stop_system_monitor():
    global _system_monitor
    if _system_monitor is not None:
        try:
            _system_monitor.stop()
        except Exception:
            pass
        _system_monitor = None


def _force_flush_all():
    try:
        for h in logging.getLogger().handlers:
            try:
                h.flush()
            except Exception:
                pass
    except Exception:
        pass
    global _crash_faulthandler_file
    if _crash_faulthandler_file is not None:
        try:
            _crash_faulthandler_file.flush()
        except Exception:
            pass
