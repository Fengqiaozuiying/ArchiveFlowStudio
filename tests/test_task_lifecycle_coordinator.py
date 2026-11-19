import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_run_reporter import TaskRunReporter
from src.controllers.task_scheduler import TaskScheduler
from src.controllers.task_store import TaskStore
from src.models.enums import TaskStatus
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig, TaskInfo


class TaskLifecycleCoordinatorTests(unittest.TestCase):

    def test_queued_task_starts_after_active_task_finishes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = {
                task_id:
                TaskInfo(task_id=task_id,
                         config=TaskConfig(task_id=task_id,
                                           task_name=task_id))
                for task_id in ("active", "queued")
            }
            tasks["active"].status = TaskStatus.RUNNING
            runners = {}
            scheduler = TaskScheduler()
            task_store = TaskStore(Path(temp_dir) / "tasks")
            reporter = TaskRunReporter(tasks)
            lifecycle = TaskLifecycleCoordinator(
                tasks=tasks,
                runners=runners,
                scheduler=scheduler,
                task_store=task_store,
                run_reporter=reporter,
                get_global_settings=lambda: GlobalSettings(
                    max_parallel_tasks=1),
                validate_task_config=lambda config: bool(config.task_name),
                loop_state_path=Path(temp_dir) / "_loop_state.json",
            )
            status_changes = []
            lifecycle.task_status_changed.connect(
                lambda task_id, status: status_changes.append(
                    (task_id, status)))

            class StubRunner:

                def __init__(self, *args, **kwargs):
                    self.args = args
                    self.kwargs = kwargs

                def run(self):
                    pass

                def stop(self):
                    pass

            try:
                with patch(
                        "src.controllers.task_lifecycle_coordinator.TaskRunner",
                        StubRunner):
                    self.assertTrue(lifecycle.start_task_once("queued"))

                self.assertEqual(tasks["queued"].status, TaskStatus.QUEUED)
                self.assertEqual(scheduler.peek_queued(), "queued")

                lifecycle._on_status_change("active", TaskStatus.COMPLETED,
                                            "done")

                self.assertEqual(tasks["active"].status,
                                 TaskStatus.COMPLETED)
                self.assertEqual(tasks["queued"].status, TaskStatus.PENDING)
                self.assertIsNone(scheduler.peek_queued())
                self.assertIn(("queued", TaskStatus.PENDING), status_changes)
                self.assertEqual(
                    [config.task_name for config in task_store.load_configs()],
                    ["active"],
                )
            finally:
                tasks["queued"].status = TaskStatus.COMPLETED
                lifecycle.cleanup()


if __name__ == "__main__":
    unittest.main()
