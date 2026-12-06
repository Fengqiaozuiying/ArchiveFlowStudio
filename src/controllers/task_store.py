# src/controllers/task_store.py
"""任务配置文件的读取、保存和删除。"""

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import List, Optional

from ..models.task import TaskConfig
from ..utils.path_utils import get_tasks_dir
from ..utils.user_operation_logger import operation_logger
from .task_config_upgrade_manager import (TaskConfigUpgradeEvent,
                                          TaskConfigUpgradeManager)

_logger = logging.getLogger(__name__)


class TaskStore:
    """负责任务配置文件的持久化，不管理运行时任务状态。"""

    def __init__(self, tasks_dir: Optional[Path] = None):
        self._tasks_dir = tasks_dir or get_tasks_dir()
        self._config_upgrade_manager = TaskConfigUpgradeManager(
            self._tasks_dir)
        self._upgrade_events: List[TaskConfigUpgradeEvent] = []

    @property
    def upgrade_events(self) -> tuple[TaskConfigUpgradeEvent, ...]:
        return tuple(self._upgrade_events)

    def load_configs(self) -> List[TaskConfig]:
        self._upgrade_events = []
        if not self._tasks_dir.exists():
            return []

        configs: List[TaskConfig] = []
        for task_path in sorted(self._tasks_dir.glob("*.json")):
            if task_path.name.startswith("_"):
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
                _logger.warning("跳过无效任务配置 %s: %s", task_path, exc)
                continue
            if config.task_name and not config.task_name.startswith("_"):
                configs.append(config)
        return configs

    def load_config(self, task_name: str) -> TaskConfig:
        if not self._tasks_dir.exists():
            raise FileNotFoundError(f"任务目录不存在: {self._tasks_dir}")

        task_path = self._tasks_dir / (
            f"{self.safe_task_filename(task_name)}.json")
        if not task_path.exists():
            available = [path.stem for path in self._tasks_dir.glob("*.json")]
            raise FileNotFoundError(f"任务 '{task_name}' 不存在。可用任务: {available}")

        upgrade_event = self._config_upgrade_manager.upgrade_file(task_path)
        if upgrade_event:
            self._upgrade_events.append(upgrade_event)
            if upgrade_event.action == "incompatible":
                raise ValueError(
                    f"任务 '{task_name}' 的配置版本不兼容，已移至 "
                    f"{upgrade_event.backup_path}")

        data = json.loads(task_path.read_text(encoding="utf-8"))
        return TaskConfig.from_dict(data)

    def save_config(self, task_id: str, config: TaskConfig) -> bool:
        if not config.task_name:
            return False

        task_path = self._tasks_dir / (
            f"{self.safe_task_filename(config.task_name)}.json")
        temp_path = None
        try:
            self._tasks_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                    mode="w",
                    encoding="utf-8",
                    dir=self._tasks_dir,
                    prefix=f".{task_path.name}.",
                    suffix=".tmp",
                    delete=False) as temp_file:
                temp_path = Path(temp_file.name)
                json.dump(config.to_dict(),
                          temp_file,
                          ensure_ascii=False,
                          indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
            os.replace(temp_path, task_path)
            temp_path = None
            operation_logger.log_task(task_id, "保存任务",
                                      f"name={config.task_name}")
            return True
        except (OSError, TypeError, ValueError) as e:
            operation_logger.log_task(task_id, "保存任务失败", str(e))
            _logger.error("保存任务配置失败 %s: %s", task_path, e)
            return False
        finally:
            if temp_path is not None:
                try:
                    temp_path.unlink()
                except FileNotFoundError:
                    pass
                except OSError as cleanup_error:
                    _logger.warning("清理临时任务配置失败 %s: %s",
                                    temp_path, cleanup_error)

    def delete_config(self, task_name: str):
        task_path = self._tasks_dir / f"{self.safe_task_filename(task_name)}.json"
        try:
            if task_path.exists():
                task_path.unlink()
        except OSError:
            pass

    @staticmethod
    def safe_task_filename(task_name: str) -> str:
        invalid = '<>:"/\\|?*'
        return "".join("_" if char in invalid else char
                       for char in task_name).strip() or "未命名任务"
