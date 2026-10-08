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

from .enums import TaskStatus, FolderStatus, ArchiveStatus, TaskMode
from .folder import FolderInfo, FolderStats
from .task import TaskConfig, TaskInfo, CCTaskConfig
from .settings import GlobalSettings, ThemeMode, Language

__all__ = [
    "TaskStatus",
    "FolderStatus",
    "ArchiveStatus",
    "TaskMode",
    "ThemeMode",
    "Language",
    "FolderInfo",
    "FolderStats",
    "TaskConfig",
    "TaskInfo",
    "CCTaskConfig",
    "GlobalSettings",
]
