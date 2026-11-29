import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from src.core.core_Modules.module_api import ModuleRegistry


class ModuleInstallSecurityTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.resources = Path(self.temp_dir.name) / "resources"
        self.resources.mkdir()
        self.resources_patch = patch(
            "src.core.core_Modules.module_api._get_resources_root",
            return_value=self.resources)
        self.resources_patch.start()
        self.addCleanup(self.resources_patch.stop)
        self.registry = ModuleRegistry()
        self.module_names_before = set(sys.modules)
        self.addCleanup(self._remove_installed_test_modules)

    def _remove_installed_test_modules(self):
        for name in set(sys.modules) - self.module_names_before:
            if name.startswith("_user_module_install_"):
                sys.modules.pop(name, None)

    def _write_package(self, entries):
        archive = Path(self.temp_dir.name) / "module.ygtpkg"
        with zipfile.ZipFile(archive, "w") as package:
            for name, content in entries.items():
                package.writestr(name, content)
        return archive

    def _manifest(self, entry_dir="demo_plugin"):
        return json.dumps({
            "module": {
                "name": "demo_plugin"
            },
            "entry_dir": entry_dir
        })

    def test_install_requires_explicit_trust(self):
        marker = Path(self.temp_dir.name) / "executed.txt"
        code = f"from pathlib import Path; Path({str(marker)!r}).write_text('ran')"
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": code,
        })

        result = self.registry.install_module(str(archive))

        self.assertFalse(result[0])
        self.assertIn("可执行代码", result[1])
        self.assertFalse(marker.exists())
        self.assertFalse((self.resources / "Modules").exists())

    def test_install_rejects_archive_path_traversal(self):
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": "MODULE = None",
            "../../escaped.txt": "outside",
        })

        result = self.registry.install_module(str(archive), trusted=True)

        self.assertFalse(result[0])
        self.assertFalse((self.resources / "escaped.txt").exists())
        self.assertFalse((self.resources / "Modules" /
                          "demo_plugin").exists())

    def test_install_rejects_manifest_install_path_traversal(self):
        archive = self._write_package({
            "manifest.json": self._manifest("../outside"),
            "module/demo_plugin/__init__.py": "MODULE = None",
        })

        result = self.registry.install_module(str(archive), trusted=True)

        self.assertFalse(result[0])
        self.assertFalse((self.resources / "outside").exists())
        self.assertFalse((self.resources / "Modules" /
                          "demo_plugin").exists())

    def test_install_rejects_non_string_manifest_components(self):
        for field, value, expected_message in (
                ("name", 42, "module.name 无效"),
                ("entry_dir", 42, "entry_dir 无效"),
        ):
            with self.subTest(field=field):
                manifest = {
                    "module": {"name": "demo_plugin"},
                    "entry_dir": "demo_plugin",
                }
                if field == "name":
                    manifest["module"]["name"] = value
                else:
                    manifest["entry_dir"] = value

                archive = self._write_package({
                    "manifest.json": json.dumps(manifest),
                    "module/demo_plugin/__init__.py": "MODULE = None",
                })
                result = self.registry.install_module(
                    str(archive), trusted=True)

                self.assertFalse(result[0])
                self.assertIn(expected_message, result[1])
                self.assertFalse((self.resources / "Modules" /
                                  "demo_plugin").exists())

    def test_install_rejects_oversized_package(self):
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": "MODULE = None",
        })

        with patch.object(
                self.registry,
                "MAX_MODULE_PACKAGE_BYTES",
                1):
            result = self.registry.install_module(
                str(archive), trusted=True)

        self.assertFalse(result[0])
        self.assertIn("大小超过限制", result[1])

    def test_install_rejects_too_many_members(self):
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": "MODULE = None",
            "extra.txt": "extra",
        })

        with patch.object(
                ModuleRegistry,
                "MAX_MODULE_MEMBER_COUNT",
                1):
            result = self.registry.install_module(
                str(archive), trusted=True)

        self.assertFalse(result[0])
        self.assertIn("文件数量超过限制", result[1])

    def test_install_rejects_excessive_extracted_size(self):
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": "MODULE = None",
        })

        with patch.object(
                ModuleRegistry,
                "MAX_MODULE_EXTRACTED_BYTES",
                1):
            result = self.registry.install_module(
                str(archive), trusted=True)

        self.assertFalse(result[0])
        self.assertIn("解压后大小超过限制", result[1])

    def test_trusted_package_installs_inside_module_directory(self):
        source = (
            "from src.core.core_Modules.module_api import ModuleDefinition\n"
            "MODULE = ModuleDefinition("
            "name='demo_plugin', display_name='Demo', description='', "
            "settings=[], execute=lambda ctx, values: None)\n")
        archive = self._write_package({
            "manifest.json": self._manifest(),
            "module/demo_plugin/__init__.py": source,
        })

        result = self.registry.install_module(str(archive), trusted=True)

        self.assertTrue(result[0], result[1])
        self.assertEqual(result[2], "demo_plugin")
        installed_dir = self.resources / "Modules" / "demo_plugin"
        self.assertTrue((installed_dir / "__init__.py").is_file())
        metadata = json.loads((self.resources / "Modules" /
                              "_registry.json").read_text(encoding="utf-8"))
        self.assertTrue(metadata["demo_plugin"]["trusted"])

        self.registry._modules.clear()
        self.registry._discover_user_installed()
        self.assertEqual(self.registry._modules["demo_plugin"].source, "user")
        self.assertTrue(self.registry.uninstall_module("demo_plugin"))
        self.assertFalse(installed_dir.exists())

    def test_discovery_skips_linked_plugin_directory(self):
        module_dir = self.resources / "Modules" / "outside_plugin"
        module_dir.mkdir(parents=True)
        marker = Path(self.temp_dir.name) / "executed.txt"
        code = f"from pathlib import Path; Path({str(marker)!r}).write_text('ran')"
        (module_dir / "__init__.py").write_text(code, encoding="utf-8")
        original_check = self.registry._is_symlink_or_junction

        with patch.object(
                self.registry,
                "_is_symlink_or_junction",
                side_effect=lambda path: (
                    Path(path) == module_dir or original_check(path))):
            self.registry._discover_user_installed()

        self.assertFalse(marker.exists())
        self.assertEqual(self.registry._modules, {})

    def test_discovery_skips_unregistered_plugin_code(self):
        module_dir = self.resources / "Modules" / "unregistered_plugin"
        module_dir.mkdir(parents=True)
        marker = Path(self.temp_dir.name) / "executed.txt"
        code = f"from pathlib import Path; Path({str(marker)!r}).write_text('ran')"
        (module_dir / "__init__.py").write_text(code, encoding="utf-8")

        self.registry._discover_user_installed()

        self.assertFalse(marker.exists())
        self.assertEqual(self.registry._modules, {})


if __name__ == "__main__":
    unittest.main()
