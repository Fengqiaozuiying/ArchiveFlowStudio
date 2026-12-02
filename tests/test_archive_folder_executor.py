import tempfile
import unittest
from pathlib import Path

from src.core.archive_file_traversal import LogFolderDir
from src.core.archive_folder_executor import (ArchiveFolderExecutor,
                                             ArchiveInterruptedError)
from src.core.control_event import ControlEvent
from src.core.core_Modules import ModuleDefinition
from src.core.module_dependency_resolver import ModuleDependencyResolver
from src.models.task import TaskConfig


class _ModuleContext:

    def __init__(self):
        self._current_module = None
        self.status_messages = []

    def tick_done(self):
        pass

    def status(self, text, color=""):
        self.status_messages.append((text, color))


class _ExecutionHost:

    def __init__(self, config):
        self.task_config = config
        self.module_context = _ModuleContext()
        self.control = ControlEvent()
        self._debug = False
        self.finished = []
        self.folder_status = []
        self.aborted_remaining = []
        self.logs = []
        self.locker_updates = []

    def _check_interrupted(self):
        return self.control.is_stopped

    def _notify_aborted_remaining(self, enabled_modules):
        self.aborted_remaining.extend(module.name
                                      for module in enabled_modules)

    def _notify_folder_status(self,
                              folder_index,
                              module_name,
                              display_name,
                              action,
                              extra=None):
        self.folder_status.append(
            (folder_index, module_name, display_name, action, extra))

    def _mark_finished(self, folder_idx, module_name, report_progress=True):
        self.finished.append((folder_idx, module_name, report_progress))

    def _flush_locker(self, updates):
        self.locker_updates.append(updates)

    def _logInfo(self, message, app=False):
        self.logs.append((message, app))

    def _logDebug(self, message):
        self.logs.append(message)

    def _logError(self, message):
        self.logs.append(message)

    def _reset_current_module_progress(self):
        pass

    def _mtr(self, key):
        return {
            "ModuleSkip": "skip %s: %s",
            "ModuleDone": "done %s",
            "ModuleError": "error %s: %s",
            "ModuleErrorSkip": "skip remaining after %s",
            "ModuleSkipReason": "dependency failed: %s",
            "ModuleSkipStatus": "skipped due to dependency failure",
        }[key]


def _module(name, execute):
    return ModuleDefinition(name=name,
                            display_name=name,
                            description="",
                            settings=[],
                            execute=execute)


class ArchiveFolderExecutorTests(unittest.TestCase):

    def _folder(self, temp_dir):
        path = Path(temp_dir) / "folder"
        path.mkdir()
        return LogFolderDir(Path(temp_dir), ["folder"])

    def test_runs_modules_and_marks_folder_complete(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TaskConfig(modules={"first": {"enabled": True}})
            host = _ExecutionHost(config)
            executor = ArchiveFolderExecutor(host, ModuleDependencyResolver())
            module = _module(
                "first", lambda folder, manager, settings:
                (folder, manager, settings))

            folder_done, interrupted = executor.execute_folder(
                self._folder(temp_dir), 1, [module])

            self.assertTrue(folder_done)
            self.assertFalse(interrupted)
            self.assertEqual(host.finished, [(1, "first", True)])
            self.assertEqual(host.folder_status[0][3], "start")
            self.assertEqual(host.folder_status[1][3], "done")
            self.assertEqual(host.module_context.status_messages,
                             [("done first", "#27ae60")])
            self.assertIsNone(host.module_context._current_module)

    def test_time_threshold_reports_module_as_skipped(self):
        wait_message = "未到压缩时间 ( 56.6 min）"
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TaskConfig(modules={"compress": {"enabled": True}})
            host = _ExecutionHost(config)
            executor = ArchiveFolderExecutor(host, ModuleDependencyResolver())

            def wait_for_threshold(folder, _manager, _settings):
                folder.set_module_status(
                    "compress",
                    success=True,
                    completion=0.0,
                    all_done=False,
                    skipped_due_to_time=True,
                    error_message=wait_message,
                )

            folder_done, interrupted = executor.execute_folder(
                self._folder(temp_dir), 1,
                [_module("compress", wait_for_threshold)])

            self.assertFalse(folder_done)
            self.assertFalse(interrupted)
            self.assertEqual(host.folder_status[-1][3], "skip")
            self.assertEqual(host.folder_status[-1][4],
                             {"error_message": wait_message})

    def test_skip_file_failure_marks_remaining_modules_skipped(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TaskConfig(modules={
                "first": {
                    "enabled": True,
                    "on_failure": "skip_file"
                },
                "second": {
                    "enabled": True
                },
            })
            host = _ExecutionHost(config)
            executor = ArchiveFolderExecutor(host, ModuleDependencyResolver())
            executed = []

            def fail(folder, manager, settings):
                executed.append(("first", folder, manager, settings))
                raise ValueError("broken")

            def should_not_run(folder, manager, settings):
                executed.append(("second", folder, manager, settings))

            folder = self._folder(temp_dir)
            folder_done, interrupted = executor.execute_folder(
                folder, 1, [_module("first", fail),
                            _module("second", should_not_run)])

            self.assertFalse(folder_done)
            self.assertFalse(interrupted)
            self.assertEqual([entry[0] for entry in executed], ["first"])
            self.assertEqual(folder.module_status["second"]["error_message"],
                             "skipped due to dependency failure")
            self.assertIn((1, "second", "second", "skip_on_failure",
                           {"reason": "dependency failed: first"}),
                          host.folder_status)
            self.assertEqual([item[1] for item in host.finished],
                             ["second", "first"])

    def test_dependency_failure_skips_module_before_execution(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TaskConfig(modules={
                "first": {
                    "enabled": True,
                    "on_failure": "continue"
                },
                "second": {
                    "enabled": True,
                    "require_success_from": ["first"]
                },
            })
            host = _ExecutionHost(config)
            executor = ArchiveFolderExecutor(host, ModuleDependencyResolver())
            executed = []

            def fail(folder, manager, settings):
                executed.append("first")
                raise ValueError("broken")

            def should_not_run(folder, manager, settings):
                executed.append("second")

            folder = self._folder(temp_dir)
            folder_done, interrupted = executor.execute_folder(
                folder, 1, [_module("first", fail),
                            _module("second", should_not_run)])

            self.assertFalse(folder_done)
            self.assertFalse(interrupted)
            self.assertEqual(executed, ["first"])
            self.assertFalse(folder.module_success("second"))
            self.assertEqual([item[1] for item in host.finished],
                             ["first", "second"])
            self.assertEqual(
                [item[3] for item in host.folder_status],
                ["start", "fail", "skip"])

    def test_archive_interruption_marks_module_and_aborts_folder_chain(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config = TaskConfig(modules={
                "first": {
                    "enabled": True
                },
                "second": {
                    "enabled": True
                },
            })
            host = _ExecutionHost(config)
            executor = ArchiveFolderExecutor(host, ModuleDependencyResolver())

            def interrupt(folder, manager, settings):
                if folder is None or manager is None or settings is None:
                    return
                raise ArchiveInterruptedError()

            folder_done, interrupted = executor.execute_folder(
                self._folder(temp_dir), 1,
                [_module("first", interrupt), _module("second", interrupt)])

            self.assertFalse(folder_done)
            self.assertTrue(interrupted)
            self.assertEqual(host.finished, [(1, "first", False)])
            self.assertEqual(host.aborted_remaining, ["first", "second"])


if __name__ == "__main__":
    unittest.main()
