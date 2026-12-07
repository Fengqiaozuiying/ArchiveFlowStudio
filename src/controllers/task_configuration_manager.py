# src/controllers/task_configuration_manager.py
"""全局设置加载和任务配置验证。"""

import json
import logging
import os
from typing import Optional

from ..core.core_Modules import ModuleRegistry
from ..models.settings import GlobalSettings
from ..models.task import TaskConfig
from ..utils.json_config import load_json_with_backup, write_json_atomic
from ..utils.path_utils import get_config_path, is_program_directory
from ..version import APP_VERSION

_logger = logging.getLogger(__name__)


class TaskConfigurationManager:
    """管理全局设置快照，并验证任务配置及其启用模块。"""

    def __init__(self,
                 global_settings: Optional[GlobalSettings] = None):
        self._global_settings = global_settings
        self._last_load_error: Optional[str] = None

    @property
    def last_load_error(self) -> Optional[str]:
        return self._last_load_error

    @property
    def current_global_settings(self) -> GlobalSettings:
        if self._global_settings is None:
            return self.load_global_settings()
        return self._global_settings

    def load_global_settings(self) -> GlobalSettings:
        self._last_load_error = None
        try:
            settings_path = get_config_path("settings.json")
            if not settings_path.exists():
                self._global_settings = GlobalSettings()
                return self._global_settings
            data = load_json_with_backup(settings_path)
            if not isinstance(data, dict):
                raise TypeError("settings.json 根节点必须为对象")
            self._global_settings = GlobalSettings.from_dict(data)
        except (OSError, TypeError, ValueError) as exc:
            self._last_load_error = str(exc)
            _logger.warning("全局设置加载失败，使用默认值: %s", exc)
            self._global_settings = GlobalSettings()
            return self._global_settings

        if data.get("config_version") != APP_VERSION:
            try:
                self._save_global_settings(settings_path,
                                           self._global_settings)
            except (OSError, TypeError, ValueError) as exc:
                self._last_load_error = str(exc)
                _logger.warning("全局设置版本升级失败: %s", exc)
        return self._global_settings or GlobalSettings()

    def get_global_settings(self) -> GlobalSettings:
        return self.load_global_settings()

    @staticmethod
    def _save_global_settings(settings_path, settings: GlobalSettings):
        write_json_atomic(settings_path, settings.to_dict())

    @staticmethod
    def task_config_errors(config: TaskConfig) -> list[str]:
        if not config.task_name:
            return ["任务名称不能为空"]
        if not config.directory:
            return ["源文件夹路径不能为空"]
        if not os.path.exists(config.directory):
            return [f"源文件夹路径不存在: {config.directory}"]
        # 程序自身所在目录不能作为任务源目录, 避免运行期文件落到程序目录
        if is_program_directory(config.directory):
            return ["程序自身所在目录不能作为任务源目录"]

        errors = []
        registry = ModuleRegistry()
        registry.discover()
        for module in registry.modules(config.module_order or None):
            if not config.is_module_enabled(module.name):
                continue
            values = dict(config.module_settings(module.name))
            if module.name == "File_Handler":
                values["_current_path"] = config.directory
            for error in module.validate(values):
                key = f".{error.key}" if error.key else ""
                errors.append(f"{module.name}{key}: {error.message}")
        return errors

    @staticmethod
    def validate_task_config(config: TaskConfig) -> bool:
        return not TaskConfigurationManager.task_config_errors(config)
