import logging
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.core.core_Modules.file_archiver import (MODULE, FileArchiver,
                                                 execute, paraCheck)
from src.core.module_context import ModuleContext


class FileArchiverRetryTests(unittest.TestCase):

    @staticmethod
    def _archiver():
        class DummyFolder:
            relative_path = ["source"]
            orig_path = "source"

        context = ModuleContext(logging.getLogger(__name__), backend="gui")
        with patch.object(FileArchiver, "_find_7zip", return_value=""):
            return FileArchiver(DummyFolder(), [], "", context)

    def test_time_threshold_status_includes_remaining_minutes(self):
        context = Mock()
        context.mtr.side_effect = lambda key: {
            "Tasks_Start": "start",
            "Zip_TimeCheck":
            "文件 %s 未到压缩时间 (还需 %.1f 分钟)",
        }[key]
        folder = SimpleNamespace(
            m_time=100.0,
            orig_path="C:/logs/folder",
            relative_path=["folder"],
            set_module_status=Mock(),
        )
        manager = SimpleNamespace(
            module_context=context,
            _check_interrupted=lambda: False,
            _flush_locker=Mock(),
        )

        with patch("src.core.core_Modules.file_archiver.time.time",
                   return_value=110.0):
            execute(folder, manager, {"time_threshold": 100})

        status = folder.set_module_status.call_args
        self.assertEqual(
            status.kwargs["error_message"],
            "未到压缩时间 ( 1.5 min）",
        )
        self.assertTrue(status.kwargs["skipped_due_to_time"])

    def test_safe_remove_retries_after_transient_os_error(self):
        archiver = self._archiver()
        original_remove = os.remove
        attempts = 0

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "locked.txt"
            path.write_text("data", encoding="utf-8")

            def remove_once_then_succeed(target):
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    raise PermissionError("file is locked")
                return original_remove(target)

            with patch(
                    "src.core.core_Modules.file_archiver.os.remove",
                    side_effect=remove_once_then_succeed) as remove, patch(
                                     "src.core.core_Modules.file_archiver.time.sleep"
                                 ), patch.object(archiver.ctx, "log"):
                removed = archiver._safe_remove(
                    str(path), max_retries=2, delay=0)

            self.assertTrue(removed)
            self.assertEqual(remove.call_count, 2)
            self.assertFalse(path.exists())

    def test_safe_rename_retries_after_transient_os_error(self):
        archiver = self._archiver()
        original_rename = os.rename
        attempts = 0

        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source"
            target = Path(temp_dir) / "target"
            source.write_text("data", encoding="utf-8")

            def rename_once_then_succeed(src, dst):
                nonlocal attempts
                attempts += 1
                if attempts == 1:
                    raise PermissionError("file is locked")
                return original_rename(src, dst)

            with patch(
                    "src.core.core_Modules.file_archiver.os.rename",
                    side_effect=rename_once_then_succeed) as rename, patch(
                                     "src.core.core_Modules.file_archiver.time.sleep"
                                 ), patch.object(archiver.ctx, "log"):
                renamed = archiver._safe_rename(
                    str(source), str(target), max_retries=2, delay=0)

            self.assertTrue(renamed)
            self.assertEqual(rename.call_count, 2)
            self.assertFalse(source.exists())
            self.assertEqual(target.read_text(encoding="utf-8"), "data")

    def test_merge_retries_replace_and_move_operations(self):
        archiver = self._archiver()
        original_replace = os.replace
        original_move = shutil.move
        replace_attempts = 0
        move_attempts = 0

        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source"
            target = Path(temp_dir) / "target"
            source.mkdir()
            target.mkdir()
            (source / "replace.txt").write_text("new", encoding="utf-8")
            (source / "move.txt").write_text("moved", encoding="utf-8")
            (target / "replace.txt").write_text("old", encoding="utf-8")

            def replace_once_then_succeed(src, dst):
                nonlocal replace_attempts
                replace_attempts += 1
                if replace_attempts == 1:
                    raise PermissionError("file is locked")
                return original_replace(src, dst)

            def move_once_then_succeed(src, dst):
                nonlocal move_attempts
                move_attempts += 1
                if move_attempts == 1:
                    raise PermissionError("file is locked")
                return original_move(src, dst)

            with patch(
                    "src.core.core_Modules.file_archiver.os.replace",
                    side_effect=replace_once_then_succeed) as replace, patch(
                                     "src.core.core_Modules.file_archiver.shutil.move",
                                     side_effect=move_once_then_succeed) as move, patch(
                                         "src.core.core_Modules.file_archiver.time.sleep"
                                     ), patch.object(archiver.ctx, "log"):
                merged = archiver._merge_folders(
                    str(source), str(target))

            self.assertTrue(merged)
            self.assertEqual(replace.call_count, 2)
            self.assertEqual(move.call_count, 2)
            self.assertFalse((source / "replace.txt").exists())
            self.assertFalse((source / "move.txt").exists())
            self.assertEqual((target / "replace.txt").read_text(
                encoding="utf-8"), "new")
            self.assertEqual((target / "move.txt").read_text(
                encoding="utf-8"), "moved")

    def test_directory_move_resumes_after_partial_cross_volume_move(self):
        archiver = self._archiver()
        original_move = shutil.move
        first_attempt = True

        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source"
            target = Path(temp_dir) / "target"
            source.mkdir()
            (source / "first.txt").write_text("first", encoding="utf-8")
            (source / "second.txt").write_text("second", encoding="utf-8")

            def partially_move_then_fail(src, dst):
                nonlocal first_attempt
                if first_attempt and Path(src) == source:
                    first_attempt = False
                    Path(dst).mkdir()
                    (Path(dst) / "first.txt").write_text(
                        "partial", encoding="utf-8")
                    raise PermissionError("temporary copy failure")
                return original_move(src, dst)

            with patch(
                    "src.core.core_Modules.file_archiver.shutil.move",
                    side_effect=partially_move_then_fail) as move, patch(
                        "src.core.core_Modules.file_archiver.time.sleep"
                    ), patch.object(archiver.ctx, "log"):
                moved = archiver._safe_move(
                    str(source), str(target), max_retries=2, delay=0)

            self.assertTrue(moved)
            self.assertEqual(move.call_count, 2)
            self.assertFalse(source.exists())
            self.assertEqual((target / "first.txt").read_text(
                encoding="utf-8"), "first")
            self.assertEqual((target / "second.txt").read_text(
                encoding="utf-8"), "second")


class FileArchiverEngineTests(unittest.TestCase):

    def test_selecting_7zip_26_04_uses_the_bundled_executable(self):
        archiver = FileArchiverRetryTests._archiver()
        archiver.settings = {"compression_engine": "bundled_7z 26.04"}
        expected = FileArchiver._bundled_7zip_26_04_path()

        self.assertTrue(expected)
        with patch.object(archiver.ctx, "log"), patch.object(
                archiver, "_log_7z_version"):
            self.assertEqual(archiver._find_7zip(), expected)

        engine_setting = next(setting for setting in MODULE.settings
                              if setting.key == "compression_engine")
        self.assertIn("bundled_7z 26.04", engine_setting.choices)
        self.assertEqual(
            paraCheck(MODULE, {
                "compression_engine": "bundled_7z 26.04"
            }), [])

    def test_old_engine_values_are_rejected(self):
        for old_value in ("bundled", "7-Zip 26.04"):
            errors = paraCheck(
                MODULE, {"compression_engine": old_value})
            self.assertEqual(len(errors), 1)
            self.assertEqual(errors[0].key, "compression_engine")

    def test_7zip_26_04_selection_reports_missing_resource(self):
        with patch.object(FileArchiver, "_bundled_7zip_26_04_path",
                          return_value=""):
            errors = paraCheck(
                MODULE, {"compression_engine": "bundled_7z 26.04"})

        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].key, "compression_engine")

    def test_auto_falls_back_to_the_new_bundled_7zip(self):
        archiver = FileArchiverRetryTests._archiver()
        expected = FileArchiver._bundled_7zip_26_04_path()

        with patch(
                "src.core.core_Modules.file_archiver._resolve_system_7z_path",
                return_value=""), patch.object(
                    archiver.ctx, "log"), patch.object(
                        archiver, "_log_7z_version"):
            self.assertEqual(archiver._find_7zip(), expected)


if __name__ == "__main__":
    unittest.main()
