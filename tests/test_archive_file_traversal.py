import tempfile
import unittest
from pathlib import Path

from src.core.archive_file_traversal import ArchiveFileTraversal, LogFolderDir
from src.models.task import TaskConfig


class ArchiveFileTraversalTests(unittest.TestCase):

    def test_scan_folder_limit_config_defaults_and_round_trips(self):
        config = TaskConfig.from_dict({"directory": "C:\\logs"})

        self.assertEqual(config.max_scan_folders, 50)
        self.assertEqual(
            TaskConfig.from_dict({"max_scan_folders": 100}).max_scan_folders,
            99)
        self.assertEqual(TaskConfig(max_scan_folders=2).max_scan_folders, 10)
        config.max_scan_folders = 25
        restored = TaskConfig.from_dict(config.to_dict())
        self.assertEqual(restored.max_scan_folders, 25)

    def test_scans_directories_to_configured_depth_in_sorted_order(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "zeta" / "nested").mkdir(parents=True)
            (root / "alpha" / "nested").mkdir(parents=True)
            (root / "top-level.txt").write_text("ignored", encoding="utf-8")
            traversal = ArchiveFileTraversal(
                TaskConfig(directory=str(root), list_depth=2),
                check_started=lambda: None,
                is_interrupted=lambda: False,
                log_info=lambda _message: None,
            )

            folders = traversal.get_all_folders()

            self.assertTrue(all(isinstance(folder, LogFolderDir)
                                for folder in folders))
            self.assertEqual(
                [folder.relative_path for folder in folders],
                [["alpha", "nested"], ["zeta", "nested"]],
            )
            self.assertFalse(traversal.scan_limit_reached)

    def test_stops_scanning_after_folder_limit_is_exceeded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name in (
                    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot",
                    "golf", "hotel", "india", "juliet", "kilo", "lima"):
                (root / name / "nested").mkdir(parents=True)

            traversal = ArchiveFileTraversal(
                TaskConfig(directory=str(root),
                           list_depth=2,
                           max_scan_folders=10),
                check_started=lambda: None,
                is_interrupted=lambda: False,
                log_info=lambda _message: None,
            )

            folders = traversal.get_all_folders()

            self.assertEqual(
                [folder.relative_path for folder in folders], [[name, "nested"]
                                                               for name in (
                                                                   "alpha",
                                                                   "bravo",
                                                                   "charlie",
                                                                   "delta",
                                                                   "echo",
                                                                   "foxtrot",
                                                                   "golf",
                                                                   "hotel",
                                                                   "india",
                                                                   "juliet",
                                                               )])
            self.assertTrue(traversal.scan_limit_reached)

    def test_exact_folder_limit_does_not_report_truncated_scan(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name in (
                    "alpha", "bravo", "charlie", "delta", "echo", "foxtrot",
                    "golf", "hotel", "india", "juliet"):
                (root / name / "nested").mkdir(parents=True)

            traversal = ArchiveFileTraversal(
                TaskConfig(directory=str(root),
                           list_depth=2,
                           max_scan_folders=10),
                check_started=lambda: None,
                is_interrupted=lambda: False,
                log_info=lambda _message: None,
            )

            folders = traversal.get_all_folders()

            self.assertEqual(len(folders), 10)
            self.assertFalse(traversal.scan_limit_reached)

    def test_removes_only_empty_directories_beyond_cleanup_depth(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            removable = root / "parent" / "empty"
            removable.mkdir(parents=True)
            retained = root / "parent" / "nonempty"
            retained.mkdir()
            (retained / "keep.txt").write_text("keep", encoding="utf-8")
            messages = []
            traversal = ArchiveFileTraversal(
                TaskConfig(directory=str(root),
                           list_depth=3,
                           cleanup_depth=1),
                check_started=lambda: None,
                is_interrupted=lambda: False,
                log_info=messages.append,
            )

            traversal.remove_empty()

            self.assertFalse(removable.exists())
            self.assertTrue(retained.exists())
            self.assertEqual(messages, [f"[Remove] {removable}"])

    def test_interruption_prevents_empty_directory_cleanup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            empty = root / "parent" / "empty"
            empty.mkdir(parents=True)
            traversal = ArchiveFileTraversal(
                TaskConfig(directory=str(root),
                           list_depth=3,
                           cleanup_depth=1),
                check_started=lambda: None,
                is_interrupted=lambda: True,
                log_info=lambda _message: None,
            )

            traversal.remove_empty()

            self.assertTrue(empty.exists())


if __name__ == "__main__":
    unittest.main()
