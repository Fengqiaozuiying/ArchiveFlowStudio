# src/controllers/task_store.py
"""任务配置文件的读取、保存和删除。"""

import json
from pathlib import Path
from typing import List, Optional

from ..models.task import TaskConfig
from ..utils.path_utils import get_tasks_dir
from ..utils.user_operation_logger import operation_logger


class TaskStore:
    """负责任务配置文件的持久化，不管理运行时任务状态。"""

    def __init__(self, tasks_dir: Optional[Path] = None):
        self._tasks_dir = tasks_dir or get_tasks_dir()

    def load_configs(self) -> List[TaskConfig]:
        if not self._tasks_dir.exists():
            return []

        configs: List[TaskConfig] = []
        for task_path in sorted(self._tasks_dir.glob("*.json")):
            if task_path.name.startswith("_"):
                continue
            try:
                config = TaskConfig.from_dict(
                    json.loads(task_path.read_text(encoding="utf-8")))
            except (OSError, TypeError, ValueError, KeyError):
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

        data = json.loads(task_path.read_text(encoding="utf-8"))
        return TaskConfig.from_dict(data)

    def save_config(self, task_id: str, config: TaskConfig) -> bool:
        if not config.task_name:
            return False

        self._tasks_dir.mkdir(parents=True, exist_ok=True)
        task_path = self._tasks_dir / (
            f"{self.safe_task_filename(config.task_name)}.json")
        try:
            task_path.write_text(json.dumps(config.to_dict(),
                                            ensure_ascii=False,
                                            indent=2),
                                 encoding="utf-8")
            operation_logger.log_task(task_id, "保存任务",
                                      f"name={config.task_name}")
            return True
        except (OSError, TypeError, ValueError) as e:
            operation_logger.log_task(task_id, "保存任务失败", str(e))
            return False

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
