"""Install process-wide crash, exception, signal, and shutdown logging."""

import atexit
import faulthandler
import logging
import os
import signal
import sys
import traceback

_crash_faulthandler_file = None


def install_fault_handlers():
    """Install process diagnostics after application logging is configured."""
    global _crash_faulthandler_file

    from .path_utils import get_logs_dir

    logger = logging.getLogger()
    crash_file_path = get_logs_dir() / f"crash_{os.getpid()}.log"
    try:
        _crash_faulthandler_file = open(str(crash_file_path),
                                        "a",
                                        encoding="utf-8")
        faulthandler.enable(file=_crash_faulthandler_file, all_threads=True)
        logger.info("[System] 诊断设施已安装 — faulthandler→%s",
                    crash_file_path.name)
    except Exception as exc:
        logger.warning("[System] faulthandler 安装失败: %s", exc)

    original_excepthook = sys.excepthook

    def excepthook(exc_type, exc_value, exc_tb):
        logger.error(
            "[System] ❌ 未捕获异常 — %s: %s\n%s", exc_type.__name__, exc_value,
            "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        try:
            for handler in logger.handlers:
                handler.flush()
        except Exception:
            pass
        if original_excepthook is not None:
            original_excepthook(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

    def sigterm_handler(signum, _frame):
        logger.warning(
            "[System] ⚠️ 收到终止信号 (signum=%s) — 可能被任务管理器/taskkill 强制结束",
            signum)
        try:
            for handler in logger.handlers:
                handler.flush()
        except Exception:
            pass
        sys.exit(128 + signum)

    def sigint_handler(signum, _frame):
        logger.warning("[System] ⚠️ 收到 SIGINT (Ctrl+C, signum=%s)", signum)
        try:
            for handler in logger.handlers:
                handler.flush()
        except Exception:
            pass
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
            for handler in logger.handlers:
                handler.flush()
        except Exception:
            pass

    atexit.register(atexit_handler)
