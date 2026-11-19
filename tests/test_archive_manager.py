import logging
import tempfile
import unittest
from pathlib import Path
import threading
import time
from unittest.mock import patch

from src.core.archive_manager import (LogArchiveManager,
                                      _set_windows_console_title)
from src.core.control_event import ControlEvent
from src.core.core_Modules.file_archiver import FileArchiver
from src.controllers.task_runner import TaskRunner
from src.core.module_context import ModuleContext
from src.models.task import TaskConfig


class SetWindowsConsoleTitleTests(unittest.TestCase):

    def test_stop_does_not_block_caller(self):
        config = TaskConfig(task_name="Task", directory="C:\\logs")
        runner = TaskRunner(
            config,
            "task-id",
            lambda *args: None,
            lambda *args: None,
            lambda *args: None,
            lambda *args: None,
            lambda *args: None,
        )

        release = threading.Event()

        def blocked_worker():
            release.wait(1)

        worker = threading.Thread(target=blocked_worker)
        worker.start()
        runner._thread = worker

        started = time.monotonic()
        runner.stop(timeout=30)
        elapsed = time.monotonic() - started

        release.set()
        worker.join(timeout=1)
        self.assertLess(elapsed, 0.2)
        self.assertTrue(runner._control.stop_requested)

    def test_7zip_output_loop_checks_stop_request(self):
        class FakeProcess:
            def __init__(self):
                self.stdout = iter(["100% - progress\n"] * 100)
                self.terminate_called = False

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def terminate(self):
                self.terminate_called = True

            def wait(self, timeout=None):
                return 0

            def kill(self):
                pass

        control = ControlEvent()
        control.request_stop()
        fake_process = FakeProcess()
        context = ModuleContext(
            logger=logging.getLogger(__name__), backend="gui")

        class DummyFolder:
            relative_path = []
            orig_path = ""

        archiver = FileArchiver(
            DummyFolder(),
            [],
            "",
            context,
            control=control,
        )
        with patch("src.core.core_Modules.file_archiver.subprocess.Popen",
                   return_value=fake_process):
            result = archiver._zip_core("7z")

        self.assertEqual(result, -99)
        self.assertTrue(fake_process.terminate_called)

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
