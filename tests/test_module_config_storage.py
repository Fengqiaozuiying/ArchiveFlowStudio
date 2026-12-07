import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.core.core_Modules.module_api import ModuleRegistry


class ModuleConfigStorageTests(unittest.TestCase):

    def test_legacy_module_configs_and_order_are_merged(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            resources = Path(temp_dir) / "resources"
            legacy_dir = resources / "configs" / "modules"
            legacy_dir.mkdir(parents=True)
            (legacy_dir / "_Order.json").write_text(
                json.dumps({"order": ["Example"]}), encoding="utf-8")
            (legacy_dir / "Example.json").write_text(
                json.dumps({
                    "settings": {
                        "quality": 5
                    },
                    "enabled": False,
                    "on_failure": "continue",
                }),
                encoding="utf-8",
            )

            with patch(
                    "src.core.core_Modules.module_api.get_configs_dir",
                    return_value=resources / "configs"):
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

            unified_path = resources / "configs" / "modules.json"
            saved = json.loads(unified_path.read_text(encoding="utf-8"))
            self.assertEqual(saved["order"], ["Example"])
            self.assertEqual(saved["Example"]["settings"]["quality"], 8)
            self.assertFalse((legacy_dir / "_Order.json").exists())
            self.assertFalse((legacy_dir / "Example.json").exists())
            backup = unified_path.with_suffix(".json.bak")
            self.assertTrue(backup.exists())
            self.assertEqual(
                json.loads(backup.read_text(encoding="utf-8"))["Example"]
                ["settings"]["quality"], 5)


if __name__ == "__main__":
    unittest.main()
