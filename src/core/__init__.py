# src/core/__init__.py
"""
核心功能包

提供：
- LogArchiveManager: 主管理器（接受 TaskConfig）
- CCTasks: file_CDC 模块的 CC 任务实现
- ArchiveTask: 压缩任务
- ModuleContext: 模块执行上下文
- ModuleDefinition / ModuleRegistry / SettingDefinition: 模块 API
"""

from .archive_manager import LogArchiveManager
from .archive_file_traversal import LogFolderDir
from .core_Modules import ModuleDefinition, ModuleRegistry, SettingDefinition
from .core_Modules.file_handler import FileHandler
from .core_Modules.file_archiver import FileArchiver
from .module_context import ModuleContext

__all__ = [
    "LogArchiveManager",
    "LogFolderDir",
    "ModuleContext",
    "FileHandler",
    "ModuleDefinition",
    "ModuleRegistry",
    "SettingDefinition",
    "FileArchiver",
]
