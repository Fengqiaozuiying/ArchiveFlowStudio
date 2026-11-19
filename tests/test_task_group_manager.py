import json
import tempfile
import unittest
from pathlib import Path

from src.controllers.task_group_manager import TaskGroupManager
from src.models.group import DEFAULT_GROUP_ID
from src.models.task import TaskConfig, TaskInfo


class TaskGroupManagerTests(unittest.TestCase):

    def test_group_operations_keep_task_order_and_persist(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "groups.json"
            tasks = {
                "first":
                TaskInfo(task_id="first",
                         config=TaskConfig(task_id="first")),
            }
            saved_task_ids = []

            def save_task(task_id: str) -> bool:
                saved_task_ids.append(task_id)
                return True

            manager = TaskGroupManager(tasks, save_task, path)
            manager.load()

            group_id = manager.create_group("Archive")
            tasks["second"] = TaskInfo(
                task_id="second",
                config=TaskConfig(task_id="second", group_id=group_id),
            )
            manager.rebuild_task_orders()

            self.assertTrue(manager.move_task_to_group("first", group_id))
            self.assertTrue(
                manager.reorder_tasks(group_id, ["first", "second"]))
            self.assertTrue(manager.rename_group(group_id, "Archived"))
            self.assertTrue(manager.toggle_group_collapsed(group_id))
            self.assertEqual(manager.get_task_order(group_id),
                             ["first", "second"])
            self.assertEqual(saved_task_ids, ["first"])

            loaded_manager = TaskGroupManager(tasks, lambda task_id: bool(task_id),
                                              path)
            loaded_manager.load()
            loaded_group = loaded_manager.get_group(group_id)
            self.assertIsNotNone(loaded_group)
            self.assertEqual(loaded_group.name, "Archived")
            self.assertTrue(loaded_group.collapsed)
            self.assertEqual(loaded_group.task_order, ["first", "second"])

            self.assertTrue(loaded_manager.delete_group(group_id))
            self.assertEqual(tasks["first"].config.group_id, DEFAULT_GROUP_ID)
            self.assertEqual(tasks["second"].config.group_id,
                             DEFAULT_GROUP_ID)
            self.assertEqual(
                loaded_manager.get_task_order(DEFAULT_GROUP_ID),
                ["first", "second"],
            )

    def test_load_recovers_from_backup_when_primary_file_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "groups.json"
            backup = path.with_suffix(".json.bak")
            path.write_text("{", encoding="utf-8")
            backup.write_text(
                json.dumps([{
                    "group_id": "recovered",
                    "name": "Recovered",
                    "task_order": [],
                }]),
                encoding="utf-8",
            )

            manager = TaskGroupManager({}, lambda task_id: bool(task_id), path)
            manager.load()

            self.assertEqual(manager.get_group("recovered").name, "Recovered")
            self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
