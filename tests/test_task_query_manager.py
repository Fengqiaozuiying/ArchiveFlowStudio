import unittest

from src.controllers.task_query_manager import TaskQueryManager
from src.models.enums import TaskStatus
from src.models.task import TaskConfig, TaskInfo


class TaskQueryManagerTests(unittest.TestCase):

    def setUp(self):
        self.tasks = {}
        for task_id, status in (
            ("idle", TaskStatus.IDLE),
            ("pending", TaskStatus.PENDING),
            ("running", TaskStatus.RUNNING),
            ("pausing", TaskStatus.PAUSING),
            ("countdown", TaskStatus.COUNTDOWN),
            ("completed", TaskStatus.COMPLETED),
            ("failed", TaskStatus.FAILED),
        ):
            self.tasks[task_id] = TaskInfo(
                task_id=task_id,
                config=TaskConfig(task_name=task_id),
                status=status,
            )
        self.manager = TaskQueryManager(self.tasks)

    def test_filters_tasks_by_lifecycle_status(self):
        self.assertEqual(set(self.manager.get_active_tasks()), {
            "pending", "running", "pausing"
        })
        self.assertEqual(set(self.manager.get_completed_tasks()), {
            "completed", "failed"
        })
        self.assertEqual(set(self.manager.get_countdown_tasks()), {"countdown"})
        self.assertEqual(set(self.manager.get_running_tasks()), {"running"})
        self.assertEqual(self.manager.get_active_count(), 3)

    def test_task_lookups_and_count_keep_existing_copy_semantics(self):
        self.assertIs(self.manager.get_task("running"), self.tasks["running"])
        self.assertIsNone(self.manager.get_task("missing"))
        self.assertEqual(self.manager.get_task_count(), len(self.tasks))

        task_snapshot = self.manager.get_all_tasks()
        self.assertEqual(task_snapshot, self.tasks)
        task_snapshot.clear()
        self.assertEqual(self.manager.get_task_count(), len(self.tasks))


if __name__ == "__main__":
    unittest.main()
