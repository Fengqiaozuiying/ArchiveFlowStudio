# src/utils/logger.py
"""
日志工具 - 管理全局软件运行日志 和 任务运行日志 两大块

架构:
    Root Logger              → 全局软件运行日志 (Logs/App_YYYY-MM-DD.log)
    ArchiveManager Logger    → 任务运行日志 (Logs/Tasks/任务名/任务名_YYYY-MM-DD.log)

Debug 开关 (settings.debug_mode):
    控制 Root Logger handler 级别 INFO/DEBUG,
    同时决定 UserOperationLogger 的 [Operator] 操作日志是否产生。

任务 debug 开关 (task_config.debug):
    控制 ArchiveManager Logger handler 级别 INFO/DEBUG,
    决定模块级 [DEBUG] 日志是否写入任务日志文件。
"""

import os
import sys
import time
import logging
import functools
import traceback
from pathlib import Path
from typing import Optional, Callable
from logging.handlers import RotatingFileHandler

from .constants import (
    LOG_MAX_BYTES,
    LOG_BACKUP_COUNT,
    LOG_FILE_APP,
)
from .path_utils import get_logs_dir, get_app_log_file, get_task_log_file


class _AppLogFormatter(logging.Formatter):
    """
    全局软件运行日志专用格式 —— 固定简洁，始终不带源码位置。

    输出: [时间] [级别]   [Category] 消息

    Category 来源:
        1. record.category 属性 — formatter 自动加前缀
        2. record.msg 已有 [Category] 前缀 — 原样输出
    """

    FMT = '[%(asctime)s] [%(levelname)-4s]   %(message)s'
    DATE_FMT = '%Y-%m-%d %H:%M:%S'

    def __init__(self):
        super().__init__(self.FMT, datefmt=self.DATE_FMT)

    def format(self, record):
        cat = getattr(record, 'category', None)
        if cat and not record.getMessage().startswith(f'[{cat}]'):
            record.msg = f'[{cat}] {record.getMessage()}'
        return super().format(record)


class _TaskLogFormatter(logging.Formatter):
    """
    任务运行日志专用格式 —— 固定简洁，始终不带源码位置。

    输出: [时间] [级别]   [Category/模块名] 消息

    debug 只影响 handler 级别 (INFO/DEBUG)，不影响格式。
    """

    FMT = '[%(asctime)s] [%(levelname)-4s]   %(message)s'
    DATE_FMT = '%Y-%m-%d %H:%M:%S'

    def __init__(self):
        super().__init__(self.FMT, datefmt=self.DATE_FMT)

    def format(self, record):
        cat = getattr(record, 'category', None)
        if cat and not record.getMessage().startswith(f'[{cat}]'):
            record.msg = f'[{cat}] {record.getMessage()}'
        return super().format(record)


class _ConsoleFormatter(logging.Formatter):
    """控制台专用 — 简化格式，不带 Category 前缀"""

    FMT_NORMAL = '[%(asctime)s] %(message)s'
    FMT_DEBUG = '[%(asctime)s] [%(levelname)-4s] %(message)s'
    DATE_FMT = '%H:%M:%S'

    def __init__(self, debug=False):
        fmt = self.FMT_DEBUG if debug else self.FMT_NORMAL
        super().__init__(fmt, datefmt=self.DATE_FMT)


def configure_logging(debug: bool = False):
    """
    配置全局软件运行日志 (Root Logger)。

    文件: Logs/App_YYYY-MM-DD.log
    控制台: stdout

    debug 只控制 handler 级别 (INFO/DEBUG)，不影响格式。
    App 日志格式始终固定为简洁 category 格式。
    """
    log_dir = get_logs_dir()

    log_file = log_dir / f'{LOG_FILE_APP}_{time.strftime("%Y-%m-%d")}.log'

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.NOTSET)

    root_logger.handlers.clear()

    file_handler = RotatingFileHandler(log_file,
                                       maxBytes=LOG_MAX_BYTES,
                                       backupCount=LOG_BACKUP_COUNT,
                                       encoding='utf-8')
    file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    file_handler.setFormatter(_AppLogFormatter())

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    console_handler.setFormatter(_ConsoleFormatter(debug=debug))

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)


def update_root_logging_level(debug: bool):
    """
    运行时切换 debug 模式 — 只改 Root Logger 的 handler 级别。

    格式始终保持固定，不随 debug 开关变化。
    settings_tab 中切换 debug_mode 后调用。
    """
    root_logger = logging.getLogger()
    for h in root_logger.handlers:
        h.setLevel(logging.DEBUG if debug else logging.INFO)
        if isinstance(h, logging.StreamHandler) and not isinstance(
                h, RotatingFileHandler):
            h.setFormatter(_ConsoleFormatter(debug=debug))


def create_task_log_handler(task_name: str,
                            debug: bool = False) -> logging.Handler:
    """
    为 ArchiveManager Logger 创建一个任务日志文件 handler。

    文件: Logs/Tasks/任务名/任务名_YYYY-MM-DD.log
    返回的 handler 由调用方 (TaskRunner) 负责 addHandler / removeHandler。
    """
    log_file = get_task_log_file(task_name)

    handler = RotatingFileHandler(log_file,
                                  maxBytes=LOG_MAX_BYTES,
                                  backupCount=LOG_BACKUP_COUNT,
                                  encoding='utf-8')
    handler.setLevel(logging.DEBUG if debug else logging.INFO)
    handler.setFormatter(_TaskLogFormatter())

    return handler


def get_logger(name: str,
               task_name: Optional[str] = None,
               debug: bool = False) -> logging.Logger:
    """
    获取 Logger 实例。

    Args:
        name: Logger 名称
        task_name: 如果提供, 额外挂载一个任务日志文件 handler
        debug: 是否 DEBUG 级别
    """
    logger = logging.getLogger(name)
    if task_name:
        h = create_task_log_handler(task_name, debug)
        logger.addHandler(h)
        logger.propagate = False
    return logger


def log_with_category(logger: logging.Logger, level: str, category: str,
                      msg: str, *args, **kwargs):
    """
    带 category 标签的便捷日志方法。

    Usage:
        log_with_category(logger, 'info', 'System', '应用启动完成')
        → [2026-11-10 23:02:15] [INFO]   [System] 应用启动完成
    """
    level_map = {
        'debug': logging.DEBUG,
        'info': logging.INFO,
        'warning': logging.WARNING,
        'warn': logging.WARNING,
        'error': logging.ERROR,
        'critical': logging.CRITICAL,
    }
    lvl = level_map.get(level.lower(), logging.INFO)
    record = logger.makeRecord(
        logger.name, lvl, '(category)', 0, msg, args, None,
        getattr(logger, 'findCaller', None) and logger.findCaller()[2] or None,
        **kwargs)
    record.category = category
    logger.handle(record)


def timed(func: Callable) -> Callable:
    """装饰器 — 记录函数执行耗时"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        logger = logging.getLogger('ArchiveManager')
        try:
            result = func(*args, **kwargs)
            duration = time.time() - start_time
            logger.debug(f"[PERF] {func.__name__} 执行耗时 {duration:.2f}s")
            return result
        except Exception as e:
            duration = time.time() - start_time
            logger.error(f"[PERF-ERROR] {func.__name__} 在 {duration:.2f}s 后失败")
            raise

    return wrapper


class LoggerContext:
    """日志上下文管理器 (CLI 模式用)

    Usage:
        with LoggerContext("任务名称", debug=True) as logger:
            logger.info("任务开始")
    """

    def __init__(self, task_name: str, debug: bool = False):
        self.task_name = task_name
        self.debug = debug
        self.handler: Optional[logging.Handler] = None
        self.logger: Optional[logging.Logger] = None

    def __enter__(self) -> logging.Logger:
        self.logger = logging.getLogger('ArchiveManager')
        self.logger.propagate = False
        self.handler = create_task_log_handler(self.task_name, self.debug)
        self.logger.addHandler(self.handler)
        return self.logger

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.logger and self.handler:
            self.logger.removeHandler(self.handler)
            self.handler.close()
        if exc_type is None:
            logging.getLogger().info("[System] 任务正常结束")
        else:
            logging.getLogger().error(
                f"[System] 任务异常结束: {exc_type.__name__} - {exc_val}")
