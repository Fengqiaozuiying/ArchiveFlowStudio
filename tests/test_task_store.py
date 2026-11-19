import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            saved_data = json.loads(
                (tasks_dir / "Archive_Logs.json").read_text(
                    encoding="utf-8"))
            self.assertEqual(saved_data["schema_version"], 1)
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
            (tasks_dir / "bad-name.json").write_text(
                json.dumps({"task_name": 42}),
                encoding="utf-8",
            )

            with self.assertLogs("src.controllers.task_store",
                                 level="WARNING") as logs:
                self.assertEqual(store.load_configs(), [])
            self.assertEqual(len(logs.output), 2)

    def test_load_migrates_unversioned_config_and_resaves_current_version(
            self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            legacy_data = TaskConfig(task_id="legacy",
                                     task_name="Legacy").to_dict()
            legacy_data.pop("schema_version")
            (tasks_dir / "Legacy.json").write_text(
                json.dumps(legacy_data), encoding="utf-8")

            loaded = store.load_config("Legacy")

            self.assertEqual(loaded.task_id, "legacy")
            self.assertTrue(store.save_config("legacy", loaded))
            migrated = json.loads(
                (tasks_dir / "Legacy.json").read_text(encoding="utf-8"))
            self.assertEqual(migrated["schema_version"], 1)

    def test_load_rejects_future_schema_and_logs_skipped_task(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            (tasks_dir / "Future.json").write_text(
                json.dumps({
                    "schema_version": 2,
                    "task_name": "Future"
                }),
                encoding="utf-8",
            )

            with self.assertLogs("src.controllers.task_store",
                                 level="WARNING") as logs:
                self.assertEqual(store.load_configs(), [])

            self.assertIn("高于当前支持版本", logs.output[0])
            with self.assertRaisesRegex(ValueError, "高于当前支持版本"):
                store.load_config("Future")

    def test_failed_atomic_replace_preserves_existing_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            original = TaskConfig(task_id="task-1", task_name="Archive")
            self.assertTrue(store.save_config("task-1", original))
            task_path = tasks_dir / "Archive.json"
            original_contents = task_path.read_text(encoding="utf-8")
            updated = TaskConfig(task_id="task-1",
                                 task_name="Archive",
                                 directory="C:/new")

            with patch("src.controllers.task_store.os.replace",
                       side_effect=OSError("replace failed")):
                self.assertFalse(store.save_config("task-1", updated))

            self.assertEqual(task_path.read_text(encoding="utf-8"),
                             original_contents)
            self.assertEqual(list(tasks_dir.glob(".*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
