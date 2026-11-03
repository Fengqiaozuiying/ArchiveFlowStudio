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

from .archive_manager import LogArchiveManager, LogFolderDir, ModuleContext
from .core_Modules import ModuleDefinition, ModuleRegistry, SettingDefinition
from .core_Modules.file_handler import FileHandler
from .core_Modules.file_archiver import FileArchiver
from .core_Modules.image_compressor import ImageCompress, convert_image

__all__ = [
    "LogArchiveManager",
    "LogFolderDir",
    "ModuleContext",
    "FileHandler",
    "ArchiveTask",
    "ModuleDefinition",
    "ModuleRegistry",
    "SettingDefinition",
    "FileArchiver",
    "ImageCompress",
    "convert_image",
]
