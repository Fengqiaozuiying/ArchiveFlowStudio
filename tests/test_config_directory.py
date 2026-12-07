import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.utils import path_utils


class ConfigDirectoryTests(unittest.TestCase):

    def test_development_uses_resource_configs_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            resources = Path(temp_dir) / "src" / "resources"
            with patch.object(path_utils.sys, "frozen", False, create=True), \
                    patch.object(path_utils, "get_resources_dir",
                                 return_value=resources):
                config_dir = path_utils.get_configs_dir()

            self.assertEqual(config_dir, resources / "configs")
            self.assertTrue(config_dir.is_dir())

    def test_legacy_config_files_move_to_root_and_empty_dirs_are_removed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / "config"
            tasks_dir = config_dir / "tasks"
            modules_dir = config_dir / "modules"
            tasks_dir.mkdir(parents=True)
            modules_dir.mkdir()
            (tasks_dir / "_groups.json").write_text("[]", encoding="utf-8")
            (tasks_dir / "_loop_state.json").write_text("{}",
                                                        encoding="utf-8")
            (modules_dir / "_statistics.json").write_text("[]",
                                                          encoding="utf-8")

            path_utils._migrate_legacy_config_layout(config_dir)

            self.assertEqual((config_dir / "groups.json").read_text("utf-8"),
                             "[]")
            self.assertEqual(
                (config_dir / "loop_state.json").read_text("utf-8"), "{}")
            self.assertEqual(
                (config_dir / "statistics.json").read_text("utf-8"), "[]")
            self.assertFalse(tasks_dir.exists())
            self.assertFalse(modules_dir.exists())

    def test_frozen_uses_config_directory_next_to_executable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir) / "ArchiveFlowStudio.exe"
            with patch.object(path_utils.sys, "frozen", True, create=True), \
                    patch.object(path_utils.sys, "executable",
                                 str(executable)):
                config_path = path_utils.get_config_path("settings.json")

            self.assertEqual(config_path, Path(temp_dir) / "config" /
                             "settings.json")
            self.assertTrue(config_path.parent.is_dir())

    def test_frozen_migrates_legacy_configs_once_over_packaged_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            executable = root / "ArchiveFlowStudio.exe"
            config_dir = root / "config"
            legacy_dir = root / "_internal" / "resources" / "configs"
            config_dir.mkdir()
            legacy_dir.mkdir(parents=True)
            (config_dir / "settings.json").write_text("packaged default")
            (legacy_dir / "settings.json").write_text("user settings")

            with patch.object(path_utils.sys, "frozen", True, create=True), \
                    patch.object(path_utils.sys, "executable",
                                 str(executable)):
                config_path = path_utils.get_config_path("settings.json")
                self.assertEqual(config_path.read_text(), "user settings")

                config_path.write_text("updated settings")
                (legacy_dir / "settings.json").write_text("stale settings")
                path_utils.get_configs_dir()

            self.assertEqual(config_path.read_text(), "updated settings")

    def test_frozen_seeds_external_config_from_packaged_resources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            executable = root / "ArchiveFlowStudio.exe"
            packaged_configs = root / "_internal" / "resources" / "configs"
            packaged_configs.mkdir(parents=True)
            (packaged_configs / "settings.json").write_text("default settings")

            with patch.object(path_utils.sys, "frozen", True, create=True), \
                    patch.object(path_utils.sys, "executable",
                                 str(executable)):
                config_path = path_utils.get_config_path("settings.json")

            self.assertEqual(config_path.read_text(), "default settings")


if __name__ == "__main__":
    unittest.main()
