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
            folder.set_module_status("previous",
                                     success=False,
                                     all_done=False,
                                     all_processed=False,
                                     error_message="sample.bmp 还需等待 10 秒")

            skip, reason = self.resolver.should_skip(
                folder, self.current,
                {"require_completion_from": ["previous"]}, self.modules)

            self.assertTrue(skip)
            self.assertIn("符合条件的文件未处理", reason)
            self.assertIn("sample.bmp 还需等待 10 秒", reason)

    def test_success_requirement_includes_failure_details(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous",
                                     success=False,
                                     error_message="OSError: disk is unavailable")

            skip, reason = self.resolver.should_skip(
                folder, self.current,
                {"require_success_from": ["previous"]}, self.modules)

            self.assertTrue(skip)
            self.assertIn("执行报错或中止", reason)
            self.assertIn("OSError: disk is unavailable", reason)

    def test_completion_requirement_ignores_processing_result(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous",
                                     success=False,
                                     all_done=False,
                                     all_processed=True)

            skip, reason = self.resolver.should_skip(
                folder, self.current,
                {"require_completion_from": ["previous"]}, self.modules)

            self.assertFalse(skip)
            self.assertEqual(reason, "")

    def test_success_and_completion_requirements_are_independent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous",
                                     success=False,
                                     all_done=False,
                                     all_processed=True)

            skip, reason = self.resolver.should_skip(
                folder, self.current, {
                    "require_success_from": ["previous"],
                    "require_completion_from": ["previous"],
                }, self.modules)

            self.assertTrue(skip)
            self.assertIn("执行报错或中止", reason)

    def test_completion_requirement_still_applies_after_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous",
                                     success=True,
                                     all_done=False,
                                     all_processed=False)

            skip, reason = self.resolver.should_skip(
                folder, self.current, {
                    "require_success_from": ["previous"],
                    "require_completion_from": ["previous"],
                }, self.modules)

            self.assertTrue(skip)
            self.assertIn("符合条件的文件未处理", reason)

    def test_freshness_requirement_skips_when_timestamp_is_missing_or_stale(
            self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            settings = {"require_freshness_from": ["previous"]}

            skip, reason = self.resolver.should_skip(folder, self.current,
                                                     settings, self.modules)
            self.assertTrue(skip)
            self.assertIn("未记录结束时间", reason)

            with patch("src.core.archive_file_traversal.time.time",
                       return_value=100):
                folder.set_module_status("previous")
            with patch("src.core.module_dependency_resolver.os.stat") as stat:
                stat.return_value = SimpleNamespace(st_mtime=106)
                skip, reason = self.resolver.should_skip(
                    folder, self.current, settings, self.modules)

            self.assertTrue(skip)
            self.assertIn("文件夹有变动", reason)

    def test_freshness_check_is_independent_of_module_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            settings = {"require_freshness_from": ["previous"]}
            with patch("src.core.archive_file_traversal.time.time",
                       return_value=100):
                folder.set_module_status("previous",
                                         success=False,
                                         all_done=False,
                                         all_processed=True)
            with patch("src.core.module_dependency_resolver.os.stat") as stat:
                stat.return_value = SimpleNamespace(st_mtime=101)
                skip, reason = self.resolver.should_skip(
                    folder, self.current, settings, self.modules)

            self.assertFalse(skip)
            self.assertEqual(reason, "")

    def test_freshness_check_skips_if_folder_stat_fails(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            folder = self._folder(temp_dir)
            folder.set_module_status("previous")
            with patch("src.core.module_dependency_resolver.os.stat",
                       side_effect=OSError("permission denied")):
                skip, reason = self.resolver.should_skip(
                    folder, self.current,
                    {"require_freshness_from": ["previous"]}, self.modules)

            self.assertTrue(skip)
            self.assertIn("无法检查", reason)


if __name__ == "__main__":
    unittest.main()
