"""任务配置文件的读取、保存和删除。"""

import json
import logging
import uuid
from pathlib import Path
from typing import List, Optional

from ..models.task import TaskConfig
from ..utils.json_config import load_json_with_backup, write_json_atomic
from ..utils.path_utils import get_configs_dir, get_legacy_tasks_dir
from ..utils.user_operation_logger import operation_logger
from ..version import TASK_CONFIG_VERSION
from .task_config_upgrade_manager import (TaskConfigUpgradeEvent,
                                          TaskConfigUpgradeManager)

_logger = logging.getLogger(__name__)


class TaskStore:
    """负责任务配置的持久化，不管理运行时任务状态。"""

    def __init__(self, tasks_dir: Optional[Path] = None):
        if tasks_dir is None:
            self._store_dir = get_configs_dir()
            self._legacy_tasks_dir = get_legacy_tasks_dir()
        else:
            self._store_dir = tasks_dir
            self._legacy_tasks_dir = tasks_dir
        self._tasks_path = self._store_dir / "tasks.json"
        self._config_upgrade_manager = TaskConfigUpgradeManager(
            self._store_dir)
        self._upgrade_events: List[TaskConfigUpgradeEvent] = []
        self._legacy_load_errors: dict[str, str] = {}
        self._unified_load_error: Optional[str] = None

    @property
    def upgrade_events(self) -> tuple[TaskConfigUpgradeEvent, ...]:
        return tuple(self._upgrade_events)

    def load_configs(self) -> List[TaskConfig]:
        self._upgrade_events = []
        if self._tasks_path.exists():
            configs = self._load_unified_configs()
            if self._tasks_path.exists():
                if self._unified_load_error:
                    return configs
                return self._merge_legacy_configs(configs)

        configs, legacy_paths = self._load_legacy_configs()
        if configs and self._write_configs(configs):
            self._cleanup_legacy_paths(legacy_paths)
        return configs

    def _merge_legacy_configs(self,
                              current_configs: List[TaskConfig]
                              ) -> List[TaskConfig]:
        legacy_configs, legacy_paths = self._load_legacy_configs()
        if not legacy_paths:
            return current_configs

        merged = {config.task_id: config for config in current_configs}
        for config in legacy_configs:
            if config.task_id not in merged:
                merged[config.task_id] = config
        merged_configs = list(merged.values())
        if self._write_configs(merged_configs):
            self._cleanup_legacy_paths(legacy_paths)
        merged_configs.sort(key=lambda config: self.safe_task_filename(
            config.task_name))
        return merged_configs

    def _cleanup_legacy_paths(self, paths: List[Path]) -> None:
        for path in paths:
            try:
                path.unlink()
            except OSError as exc:
                _logger.warning("清理已合并任务配置失败 %s: %s", path, exc)
        try:
            self._legacy_tasks_dir.rmdir()
        except OSError:
            pass

    def _load_unified_configs(self) -> List[TaskConfig]:
        self._unified_load_error = None
        try:
            document = load_json_with_backup(self._tasks_path)
            if not isinstance(document, dict):
                raise TypeError("tasks.json 根节点必须为对象")
            document, upgrade_event = (
                self._config_upgrade_manager.upgrade_document(
                    self._tasks_path, document))
            if upgrade_event:
                self._upgrade_events.append(upgrade_event)
                if upgrade_event.action == "incompatible":
                    return []
        except (OSError, TypeError, ValueError) as exc:
            self._unified_load_error = str(exc)
            _logger.warning("任务配置文件加载失败 %s: %s", self._tasks_path, exc)
            return []

        configs = []
        for task_id, raw_config in document.items():
            if task_id == "config_version":
                continue
            try:
                if not isinstance(task_id, str) or not task_id:
                    raise TypeError("任务 ID 必须是非空字符串")
                if not isinstance(raw_config, dict):
                    raise TypeError("任务配置必须是对象")
                config_data = dict(raw_config)
                config_data.setdefault("task_id", task_id)
                config = TaskConfig.from_dict(config_data)
                if not isinstance(config.task_name, str):
                    raise TypeError("任务名称必须是字符串")
            except (TypeError, ValueError, KeyError) as exc:
                _logger.warning("跳过无效任务配置 %s: %s", task_id, exc)
                continue
            if config.task_name and not config.task_name.startswith("_"):
                configs.append(config)
        configs.sort(key=lambda config: self.safe_task_filename(
            config.task_name))
        return configs

    def _load_legacy_configs(self) -> tuple[List[TaskConfig], List[Path]]:
        if not self._legacy_tasks_dir.exists():
            return [], []

        configs = []
        paths = []
        self._legacy_load_errors = {}
        for task_path in sorted(self._legacy_tasks_dir.glob("*.json")):
            if task_path == self._tasks_path or task_path.name.startswith("_"):
                continue
            try:
                upgrade_event = self._config_upgrade_manager.upgrade_file(
                    task_path)
                if upgrade_event:
                    self._upgrade_events.append(upgrade_event)
                    if upgrade_event.action == "incompatible":
                        continue
                config = TaskConfig.from_dict(
                    json.loads(task_path.read_text(encoding="utf-8")))
                if not isinstance(config.task_name, str):
                    raise TypeError("任务名称必须是字符串")
            except (OSError, TypeError, ValueError, KeyError) as exc:
                self._legacy_load_errors[task_path.stem] = str(exc)
                _logger.warning("跳过无效任务配置 %s: %s", task_path, exc)
                continue
            if config.task_name and not config.task_name.startswith("_"):
                if not config.task_id:
                    config.task_id = "t_" + uuid.uuid4().hex[:8]
                configs.append(config)
                paths.append(task_path)
        return configs, paths

    def load_config(self, task_name: str) -> TaskConfig:
        configs = self.load_configs()
        for config in configs:
            if config.task_name == task_name or config.task_id == task_name:
                return config
        if task_name in self._legacy_load_errors:
            raise ValueError(self._legacy_load_errors[task_name])
        for event in self._upgrade_events:
            if event.task_name == task_name and event.action == "incompatible":
                raise ValueError(
                    f"任务 '{task_name}' 的配置版本不兼容，已移至 "
                    f"{event.backup_path}")
        if not self._tasks_path.exists() and not self._legacy_tasks_dir.exists():
            raise FileNotFoundError(f"任务目录不存在: {self._legacy_tasks_dir}")
        available = [config.task_name for config in configs]
        raise FileNotFoundError(
            f"任务 '{task_name}' 不存在。可用任务: {available}")

    def save_config(self, task_id: str, config: TaskConfig) -> bool:
        if not config.task_name:
            return False
        if not config.task_id:
            config.task_id = task_id or "t_" + uuid.uuid4().hex[:8]

        loaded_configs = self.load_configs()
        if self._tasks_path.exists() and self._unified_load_error:
            operation_logger.log_task(task_id, "保存任务失败",
                                      self._unified_load_error)
            return False
        configs = {existing.task_id: existing for existing in loaded_configs}
        configs[config.task_id] = config
        if not self._write_configs(list(configs.values())):
            operation_logger.log_task(task_id, "保存任务失败", "写入合并配置失败")
            return False

        operation_logger.log_task(task_id, "保存任务",
                                  f"name={config.task_name}")
        return True

    def delete_config(self, task_name: str):
        configs = self.load_configs()
        if self._tasks_path.exists() and self._unified_load_error:
            _logger.error("删除任务配置失败，合并配置无法读取: %s",
                          self._unified_load_error)
            return
        remaining = [
            config for config in configs
            if config.task_name != task_name and config.task_id != task_name
        ]
        if len(remaining) == len(configs):
            return
        if not self._write_configs(remaining):
            _logger.error("删除任务配置失败: %s", task_name)

    def _write_configs(self, configs: List[TaskConfig]) -> bool:
        document: dict[str, object] = {
            "config_version": TASK_CONFIG_VERSION
        }
        for config in configs:
            task_id = config.task_id
            if not task_id:
                _logger.error("无法保存缺少 task_id 的任务配置: %s",
                              config.task_name)
                return False
            task_data = config.to_dict()
            task_data.pop("config_version", None)
            task_data.pop("task_id", None)
            document[task_id] = task_data

        try:
            write_json_atomic(self._tasks_path, document)
            return True
        except (OSError, TypeError, ValueError) as exc:
            _logger.error("保存合并任务配置失败 %s: %s", self._tasks_path, exc)
            return False

    @staticmethod
    def safe_task_filename(task_name: str) -> str:
        invalid = '<>:"/\\|?*'
        return "".join("_" if char in invalid else char
                       for char in task_name).strip() or "未命名任务"
