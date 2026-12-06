import json
"""GUI integration tests; run with ``python tools/run_gui_tests.py``."""

import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.controllers.completed_record_store import CompletedRecordStore
from src.controllers.task_controller import TaskController
from src.controllers.task_group_manager import TaskGroupManager
from src.controllers.task_lifecycle_coordinator import TaskLifecycleCoordinator
from src.controllers.task_store import TaskStore
from src.models.enums import TaskStatus
from src.models.task import TaskConfig


class TaskControllerMaintenanceTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _create_controller(self, temp_dir):
        root = Path(temp_dir)
        tasks_dir = root / "tasks"
        groups_path = root / "groups.json"
        loop_state_path = root / "_loop_state.json"
        config_dir = root / "configs"
        config_dir.mkdir(exist_ok=True)

        def create_group_manager(tasks, save_task, parent=None):
            return TaskGroupManager(tasks,
                                    save_task,
                                    path=groups_path,
                                    parent=parent)

        def create_lifecycle(**kwargs):
            return TaskLifecycleCoordinator(
                **kwargs, loop_state_path=loop_state_path)

        with patch("src.controllers.task_controller.TaskStore",
                   return_value=TaskStore(tasks_dir)), \
                patch("src.controllers.task_controller.CompletedRecordStore",
                      return_value=CompletedRecordStore(
                          config_dir / "completed_records")), \
                patch("src.controllers.task_controller.TaskGroupManager",
                      side_effect=create_group_manager), \
                patch("src.controllers.task_controller.TaskLifecycleCoordinator",
                      side_effect=create_lifecycle), \
                patch("src.controllers.task_configuration_manager.get_config_path",
                      side_effect=lambda name: config_dir / name):
            return TaskController("unused")

    def test_add_and_remove_task_persists_and_updates_group(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)
            added = []
            removed = []
            controller.task_added.connect(added.append)
            controller.task_removed.connect(removed.append)

            task_id = controller.add_task(
                TaskConfig(task_name="Daily logs"))
            self.assertTrue(controller.save_task(task_id))
            self.assertEqual(added, [task_id])
            self.assertIn(task_id, controller.get_all_tasks())
            self.assertEqual(
                [config.task_name
                 for config in controller._task_store.load_configs()],
                ["Daily logs"],
            )
            self.assertEqual(
                controller.get_task_order_in_group("default"), [task_id])

            self.assertTrue(controller.remove_task(task_id))
            self.assertNotIn(task_id, controller.get_all_tasks())
            self.assertEqual(removed, [task_id])
            self.assertEqual(controller._task_store.load_configs(), [])
            self.assertEqual(controller.get_task_order_in_group("default"), [])
            controller.cleanup()

    def test_renaming_task_emits_settings_updated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)
            task_id = controller.add_task(TaskConfig(task_name="Before"))
            updated = []
            controller.task_settings_updated.connect(updated.append)

            self.assertTrue(controller.rename_task(task_id, "After"))

            self.assertEqual(updated, [task_id])
            self.assertEqual(controller.get_task(task_id).config.task_name,
                             "After")
            controller.cleanup()

    def test_controller_restores_saved_task_and_loop_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir) / "tasks"
            TaskStore(tasks_dir).save_config(
                "restored",
                TaskConfig(task_id="restored",
                           task_name="Restored",
                           schedule_time=41))
            (Path(temp_dir) / "_loop_state.json").write_text(
                json.dumps({
                    "Restored": {
                        "enabled": True,
                        "interval": 17,
                    }
                }),
                encoding="utf-8",
            )
            controller = self._create_controller(temp_dir)

            task = controller.get_task("restored")
            self.assertIsNotNone(task)
            self.assertEqual(task.status, TaskStatus.IDLE)
            self.assertTrue(task.loop_enabled)
            self.assertEqual(task.config.schedule_time, 41)
            self.assertIsNone(task.end_time)
            self.assertEqual(controller.get_task_order_in_group("default"),
                             ["restored"])
            controller.cleanup()

    def test_task_finish_does_not_remove_completed_task_configs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            controller = self._create_controller(temp_dir)
            removed = []
            controller.task_removed.connect(removed.append)
            task_ids = {}
            for name in ("Older", "Newer"):
                task_id = controller.add_task(TaskConfig(task_name=name))
                controller.save_task(task_id)
                task_ids[name] = task_id
            controller._completed_record_store.append_batch(
                task_ids["Older"], [], "completed", max_records=100)
            older_records = controller._completed_record_store.load(
                task_ids["Older"])

            controller.tasks[task_ids["Older"]].status = TaskStatus.COMPLETED
            controller.tasks[task_ids["Older"]].end_time = datetime(2026, 1, 1)
            controller.tasks[task_ids["Newer"]].status = TaskStatus.COMPLETED
            controller.tasks[task_ids["Newer"]].end_time = datetime(2026, 1, 2)

            controller._lifecycle.tasks_finished.emit()

            self.assertIn(task_ids["Older"], controller.tasks)
            self.assertIn(task_ids["Newer"], controller.tasks)
            self.assertEqual(removed, [])
            self.assertEqual(
                controller._completed_record_store.load(task_ids["Older"]),
                older_records,
            )
            self.assertEqual(controller.get_task_order_in_group("default"),
                             [task_ids["Older"], task_ids["Newer"]])
            self.assertEqual(
                [config.task_name
                 for config in controller._task_store.load_configs()],
                ["Newer", "Older"],
            )
            controller.cleanup()


if __name__ == "__main__":
    unittest.main()
