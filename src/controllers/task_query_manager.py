# src/controllers/task_query_manager.py
"""任务运行信息查询。"""

from typing import Dict, Optional

from ..models.enums import TaskStatus
from ..models.task import TaskInfo


class TaskQueryManager:
    """封装任务集合的只读查询。"""

    def __init__(self, tasks: Dict[str, TaskInfo]):
        self._tasks = tasks

    def get_task(self, task_id: str) -> Optional[TaskInfo]:
        return self._tasks.get(task_id)

    def get_all_tasks(self) -> Dict[str, TaskInfo]:
        return self._tasks.copy()

    def get_active_tasks(self) -> Dict[str, TaskInfo]:
        return {
            task_id: task
            for task_id, task in self._tasks.items()
            if task.status.is_active()
        }

    def get_completed_tasks(self) -> Dict[str, TaskInfo]:
        return {
            task_id: task
            for task_id, task in self._tasks.items()
            if task.status.is_finished()
        }

    def get_countdown_tasks(self) -> Dict[str, TaskInfo]:
        return {
            task_id: task
            for task_id, task in self._tasks.items()
            if task.status == TaskStatus.COUNTDOWN
        }

    def get_running_tasks(self) -> Dict[str, TaskInfo]:
        return {
            task_id: task
            for task_id, task in self._tasks.items()
            if task.status == TaskStatus.RUNNING
        }

    def get_task_count(self) -> int:
        return len(self._tasks)

    def get_active_count(self) -> int:
        return len(self.get_active_tasks())
