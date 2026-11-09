# src/utils/logger.py
"""
日志工具 - 配置和管理日志系统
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

from .constants import LOG_DIR_NAME, LOG_FILE_PREFIX, LOG_MAX_BYTES, LOG_BACKUP_COUNT
from .path_utils import get_project_root


def configure_logging(log_dir: Path, debug: bool = False):
    """
    配置日志系统
    
    Args:
        log_dir: 日志目录
        debug: 是否启用调试模式
    """
    log_dir.mkdir(parents=True, exist_ok=True)

    # 定义日志格式
    formatter_info = logging.Formatter(
        '[%(asctime)s] [%(levelname)-4s]   %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S')
    formatter_debug = logging.Formatter(
        '>>  [%(asctime)s] [%(levelname)s] %(module)s: %(lineno)d - %(message)s',
        datefmt='%H:%M:%S')
    formatter_console_info = logging.Formatter('[%(asctime)s]  %(message)s',
                                               datefmt='%H:%M:%S')
    formatter_console_wec = logging.Formatter(
        '[%(asctime)s]  [%(levelname)-4s] %(message)s', datefmt='%H:%M:%S')
    formatter_orig = logging.Formatter('\n%(message)s')
    formatter_title = logging.Formatter('--%(message)s>----------------------')
    formatter_end = logging.Formatter('%(message)s')
    formatter_store = logging.Formatter('%(message)s')

    # 自定义过滤器
    class LevelFilter(logging.Filter):

        def __init__(self, level, formatter, skip_console=False):
            self.level = level
            self.formatter = formatter
            self.skip_console = skip_console
            super().__init__()

        def filter(self, record):
            if getattr(record, 'store_log', False):
                record.formatter = formatter_store
                return True
            if record.levelno == self.level:
                record.formatter = self.formatter
            msg = record.getMessage()
            if msg.startswith("\n") or msg.startswith("->"):
                record.formatter = formatter_orig
            elif msg.startswith("-->"):
                record.formatter = formatter_title
            elif msg == '' or msg.startswith(' ·'):
                record.formatter = formatter_end
            if hasattr(record, 'file_only') and record.file_only:
                return not self.skip_console
            return True

    # 文件日志处理器
    log_file = log_dir / f'{LOG_FILE_PREFIX}{time.strftime("%Y-%m-%d")}.log'
    file_handler = RotatingFileHandler(log_file,
                                       maxBytes=LOG_MAX_BYTES,
                                       backupCount=LOG_BACKUP_COUNT,
                                       encoding='utf-8')
    file_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    file_handler.addFilter(LevelFilter(logging.DEBUG, formatter_debug))
    file_handler.addFilter(LevelFilter(logging.INFO, formatter_info))
    file_handler.addFilter(LevelFilter(logging.WARN, formatter_info))
    file_handler.addFilter(LevelFilter(logging.ERROR, formatter_info))
    file_handler.addFilter(LevelFilter(logging.CRITICAL, formatter_info))

    # 控制台日志处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG if debug else logging.INFO)
    console_handler.addFilter(LevelFilter(logging.DEBUG, formatter_debug))
    console_handler.addFilter(
        LevelFilter(logging.INFO, formatter_console_info, skip_console=True))
    console_handler.addFilter(LevelFilter(logging.WARN, formatter_console_wec))
    console_handler.addFilter(LevelFilter(logging.ERROR,
                                          formatter_console_wec))
    console_handler.addFilter(
        LevelFilter(logging.CRITICAL, formatter_console_wec))

    # 自定义格式化器
    class CustomFormatter(logging.Formatter):

        def format(self, record):
            if hasattr(record, 'formatter'):
                formatter = record.formatter
            else:
                formatter = self._fmt

            if formatter == formatter_title:
                original_msg = record.getMessage()
                trimmed_msg = original_msg[3:]
                width = sum(2 if ord(c) > 127 else 1 for c in trimmed_msg)
                padding_length = max(0, 30 - width)
                padded_msg = trimmed_msg + ' ' * padding_length
                record.msg = '-->' + padded_msg

            return formatter.format(record)

    custom_formatter = CustomFormatter()
    file_handler.setFormatter(custom_formatter)
    console_handler.setFormatter(custom_formatter)

    # 配置根日志器
    logger = logging.getLogger()
    logger.setLevel(logging.NOTSET)
    logger.handlers = [file_handler, console_handler]


def get_logger(name: str,
               log_dir: Optional[Path] = None,
               debug: bool = False) -> logging.Logger:
    """
    获取日志器实例
    
    Args:
        name: 日志器名称
        log_dir: 日志目录
        debug: 是否调试模式
        
    Returns:
        logging.Logger: 日志器实例
    """
    if log_dir:
        configure_logging(log_dir, debug)
    return logging.getLogger(name)


def timed(func: Callable) -> Callable:
    """
    装饰器 - 记录函数执行时间
    
    Args:
        func: 被装饰的函数
        
    Returns:
        Callable: 装饰后的函数
    """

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
    """
    日志上下文管理器
    
    用法:
        with LoggerContext("任务名称", debug=True) as logger:
            logger.info("任务开始")
    """

    def __init__(self, task_name: str, debug: bool = False):
        self.task_name = task_name
        self.debug = debug
        self.log_dir = get_project_root() / LOG_DIR_NAME / task_name

    def __enter__(self) -> logging.Logger:
        configure_logging(self.log_dir, self.debug)
        return logging.getLogger('ArchiveManager')

    def __exit__(self, exc_type, exc_val, exc_tb):
        logger = logging.getLogger('ArchiveManager')
        if exc_type is None:
            logger.info("任务正常结束")
        else:
            logger.error(f"任务异常结束: {exc_type.__name__} - {exc_val}")
