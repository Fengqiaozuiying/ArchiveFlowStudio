# src/core/__init__.py
"""
核心功能包

提供：
- LogArchiveManager: 主管理器（接受 TaskConfig）
- CCTasks: file_CDC 模块的 CC 任务实现
- ArchiveTask: 压缩任务
- convert_image / batch_convert_images: 图像转换
- ModuleDefinition / ModuleRegistry / SettingDefinition: 模块 API
"""

from .archive_manager import LogArchiveManager, LogFolderDir
from .archive_task import ArchiveTask
from .image_converter import convert_image, batch_convert_images
from .core_Modules import ModuleDefinition, ModuleRegistry, SettingDefinition
from .core_Modules.file_CDC import CCTasks

__all__ = [
    "LogArchiveManager",
    "LogFolderDir",
    "CCTasks",
    "ArchiveTask",
    "convert_image",
    "batch_convert_images",
    "ModuleDefinition",
    "ModuleRegistry",
    "SettingDefinition",
]
