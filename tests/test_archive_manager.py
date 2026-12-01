import logging
import os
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
from src.models.enums import TaskStatus
from src.models.task import TaskConfig
from src.utils.path_utils import get_project_root


class ArchiveManagerLoggerIsolationTests(unittest.TestCase):

    def test_task_managers_route_logs_to_isolated_loggers(self):
        class CaptureHandler(logging.Handler):

            def __init__(self):
                super().__init__()
                self.messages = []

            def emit(self, record):
                self.messages.append(record.getMessage())

        with tempfile.TemporaryDirectory() as temp_dir:
            managers = [
                LogArchiveManager(
                    TaskConfig(task_id=task_id,
                               task_name=task_id,
                               directory=temp_dir),
                    module_context=ModuleContext(logger=None, backend="gui"),
                ) for task_id in ("task-one", "task-two")
            ]
            handlers = [CaptureHandler(), CaptureHandler()]

            try:
                for manager, handler in zip(managers, handlers):
                    manager.logger.setLevel(logging.INFO)
                    manager.logger.addHandler(handler)

                managers[0].logger.info("EOL1")
                managers[1].logger.info("EOL2")

                self.assertEqual(handlers[0].messages, ["EOL1"])
                self.assertEqual(handlers[1].messages, ["EOL2"])
            finally:
                for manager, handler in zip(managers, handlers):
                    manager.logger.removeHandler(handler)
                    handler.close()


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

    def test_task_runner_serializes_scans_but_not_task_processing(self):
        state_lock = threading.Lock()
        both_processing = threading.Event()
        active_scans = 0
        max_active_scans = 0
        active_processing = 0
        max_active_processing = 0

        class FakeArchiveManager:

            def __init__(self, *args, **kwargs):
                self.folder_list = []
                self.logger = logging.Logger(
                    f"scan-lock-test-{threading.get_ident()}")

            def __enter__(self):
                nonlocal active_scans, max_active_scans
                with state_lock:
                    active_scans += 1
                    max_active_scans = max(max_active_scans, active_scans)
                time.sleep(0.03)
                with state_lock:
                    active_scans -= 1
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def run(self):
                nonlocal active_processing, max_active_processing
                with state_lock:
                    active_processing += 1
                    max_active_processing = max(max_active_processing,
                                                active_processing)
                    if active_processing == 2:
                        both_processing.set()
                try:
                    if not both_processing.wait(timeout=1):
                        raise AssertionError(
                            "task processing was serialized with scanning")
                finally:
                    with state_lock:
                        active_processing -= 1

        with tempfile.TemporaryDirectory() as temp_dir:
            runners = [
                TaskRunner(
                    TaskConfig(task_id=task_id,
                               task_name=task_id,
                               directory=temp_dir),
                    task_id,
                    lambda *args: None,
                    lambda *args: None,
                    lambda *args: None,
                    lambda *args: None,
                    lambda *args: None,
                ) for task_id in ("scan-one", "scan-two")
            ]
            workers = [
                threading.Thread(target=runner.run) for runner in runners
            ]
            with patch("src.controllers.task_runner.LogArchiveManager",
                       FakeArchiveManager):
                for worker in workers:
                    worker.start()
                for worker in workers:
                    worker.join(timeout=3)

        self.assertTrue(all(not worker.is_alive() for worker in workers))
        self.assertEqual(max_active_scans, 1)
        self.assertEqual(max_active_processing, 2)

    def test_task_runner_skips_scan_lock_when_setting_is_disabled(self):
        class FakeArchiveManager:

            def __init__(self, *args, **kwargs):
                self.folder_list = []
                self.logger = logging.Logger("scan-lock-disabled-test")

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_value, traceback):
                return False

            def run(self):
                pass

        statuses = []
        runner = TaskRunner(
            TaskConfig(task_id="scan-unlocked",
                       task_name="scan-unlocked",
                       directory="C:\\logs"),
            "scan-unlocked",
            lambda _task_id, status, *_args: statuses.append(status),
            lambda *args: None,
            lambda *args: None,
            lambda *args: None,
            lambda *args: None,
            serialize_task_scans=False,
        )

        with patch("src.controllers.task_runner.LogArchiveManager",
                   FakeArchiveManager), patch.object(
                       runner, "_acquire_scan_lock") as acquire_scan_lock:
            runner.run()

        acquire_scan_lock.assert_not_called()
        self.assertNotIn(TaskStatus.FAILED, statuses)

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

    def test_empty_source_directory_creates_no_lock_in_cwd(self):
        lock_name = ".processinglock.By_Yingest.txt"
        with tempfile.TemporaryDirectory() as temp_dir:
            previous_cwd = os.getcwd()
            os.chdir(temp_dir)
            try:
                manager = LogArchiveManager(
                    TaskConfig(task_name="Task", directory=""),
                    module_context=ModuleContext(logging.getLogger(__name__),
                                                 backend="gui"))
                self.assertEqual(manager.lockTXT, "")

                with manager:
                    self.assertFalse(manager.started)
                    self.assertEqual(manager.folder_list, [])

                self.assertFalse((Path(temp_dir) / lock_name).exists())
                self.assertEqual(manager.lockTXT, "")
            finally:
                os.chdir(previous_cwd)

    def test_lock_path_is_absolute_and_inside_source_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            previous_cwd = os.getcwd()
            os.chdir(temp_dir)
            try:
                manager = LogArchiveManager(
                    TaskConfig(task_name="Task", directory="."),
                    module_context=ModuleContext(logging.getLogger(__name__),
                                                 backend="gui"))
                # 相对目录按当前工作目录解析, 锁文件仍必须是绝对路径
                self.assertTrue(os.path.isabs(manager.lockTXT))
                self.assertEqual(Path(manager.lockTXT).parent,
                                 Path(temp_dir).resolve())
            finally:
                os.chdir(previous_cwd)
    def test_program_directory_is_rejected_as_source_directory(self):
        project_root = get_project_root()
        lock_path = project_root / ".processinglock.By_Yingest.txt"

        manager = LogArchiveManager(
            TaskConfig(task_name="Task", directory=str(project_root)),
            module_context=ModuleContext(logging.getLogger(__name__),
                                         backend="gui"))

        self.assertEqual(manager.lockTXT, "")

        with manager:
            self.assertFalse(manager.started)
            self.assertEqual(manager.folder_list, [])

        self.assertFalse(lock_path.exists())


if __name__ == "__main__":
    unittest.main()
