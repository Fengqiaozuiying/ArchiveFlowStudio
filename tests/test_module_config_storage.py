import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.core.core_Modules.module_api import ModuleRegistry


class ModuleConfigStorageTests(unittest.TestCase):

    def test_existing_modules_bundle_loads_and_saves_with_backup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            modules_path = config_dir / "modules.json"
            modules_path.write_text(
                json.dumps({
                    "order": ["Example"],
                    "Example": {
                        "settings": {
                            "quality": 5
                        },
                        "enabled": False,
                        "on_failure": "continue",
                    },
                }),
                encoding="utf-8",
            )

            with patch(
                    "src.core.core_Modules.module_api.get_configs_dir",
                    return_value=config_dir):
                registry = ModuleRegistry()
                registry._modules = {
                    "Example": SimpleNamespace(name="Example", settings=[])
                }

                registry._load_default_settings()
                self.assertEqual(registry._load_loaded_order(), ["Example"])
                self.assertEqual(
                    registry.load_default_settings("Example"),
                    {
                        "settings": {
                            "quality": 5
                        },
                        "enabled": False,
                        "on_failure": "continue",
                    },
                )
                self.assertTrue(
                    registry.save_default_settings("Example", {"quality": 8}))

            saved = json.loads(modules_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["Example"]["settings"]["quality"], 8)
            backup = modules_path.with_suffix(".json.bak")
            self.assertEqual(
                json.loads(backup.read_text(encoding="utf-8"))["Example"]
                ["settings"]["quality"], 5)

    def test_previous_per_module_files_are_not_imported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir)
            old_modules_dir = config_dir / "modules"
            old_modules_dir.mkdir()
            order_path = old_modules_dir / "_Order.json"
            module_path = old_modules_dir / "Example.json"
            order_path.write_text(json.dumps(["Example"]), encoding="utf-8")
            module_path.write_text(
                json.dumps({"quality": 5}), encoding="utf-8")

            with patch(
                    "src.core.core_Modules.module_api.get_configs_dir",
                    return_value=config_dir):
                registry = ModuleRegistry()
                registry._modules = {
                    "Example": SimpleNamespace(name="Example", settings=[])
                }

                registry._load_default_settings()

                self.assertEqual(registry._load_loaded_order(), [])
                self.assertEqual(
                    registry.load_default_settings("Example")["settings"], {})

            self.assertTrue(order_path.exists())
            self.assertTrue(module_path.exists())
            self.assertFalse((config_dir / "modules.json").exists())


if __name__ == "__main__":
    unittest.main()
