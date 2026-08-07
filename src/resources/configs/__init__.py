# src/resources/configs/__init__.py
"""
配置文件包
"""

from pathlib import Path

CONFIGS_DIR = Path(__file__).parent

MACHINES_CONFIG = CONFIGS_DIR / "machines.yaml"
TASKS_CONFIG = CONFIGS_DIR / "tasks.yaml"
SETTINGS_CONFIG = CONFIGS_DIR / "settings.json"

__all__ = ["CONFIGS_DIR", "MACHINES_CONFIG", "TASKS_CONFIG", "SETTINGS_CONFIG"]
