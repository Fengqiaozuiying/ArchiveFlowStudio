import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.controllers.task_template_manager import TaskTemplateManager
from src.models.task import TaskConfig


class TaskTemplateManagerTests(unittest.TestCase):

    def test_default_config_path_is_template_json(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "template.json"
            with patch(
                    "src.controllers.task_template_manager.get_config_path",
                    return_value=path) as get_config_path:
                self.assertEqual(
                    TaskTemplateManager().get_machine_templates(), {})

            get_config_path.assert_called_once_with("template.json")

    def test_loads_templates_and_caches_machine_list(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "template.json"
            templates = {
                "templates": {
                    "Office": {
                        "machine": "Office",
                    },
                },
            }
            path.write_text(json.dumps(templates), encoding="utf-8")
            manager = TaskTemplateManager(path)

            self.assertEqual(manager.get_machine_template("Office"),
                             {"machine": "Office"})
            self.assertEqual(manager.get_machine_names(), ["Office"])

            path.write_text(json.dumps({"templates": {}}), encoding="utf-8")
            self.assertEqual(manager.get_machine_names(), ["Office"])

    def test_save_serializes_module_versions_and_invalidates_caches(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "template.json"
            manager = TaskTemplateManager(path)
            config = TaskConfig(
                directory="C:\\Logs",
                list_depth=4,
                max_scan_folders=50,
                scan_blacklist=["cache", ".git"],
                exclude_empty_folders=True,
                modules={"clean": {"enabled": True}},
                module_order=["clean"],
            )
            registry = SimpleNamespace(
                discover=lambda: None,
                modules=lambda: [SimpleNamespace(name="clean", version="2.1")],
            )

            self.assertEqual(manager.get_machines(), [])
            with patch(
                    "src.controllers.task_template_manager.ModuleRegistry",
                    return_value=registry):
                self.assertEqual(
                    manager.save_machine_template(" Office ", config), "ok")

            self.assertEqual(manager.get_machine_names(), ["Office"])
            self.assertEqual(
                manager.get_machine_template("Office")["modules"]["clean"]
                ["_version"], "2.1")
            self.assertEqual(manager.save_machine_template("Office", config),
                             "exists")
            self.assertEqual(manager.save_machine_template("", config),
                             "invalid")

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["templates"]["Office"]["start"]["list_depth"],
                             4)
            self.assertEqual(
                saved["templates"]["Office"]["start"]["max_scan_folders"],
                50)
            self.assertTrue(
                saved["templates"]["Office"]["start"]
                ["exclude_empty_folders"])
            self.assertEqual(
                saved["templates"]["Office"]["start"]["scan_blacklist"],
                ["cache", ".git"])

    def test_delete_removes_template_and_invalidates_caches(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "template.json"
            path.write_text(json.dumps({
                "templates": {
                    "Office": {"machine": "Office"},
                    "Studio": {"machine": "Studio"},
                },
            }), encoding="utf-8")
            manager = TaskTemplateManager(path)
            self.assertEqual(manager.get_machine_names(), ["Office", "Studio"])

            self.assertEqual(manager.delete_machine_template("Office"), "ok")
            self.assertIsNone(manager.get_machine_template("Office"))
            self.assertEqual(manager.get_machine_names(), ["Studio"])
            self.assertEqual(
                json.loads(path.read_text(encoding="utf-8"))["templates"],
                {"Studio": {"machine": "Studio"}})
            self.assertEqual(
                manager.delete_machine_template("Missing"), "not_found")


if __name__ == "__main__":
    unittest.main()
