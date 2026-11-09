"""可扩展核心处理模块。"""

from src.core.core_Modules.module_api import (
    ModuleDefinition,
    ModuleRegistry,
    SettingDefinition,
    ValidationError,
)

__all__ = [
    "ModuleDefinition",
    "ModuleRegistry",
    "SettingDefinition",
    "ValidationError",
]
from .image_compressor import *
