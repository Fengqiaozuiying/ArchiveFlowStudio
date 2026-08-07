# src/models/__init__.py
"""
数据模型包 - 定义所有数据结构

提供：
- TaskStatus: 任务状态枚举
- FolderStatus: 文件夹状态枚举
- ArchiveStatus: 压缩状态枚举
- TaskMode: 任务模式枚举
- FolderInfo: 文件夹信息
- TaskConfig: 任务配置
- TaskInfo: 任务运行时信息
- GlobalSettings: 全局设置
- CCTaskConfig: CC任务配置
- TaskSettings: 任务设置
"""

from .enums import TaskStatus, FolderStatus, ArchiveStatus, TaskMode
from .folder import FolderInfo, FolderStats
from .task import TaskConfig, TaskInfo, CCTaskConfig, TaskSettings
from .settings import GlobalSettings, ThemeMode, Language

__all__ = [
    # 枚举
    "TaskStatus",
    "FolderStatus",
    "ArchiveStatus",
    "TaskMode",
    "ThemeMode",
    "Language",
    # 文件夹
    "FolderInfo",
    "FolderStats",
    # 任务
    "TaskConfig",
    "TaskInfo",
    "CCTaskConfig",
    "TaskSettings",
    # 设置
    "GlobalSettings",
]
