import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from src.controllers.task_group_manager import TaskGroupManager
from src.controllers.task_maintenance_manager import TaskMaintenanceManager
from src.controllers.task_store import TaskStore
from src.models.enums import TaskStatus
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig, TaskInfo


class TaskMaintenanceManagerTests(unittest.TestCase):

    def _create_manager(self, temp_dir, tasks=None):
        tasks = tasks if tasks is not None else {}
        store = TaskStore(Path(temp_dir) / "tasks")
        scheduled_loop_ids = []
        group_manager = TaskGroupManager(
            tasks, lambda task_id: bool(task_id),
            Path(temp_dir) / "groups.json")
        group_manager.load()
        manager = TaskMaintenanceManager(
            tasks=tasks,
            task_store=store,
            group_manager=group_manager,
            get_global_settings=GlobalSettings,
            load_loop_state=dict,
            schedule_restored_loop=scheduled_loop_ids.append,
            save_loop_state=lambda: None,
        )
        return tasks, store, manager

    def test_add_and_restore_tasks_updates_registry_and_signals(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = {}
            store = TaskStore(Path(temp_dir) / "tasks")
            group_manager = TaskGroupManager(
                tasks, lambda task_id: bool(task_id),
                Path(temp_dir) / "groups.json")
            group_manager.load()
            scheduled_loops = []
            manager = TaskMaintenanceManager(
                tasks=tasks,
                task_store=store,
                group_manager=group_manager,
                get_global_settings=GlobalSettings,
                load_loop_state=lambda: {"restored": True},
                schedule_restored_loop=scheduled_loops.append,
                save_loop_state=lambda: None,
            )
            added = []
            statuses = []
            manager.task_added.connect(added.append)
            manager.task_status_changed.connect(
                lambda task_id, status: statuses.append((task_id, status)))

            created_id = manager.add_task(
                TaskConfig(task_name="Created", group_id="default"))
            store.save_config(
                "restored",
                TaskConfig(task_id="restored",
                           task_name="restored",
                           last_run_end_time="2026-01-02T03:04:05"))
            manager.load_saved_tasks()

            self.assertIn(created_id, tasks)
            self.assertEqual(tasks["restored"].status, TaskStatus.IDLE)
            self.assertTrue(tasks["restored"].loop_enabled)
            self.assertEqual(tasks["restored"].end_time,
                             datetime.fromisoformat("2026-01-02T03:04:05"))
            self.assertEqual(scheduled_loops, ["restored"])
            self.assertEqual(added, [created_id, "restored"])
            self.assertEqual(
                statuses,
                [(created_id, TaskStatus.IDLE),
                 ("restored", TaskStatus.IDLE)],
            )

    def test_cleanup_removes_oldest_finished_tasks_and_persists(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            old_end = datetime(2026, 1, 1)
            new_end = datetime(2026, 1, 2)
            tasks = {
                task_id:
                TaskInfo(task_id=task_id,
                         config=TaskConfig(task_id=task_id,
                                           task_name=task_id),
                         status=TaskStatus.COMPLETED,
                         end_time=end_time)
                for task_id, end_time in (("old", old_end), ("new", new_end))
            }
            store = TaskStore(Path(temp_dir) / "tasks")
            for task_id, task in tasks.items():
                store.save_config(task_id, task.config)
            group_manager = TaskGroupManager(
                tasks, lambda task_id: bool(task_id),
                Path(temp_dir) / "groups.json")
            group_manager.load()
            scheduled_loop_ids = []
            saved_loop_states = []
            manager = TaskMaintenanceManager(
                tasks=tasks,
                task_store=store,
                group_manager=group_manager,
                get_global_settings=lambda: GlobalSettings(
                    max_completed_tasks=1),
                load_loop_state=dict,
                schedule_restored_loop=scheduled_loop_ids.append,
                save_loop_state=lambda: saved_loop_states.append(True),
            )
            removed = []
            manager.task_removed.connect(removed.append)

            manager.cleanup_old_completed_tasks()

            self.assertEqual(set(tasks), {"new"})
            self.assertEqual(removed, ["old"])
            self.assertEqual(
                [config.task_name for config in store.load_configs()], ["new"])
            self.assertEqual(saved_loop_states, [True])

    def test_clone_task_uses_unique_name_and_copies_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks, store, manager = self._create_manager(temp_dir)
            original_id = manager.add_task(
                TaskConfig(task_name="Daily logs",
                           modules={"compress": {
                               "options": {
                                   "levels": [1, 2]
                               }
                           }}))
            manager.add_task(TaskConfig(task_name="Daily logs (1)"))

            clone_id = manager.clone_task(original_id)

            if clone_id is None:
                self.fail("Cloning an existing task should succeed")
            self.assertNotEqual(clone_id, original_id)
            clone = tasks[clone_id]
            self.assertEqual(clone.config.task_name, "Daily logs (2)")
            self.assertEqual(clone.config.group_id, "default")
            self.assertIsNone(clone.config.last_run_end_time)
            clone.config.modules["compress"]["options"]["levels"].append(3)
            self.assertEqual(tasks[original_id].config.modules["compress"]
                             ["options"]["levels"], [1, 2])
            self.assertIn("Daily logs (2)",
                          [config.task_name
                           for config in store.load_configs()])
            self.assertIsNone(manager.clone_task("missing"))

    def test_rename_task_saves_new_name_and_removes_old_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks, store, manager = self._create_manager(temp_dir)
            task_id = manager.add_task(TaskConfig(task_name="Before"))

            self.assertTrue(manager.rename_task(task_id, "After"))
            self.assertEqual(tasks[task_id].config.task_name, "After")
            self.assertEqual(
                [config.task_name for config in store.load_configs()],
                ["After"])
            self.assertFalse(manager.rename_task(task_id, "After"))
            self.assertFalse(manager.rename_task("missing", "Another"))


if __name__ == "__main__":
    unittest.main()
