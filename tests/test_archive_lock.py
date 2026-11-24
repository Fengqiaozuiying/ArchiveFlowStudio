import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.archive_lock import ArchiveDirectoryLock


class ArchiveDirectoryLockTests(unittest.TestCase):

    def test_lock_is_exclusive_until_released(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / ".processing.lock"
            first = ArchiveDirectoryLock(str(path), lambda: "processing")
            second = ArchiveDirectoryLock(str(path), lambda: "processing")

            lock_file = first.acquire()
            try:
                self.assertIsNotNone(lock_file)
                self.assertIn(f"PID={os.getpid()}", path.read_text(
                    encoding="utf-8"))
                self.assertIsNone(second.acquire())
            finally:
                first.release(lock_file)

            self.assertFalse(path.exists())

    def test_stale_lock_is_removed_and_recreated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / ".processing.lock"
            path.write_text("PID=987654321\nstale", encoding="utf-8")
            lock = ArchiveDirectoryLock(str(path), lambda: "processing")

            with patch("src.core.archive_lock.psutil.pid_exists",
                       return_value=False) as pid_exists:
                lock_file = lock.acquire()

            try:
                self.assertIsNotNone(lock_file)
                pid_exists.assert_called_once_with(987654321)
                self.assertIn(f"PID={os.getpid()}", path.read_text(
                    encoding="utf-8"))
            finally:
                lock.release(lock_file)

    def test_relative_path_is_never_locked(self):
        relative = ".processinglock.should_not_exist.txt"
        lock = ArchiveDirectoryLock(relative, lambda: "processing")

        self.assertIsNone(lock.acquire())
        self.assertFalse(Path(relative).exists())

    def test_missing_parent_directory_is_not_locked(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "missing" / ".processing.lock"
            lock = ArchiveDirectoryLock(str(path), lambda: "processing")

            self.assertIsNone(lock.acquire())
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
