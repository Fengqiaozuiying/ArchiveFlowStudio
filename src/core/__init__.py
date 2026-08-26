# src/core/__init__.py
"""
核心功能包 - 归档和清理的核心逻辑

提供：
- LogArchiveManager: 主管理器
- CCTasks: 清理任务
- ArchiveTask: 压缩任务
- convert_image: 图像转换
- AppConfig: 应用配置
"""

from .archive_manager import LogArchiveManager
from .cc_tasks import CCTasks
from .archive_task import ArchiveTask
from .image_converter import convert_image, batch_convert_images
from .config_loader import AppConfig, ConfigError
from .core_Modules import ModuleDefinition, ModuleRegistry, SettingDefinition

__all__ = [
    "LogArchiveManager", "CCTasks", "ArchiveTask", "convert_image",
    "batch_convert_images", "AppConfig", "ConfigError", "ModuleDefinition",
    "ModuleRegistry", "SettingDefinition"
]
