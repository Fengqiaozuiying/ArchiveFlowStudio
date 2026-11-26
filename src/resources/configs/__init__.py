# src/resources/configs/__init__.py
"""
配置文件包
"""

from ...utils.path_utils import get_configs_dir

CONFIGS_DIR = get_configs_dir()

MACHINES_CONFIG = CONFIGS_DIR / "machines.yaml"
TASKS_CONFIG = CONFIGS_DIR / "tasks.yaml"
SETTINGS_CONFIG = CONFIGS_DIR / "settings.json"

__all__ = ["CONFIGS_DIR", "MACHINES_CONFIG", "TASKS_CONFIG", "SETTINGS_CONFIG"]
