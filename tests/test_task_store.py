import json
import tempfile
import unittest
from pathlib import Path

from src.controllers.task_store import TaskStore
from src.models.task import TaskConfig


class TaskStoreTests(unittest.TestCase):

    def test_save_load_and_delete_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            config = TaskConfig(task_id="task-1", task_name="Archive/Logs")

            self.assertTrue(store.save_config("task-1", config))
            self.assertTrue((tasks_dir / "Archive_Logs.json").exists())
            loaded = store.load_configs()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].task_id, "task-1")
            self.assertEqual(loaded[0].task_name, "Archive/Logs")
            self.assertEqual(
                store.load_config("Archive/Logs").task_id, "task-1")

            store.delete_config("Archive/Logs")

            self.assertFalse((tasks_dir / "Archive_Logs.json").exists())
            self.assertEqual(store.load_configs(), [])

    def test_load_skips_metadata_and_invalid_config_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            (tasks_dir / "_groups.json").write_text("{}", encoding="utf-8")
            (tasks_dir / "invalid.json").write_text("{", encoding="utf-8")
            (tasks_dir / "unnamed.json").write_text(
                json.dumps({"task_name": "_internal"}),
                encoding="utf-8",
            )

            self.assertEqual(store.load_configs(), [])


if __name__ == "__main__":
    unittest.main()
