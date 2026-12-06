import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.controllers.task_configuration_manager import TaskConfigurationManager
from src.core.core_Modules.module_api import ValidationError
from src.models.settings import GlobalSettings
from src.models.task import TaskConfig
from src.utils.path_utils import get_project_root
from src.version import APP_VERSION


class TaskConfigurationManagerTests(unittest.TestCase):

    def test_initial_settings_snapshot_is_reused_without_loading(self):
        settings = GlobalSettings()
        manager = TaskConfigurationManager(settings)

        with patch(
                "src.controllers.task_configuration_manager.get_config_path",
                side_effect=AssertionError("settings should not be reloaded")):
            self.assertIs(manager.current_global_settings, settings)

    def test_legacy_completed_task_limit_is_ignored(self):
        manager = TaskConfigurationManager()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            with patch(
                    "src.controllers.task_configuration_manager.get_config_path",
                    return_value=path):
                path.write_text(
                    json.dumps({
                        "max_completed_tasks": 3,
                        "serialize_task_scans": False,
                        "config_version": "0.9.1.21",
                    }),
                    encoding="utf-8")
                self.assertNotIn("max_completed_tasks",
                                 manager.get_global_settings().to_dict())
            saved_data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved_data["config_version"], APP_VERSION)
            self.assertFalse(saved_data["serialize_task_scans"])
            self.assertNotIn("max_completed_tasks", saved_data)
            self.assertFalse((Path(temp_dir) / "OldVersion").exists())

    def test_legacy_task_end_time_is_ignored(self):
        config = TaskConfig.from_dict({
            "task_name": "Legacy",
            "last_run_end_time": "2026-01-02T03:04:05",
        })

        self.assertEqual(config.task_name, "Legacy")
        self.assertNotIn("last_run_end_time", config.to_dict())

    def test_task_scan_serialization_setting_defaults_on_and_round_trips(self):
        self.assertTrue(
            GlobalSettings.from_dict({}).serialize_task_scans)

        settings = GlobalSettings(
            serialize_task_scans=False,
            web_data_sharing_network_ip="192.168.25.10")
        restored = GlobalSettings.from_dict(settings.to_dict())

        self.assertFalse(restored.serialize_task_scans)
        self.assertEqual(restored.web_data_sharing_network_ip,
                         "192.168.25.10")

    def test_completed_record_limit_defaults_to_100_and_is_clamped(self):
        self.assertEqual(GlobalSettings().max_completed_records, 100)
        self.assertEqual(
            GlobalSettings.from_dict(
                {"max_completed_records": -1}).max_completed_records, 0)
        self.assertEqual(
            GlobalSettings.from_dict(
                {"max_completed_records": 250}).max_completed_records, 200)

    def test_invalid_global_settings_log_warning_and_use_defaults(self):
        manager = TaskConfigurationManager()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            path.write_text("{invalid", encoding="utf-8")
            with patch(
                    "src.controllers.task_configuration_manager.get_config_path",
                    return_value=path):
                with self.assertLogs(
                        "src.controllers.task_configuration_manager",
                        level="WARNING"):
                    settings = manager.load_global_settings()

            self.assertEqual(settings, GlobalSettings())
            self.assertIsNotNone(manager.last_load_error)

    def test_non_object_global_settings_log_warning_and_use_defaults(self):
        manager = TaskConfigurationManager()
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            path.write_text("[]", encoding="utf-8")
            with patch(
                    "src.controllers.task_configuration_manager.get_config_path",
                    return_value=path):
                with self.assertLogs(
                        "src.controllers.task_configuration_manager",
                        level="WARNING"):
                    settings = manager.load_global_settings()

            self.assertEqual(settings, GlobalSettings())
            self.assertEqual(manager.last_load_error,
                             "settings.json 根节点必须为对象")

    def test_task_validation_checks_path_and_enabled_modules(self):
        manager = TaskConfigurationManager()
        module = Mock()
        module.name = "compress"
        module.validate.return_value = []
        registry = Mock()
        registry.modules.return_value = [module]
        with tempfile.TemporaryDirectory() as temp_dir, patch(
                "src.controllers.task_configuration_manager.ModuleRegistry",
                return_value=registry):
            config = TaskConfig(
                task_name="Daily logs",
                directory=temp_dir,
                module_order=["compress"],
                modules={"compress": {
                    "enabled": True,
                    "quality": 5
                }},
            )

            self.assertTrue(manager.validate_task_config(config))
            registry.discover.assert_called_once_with()
            registry.modules.assert_called_once_with(["compress"])
            module.validate.assert_called_once_with({"enabled": True,
                                                     "quality": 5})

            module.validate.reset_mock()
            module.validate.return_value = [
                ValidationError(key="quality", message="invalid quality")
            ]
            self.assertFalse(manager.validate_task_config(config))
            module.validate.assert_called_once()
            self.assertEqual(
                manager.task_config_errors(config),
                ["compress.quality: invalid quality"],
            )

            invalid_config = TaskConfig(task_name="Daily logs",
                                        directory=str(
                                            Path(temp_dir) / "missing"))
            self.assertFalse(manager.validate_task_config(invalid_config))

            program_dir_config = TaskConfig(
                task_name="Daily logs", directory=str(get_project_root()))
            self.assertFalse(manager.validate_task_config(program_dir_config))

    def test_file_handler_validation_receives_task_source_path(self):
        manager = TaskConfigurationManager()
        module = Mock()
        module.name = "File_Handler"
        module.validate.return_value = []
        registry = Mock()
        registry.modules.return_value = [module]
        with tempfile.TemporaryDirectory() as temp_dir, patch(
                "src.controllers.task_configuration_manager.ModuleRegistry",
                return_value=registry):
            config = TaskConfig(
                task_name="Daily logs",
                directory=temp_dir,
                module_order=["File_Handler"],
                modules={"File_Handler": {
                    "enabled": True,
                    "task_lists": [],
                }},
            )

            self.assertTrue(manager.validate_task_config(config))
            module.validate.assert_called_once_with({
                "enabled": True,
                "task_lists": [],
                "_current_path": temp_dir,
            })


if __name__ == "__main__":
    unittest.main()
