# src/models/__init__.py
"""
数据模型包 - 定义所有数据结构

提供：
- TaskStatus / TaskMode 等枚举
- FolderInfo / FolderStats 文件夹信息
- TaskConfig 任务配置（LogArchiveManager 唯一输入）
- TaskInfo 任务运行时信息
- GlobalSettings 全局应用设置（主题、语言等）
"""

from .enums import TaskStatus, TaskMode
from .folder import FolderInfo, FolderStats
from .task import TaskConfig, TaskInfo, CCTaskConfig, ImportResult
from .settings import GlobalSettings, ThemeColor, ThemeMode, Language

__all__ = [
    "TaskStatus",
    "TaskMode",
    "ThemeMode",
    "ThemeColor",
    "Language",
    "FolderInfo",
    "FolderStats",
    "TaskConfig",
    "TaskInfo",
    "CCTaskConfig",
    "ImportResult",
    "GlobalSettings",
]
