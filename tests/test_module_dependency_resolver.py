import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.core.archive_file_traversal import LogFolderDir
from src.core.core_Modules import ModuleDefinition
from src.core.module_dependency_resolver import ModuleDependencyResolver


def _make_module(name):
    return ModuleDefinition(name=name,
                            display_name=name,
                            description="",
                            settings=[],
                            execute=lambda folder, settings:
                            (folder, settings))


class ModuleDependencyResolverTests(unittest.TestCase):

    def setUp(self):
        self.resolver = ModuleDependencyResolver()
        self.previous = _make_module("previous")
        self.current = _make_module("current")
        self.following = _make_module("following")
        self.modules = [self.previous, self.current, self.following]

    def _folder(self, root):
        folder_path = Path(root) / "folder"
        folder_path.mkdir()
        return LogFolderDir(Path(root), ["folder"])

    def test_requires_success_only_from_preceding_modules(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous", success=False)

            skip, reason = self.resolver.should_skip(
                folder, self.current,
                {"require_success_from": ["previous", "following"]},
                self.modules)

            self.assertTrue(skip)
            self.assertIn("previous", reason)

            skip, reason = self.resolver.should_skip(
                folder, self.current, {"require_success_from": ["following"]},
                self.modules)
            self.assertFalse(skip)
            self.assertEqual(reason, "")

    def test_requires_complete_processing_from_preceding_module(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous", all_done=False)

            skip, reason = self.resolver.should_skip(
                folder, self.current,
                {"require_completion_from": ["previous"]}, self.modules)

            self.assertTrue(skip)
            self.assertIn("未全部完成", reason)

    def test_freshness_requirement_skips_when_timestamp_is_missing_or_stale(
            self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            settings = {"require_freshness_from": ["previous"]}

            skip, reason = self.resolver.should_skip(folder, self.current,
                                                     settings, self.modules)
            self.assertTrue(skip)
            self.assertIn("未记录完成时间", reason)

            with patch("src.core.archive_file_traversal.time.time",
                       return_value=100):
                folder.set_module_status("previous")
            with patch("src.core.module_dependency_resolver.os.stat") as stat:
                stat.return_value = SimpleNamespace(st_mtime=106)
                skip, reason = self.resolver.should_skip(
                    folder, self.current, settings, self.modules)

            self.assertTrue(skip)
            self.assertIn("文件夹有更新", reason)


if __name__ == "__main__":
    unittest.main()
