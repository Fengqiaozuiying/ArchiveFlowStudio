import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.models.module_statistics import ModuleStatistics
from src.models.statistics import StatisticsManager
from src.models.statistics_store import StatisticsStore


class StatisticsManagerSaveTests(unittest.TestCase):

    def setUp(self):
        self.manager = StatisticsManager()
        self.original_store = self.manager._store
        self.original_loaded = self.manager._loaded
        self.original_data = StatisticsManager._data
        StatisticsManager._data = {
            "module": ModuleStatistics(module_name="module",
                                       display_name="Test Module")
        }

    def tearDown(self):
        self.manager._store = self.original_store
        self.manager._loaded = self.original_loaded
        StatisticsManager._data = self.original_data

    def test_manager_loads_records_from_store(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "_statistics.json"
            path.write_text(json.dumps({
                "module": {
                    "module_name": "module",
                    "display_name": "Stored Name",
                    "run_count": 4
                }
            }), encoding="utf-8")
            self.manager._store = StatisticsStore(path)
            self.manager._loaded = False

            loaded = self.manager.get("module")

            if loaded is None:
                self.fail("statistics module was not loaded")
            self.assertEqual(loaded.display_name, "Stored Name")
            self.assertEqual(loaded.run_count, 4)

    def test_save_retries_transient_replace_permission_error(self):
        real_replace = os.replace
        attempts = 0

        def replace_with_transient_lock(source, destination):
            nonlocal attempts
            attempts += 1
            if attempts <= 2:
                raise PermissionError(5, "Access is denied", str(destination))
            real_replace(source, destination)

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "_statistics.json"
            self.manager._store = StatisticsStore(path)
            with patch("src.models.statistics_store.os.replace",
                       side_effect=replace_with_transient_lock), patch(
                           "src.models.statistics_store.time.sleep") as sleep:
                self.manager.save()

            self.assertEqual(attempts, 3)
            self.assertEqual([call.args[0] for call in sleep.call_args_list],
                             [0.1, 0.2])
            saved_data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved_data[0]["module_name"], "module")
            self.assertFalse(list(Path(temp_dir).glob("*.tmp")))

    def test_save_logs_after_permission_error_retries_are_exhausted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "_statistics.json"
            self.manager._store = StatisticsStore(path)
            with patch("src.models.statistics_store.os.replace",
                       side_effect=PermissionError(
                           5, "Access is denied", str(path))) as replace, \
                    patch("src.models.statistics_store.time.sleep") as sleep:
                with self.assertLogs("src.models.statistics",
                                     level="ERROR"):
                    self.manager.save()

            self.assertEqual(replace.call_count, 5)
            self.assertEqual(sleep.call_count, 4)
            self.assertFalse(path.exists())
            self.assertFalse(list(Path(temp_dir).glob("*.tmp")))


class StatisticsStoreLoadTests(unittest.TestCase):

    def test_loads_list_and_legacy_mapping_formats(self):
        cases = (
            ([{
                "module_name": "list-module",
                "display_name": "List Module"
            }], "list-module"),
            ({
                "legacy-key": {
                    "module_name": "legacy-module",
                    "display_name": "Legacy Module"
                }
            }, "legacy-key"),
        )
        for raw, expected_key in cases:
            with self.subTest(raw=raw), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "_statistics.json"
                path.write_text(json.dumps(raw), encoding="utf-8")

                records = StatisticsStore(path).load()

                if records is None:
                    self.fail("statistics file was not loaded")
                self.assertIn(expected_key, records)

    def test_loads_backup_and_restores_primary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "_statistics.json"
            backup = path.with_suffix(path.suffix + ".bak")
            backup.write_text(json.dumps([{
                "module_name": "module",
                "display_name": "Recovered"
            }]), encoding="utf-8")
            path.write_text("{invalid", encoding="utf-8")

            with self.assertLogs("src.models.statistics_store",
                                 level="WARNING"):
                records = StatisticsStore(path).load()

            if records is None:
                self.fail("backup statistics file was not loaded")
            self.assertEqual(records["module"]["display_name"], "Recovered")
            self.assertEqual(path.read_text(encoding="utf-8"),
                             backup.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
