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
            tasks_path = tasks_dir / "tasks.json"
            self.assertTrue(tasks_path.exists())
            loaded = store.load_configs()
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].task_id, "task-1")
            self.assertEqual(loaded[0].task_name, "Archive/Logs")
            saved_data = json.loads(
                tasks_path.read_text(encoding="utf-8"))
            self.assertEqual(list(saved_data)[0], "config_version")
            self.assertEqual(saved_data["config_version"], "1.a")
            self.assertEqual(saved_data["task-1"]["schema_version"], 1)
            self.assertNotIn("config_version", saved_data["task-1"])
            self.assertNotIn("task_id", saved_data["task-1"])
            self.assertEqual(
                store.load_config("Archive/Logs").task_id, "task-1")

            store.delete_config("Archive/Logs")

            self.assertTrue(tasks_path.exists())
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
            self.assertEqual(len(logs.output), 1)
            self.assertFalse((tasks_dir / "invalid.json").exists())
            invalid_event = next(
                event for event in store.upgrade_events
                if event.task_name == "invalid")
            self.assertEqual(invalid_event.action, "incompatible")
            self.assertEqual(invalid_event.old_version, "格式无效")

    def test_load_migrates_unversioned_config_and_backups_original(
            self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            legacy_data = TaskConfig(task_id="legacy",
                                     task_name="Legacy").to_dict()
            legacy_data.pop("config_version")
            legacy_data["last_run_end_time"] = "2026-01-02T03:04:05"
            legacy_path = tasks_dir / "Legacy.json"
            original_contents = json.dumps(legacy_data)
            legacy_path.write_text(original_contents, encoding="utf-8")

            loaded = store.load_config("Legacy")

            self.assertEqual(loaded.task_id, "legacy")
            self.assertFalse(legacy_path.exists())
            migrated = json.loads(
                (tasks_dir / "tasks.json").read_text(encoding="utf-8"))
            self.assertEqual(migrated["config_version"], "1.a")
            self.assertEqual(migrated["legacy"]["schema_version"], 1)
            self.assertNotIn("last_run_end_time", migrated["legacy"])

            event = store.upgrade_events[0]
            self.assertEqual(event.action, "updated")
            self.assertEqual(
                json.loads(event.backup_path.read_text(encoding="utf-8")),
                legacy_data)

    def test_existing_bundle_merges_legacy_task_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            legacy_dir = config_dir / "tasks"
            legacy_dir.mkdir()
            with patch("src.controllers.task_store.get_configs_dir",
                       return_value=config_dir), patch(
                           "src.controllers.task_store.get_legacy_tasks_dir",
                           return_value=legacy_dir):
                store = TaskStore()
                current = TaskConfig(task_id="current",
                                     task_name="Current")
                legacy = TaskConfig(task_id="legacy", task_name="Legacy")
                self.assertTrue(store.save_config("current", current))
                legacy_path = legacy_dir / "Legacy.json"
                legacy_path.write_text(json.dumps(legacy.to_dict()),
                                       encoding="utf-8")

                loaded = store.load_configs()

            self.assertEqual({item.task_id for item in loaded},
                             {"current", "legacy"})
            document = json.loads(
                (config_dir / "tasks.json").read_text(encoding="utf-8"))
            self.assertIn("legacy", document)
            self.assertFalse(legacy_path.exists())
            self.assertFalse(legacy_dir.exists())
            self.assertTrue((config_dir / "tasks.json.bak").exists())

    def test_load_migrates_unversioned_task_bundle_and_backs_it_up(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            tasks_path = tasks_dir / "tasks.json"
            original = {
                "legacy": {
                    "task_name": "Legacy",
                    "last_run_end_time": "2026-01-02T03:04:05",
                }
            }
            tasks_path.write_text(json.dumps(original), encoding="utf-8")

            configs = store.load_configs()

            self.assertEqual([config.task_id for config in configs],
                             ["legacy"])
            migrated = json.loads(tasks_path.read_text(encoding="utf-8"))
            self.assertEqual(migrated["config_version"], "1.a")
            self.assertNotIn("last_run_end_time", migrated["legacy"])
            event = store.upgrade_events[0]
            self.assertEqual(event.action, "updated")
            self.assertEqual(json.loads(event.backup_path.read_text(
                encoding="utf-8")), original)

    def test_incompatible_task_bundle_is_moved_to_old_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            tasks_path = tasks_dir / "tasks.json"
            original = {
                "config_version": "2.a",
                "future": {
                    "task_name": "Future"
                }
            }
            tasks_path.write_text(json.dumps(original), encoding="utf-8")

            self.assertEqual(store.load_configs(), [])
            self.assertFalse(tasks_path.exists())
            event = store.upgrade_events[0]
            self.assertEqual(event.action, "incompatible")
            self.assertEqual(json.loads(event.backup_path.read_text(
                encoding="utf-8")), original)

    def test_incompatible_config_is_moved_to_old_version_and_not_loaded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            config_data = TaskConfig(
                task_id="future", task_name="Future").to_dict()
            config_data["config_version"] = "2.a"
            task_path = tasks_dir / "Future.json"
            task_path.write_text(json.dumps(config_data), encoding="utf-8")

            self.assertEqual(store.load_configs(), [])

            self.assertFalse(task_path.exists())
            event = store.upgrade_events[0]
            self.assertEqual(event.action, "incompatible")
            self.assertEqual(event.old_version, "2.a")
            self.assertEqual(
                json.loads(event.backup_path.read_text(encoding="utf-8")),
                config_data)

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
            task_path = tasks_dir / "tasks.json"
            original_contents = task_path.read_text(encoding="utf-8")
            updated = TaskConfig(task_id="task-1",
                                 task_name="Archive",
                                 directory="C:/new")

            real_replace = __import__("os").replace

            def fail_primary_replace(source, destination):
                if Path(destination) == task_path:
                    raise OSError("replace failed")
                real_replace(source, destination)

            with patch("src.utils.json_config.os.replace",
                       side_effect=fail_primary_replace):
                self.assertFalse(store.save_config("task-1", updated))

            self.assertEqual(task_path.read_text(encoding="utf-8"),
                             original_contents)
            self.assertEqual(
                task_path.with_suffix(".json.bak").read_text(
                    encoding="utf-8"), original_contents)
            self.assertEqual(list(tasks_dir.glob(".*.tmp")), [])

    def test_corrupted_bundle_recovers_from_backup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks_dir = Path(temp_dir)
            store = TaskStore(tasks_dir)
            config = TaskConfig(task_id="task-1", task_name="Archive")
            self.assertTrue(store.save_config("task-1", config))
            self.assertTrue(store.save_config("task-1", config))
            tasks_path = tasks_dir / "tasks.json"
            original = tasks_path.read_text(encoding="utf-8")
            tasks_path.write_text("{", encoding="utf-8")

            loaded = store.load_configs()

            self.assertEqual([item.task_id for item in loaded], ["task-1"])
            self.assertEqual(tasks_path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
