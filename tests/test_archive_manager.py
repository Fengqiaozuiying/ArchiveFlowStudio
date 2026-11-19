import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.archive_manager import (LogArchiveManager,
                                      _set_windows_console_title)
from src.core.module_context import ModuleContext
from src.models.task import TaskConfig


class SetWindowsConsoleTitleTests(unittest.TestCase):

    def test_title_is_set_for_windows_cli_backend(self):
        context = ModuleContext(logger=None, backend="cli")
        with patch("src.core.archive_manager.sys.platform", "win32"), patch(
                "src.core.archive_manager._set_windows_console_title"
        ) as set_title:
            LogArchiveManager(TaskConfig(task_name="Task",
                                         directory="C:\\logs"),
                              module_context=context)

        set_title.assert_called_once()

    def test_title_is_not_set_for_windows_gui_backend(self):
        context = ModuleContext(logger=None, backend="gui")
        with patch("src.core.archive_manager.sys.platform", "win32"), patch(
                "src.core.archive_manager._set_windows_console_title"
        ) as set_title:
            LogArchiveManager(TaskConfig(task_name="Task",
                                         directory="C:\\logs"),
                              module_context=context)

        set_title.assert_not_called()

    def test_title_is_passed_as_data_without_shell_interpretation(self):
        title = "Archive - test & whoami"
        with patch("ctypes.WinDLL", create=True) as load_library:
            set_title = load_library.return_value.SetConsoleTitleW
            set_title.return_value = 1

            _set_windows_console_title(title, logging.getLogger(__name__))

        load_library.assert_called_once_with("kernel32", use_last_error=True)
        set_title.assert_called_once_with(title)

    def test_windows_api_failure_is_logged(self):
        with patch("ctypes.WinDLL", create=True) as load_library, patch(
                "ctypes.get_last_error", return_value=5, create=True):
            load_library.return_value.SetConsoleTitleW.return_value = 0

            with self.assertLogs(__name__, level="WARNING") as logs:
                _set_windows_console_title(
                    "Archive", logging.getLogger(__name__))

        self.assertIn("Windows 错误码: 5", logs.output[0])

    def test_context_manager_owns_lock_for_processing_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "one" / "two" / "three").mkdir(parents=True)
            config = TaskConfig(task_name="Task",
                                directory=temp_dir,
                                list_depth=3)
            manager = LogArchiveManager(
                config,
                module_context=ModuleContext(logging.getLogger(__name__),
                                             backend="gui"))
            competing_manager = LogArchiveManager(
                config,
                module_context=ModuleContext(logging.getLogger(__name__),
                                             backend="gui"))
            lock_path = Path(manager.lockTXT)

            with manager:
                self.assertTrue(manager.started)
                self.assertTrue(lock_path.exists())
                with competing_manager:
                    self.assertFalse(competing_manager.started)

            self.assertFalse(lock_path.exists())


if __name__ == "__main__":
    unittest.main()
