import os
import logging
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open, patch

from src.controllers.task_runner import TaskRunner
from src.gui.content.task_settings_tab import TaskSettingsTab
from src.models.task import TaskConfig
from src.utils import crash_handlers
from src.utils import path_utils


class _TextWidget:

    def __init__(self, text=""):
        self._text = text

    def setEnabled(self, enabled):
        pass

    def text(self):
        return self._text

    def setText(self, text):
        self._text = text


class TaskLogPathTests(unittest.TestCase):

    def test_app_log_path_uses_timestamp_and_date_directories(self):
        fixed_time = time.struct_time((2026, 12, 1, 14, 19, 44, 1, 335, -1))
        fixed_timestamp_ns = 1796134784123456789
        with tempfile.TemporaryDirectory() as temp_dir:
            logs_dir = Path(temp_dir) / "Logs"
            with patch.object(path_utils, "get_logs_dir",
                              return_value=logs_dir), \
                    patch.object(path_utils.time, "localtime",
                                 return_value=fixed_time), \
                    patch.object(path_utils.time, "time_ns",
                                 return_value=fixed_timestamp_ns):
                log_file = path_utils.get_app_log_file()

            self.assertEqual(
                log_file,
                logs_dir / "app" / "2026" / "12" / "01" /
                "app_2026-12-01_141944.log",
            )
            self.assertTrue(log_file.parent.is_dir())

    def test_system_monitor_uses_dated_system_state_directory(self):
        fixed_time = time.struct_time((2026, 12, 1, 14, 19, 44, 1, 335, -1))
        with tempfile.TemporaryDirectory() as temp_dir:
            logs_dir = Path(temp_dir) / "Logs"
            with patch.object(path_utils, "get_logs_dir",
                              return_value=logs_dir), \
                    patch.object(path_utils.time, "localtime",
                                 return_value=fixed_time), \
                    patch.object(path_utils.time, "time_ns",
                                 return_value=1796134784123456789):
                monitor = crash_handlers.SystemMonitor()

            expected_dir = (logs_dir / "system_state" / "2026" / "12" /
                            "01")
            self.assertEqual(
                monitor._log_path,
                expected_dir / f"system_state_{os.getpid()}.log",
            )
            self.assertTrue(expected_dir.is_dir())

    def test_fault_handler_uses_dated_crash_directory(self):
        fixed_time = time.struct_time((2026, 12, 1, 14, 19, 44, 1, 335, -1))
        old_crash_file = crash_handlers._crash_faulthandler_file
        old_monitor = crash_handlers._system_monitor
        with tempfile.TemporaryDirectory() as temp_dir:
            logs_dir = Path(temp_dir) / "Logs"
            open_mock = mock_open()
            try:
                with patch.object(path_utils, "get_logs_dir",
                                  return_value=logs_dir), \
                        patch.object(path_utils.time, "localtime",
                                     return_value=fixed_time), \
                        patch.object(path_utils.time, "time_ns",
                                     return_value=1796134784123456789), \
                        patch("builtins.open", open_mock), \
                        patch("src.utils.crash_handlers.faulthandler.enable"), \
                        patch("src.utils.crash_handlers.SystemMonitor"), \
                        patch("src.utils.crash_handlers.atexit.register"), \
                        patch("src.utils.crash_handlers.signal.signal"), \
                        patch.object(crash_handlers.sys, "excepthook"):
                    crash_handlers.install_fault_handlers()

                expected_path = (logs_dir / "crash" / "2026" / "12" / "01" /
                                 f"crash_{os.getpid()}.log")
                open_mock.assert_called_once_with(
                    str(expected_path), "a", encoding="utf-8")
            finally:
                crash_handlers._crash_faulthandler_file = old_crash_file
                crash_handlers._system_monitor = old_monitor

    def test_default_task_log_directory_is_next_to_program(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            program_dir = Path(temp_dir)
            executable = program_dir / "ArchiveFlowStudio.exe"
            for frozen in (False, True):
                with patch.object(path_utils.sys, "frozen", frozen,
                                  create=True), \
                        patch.object(path_utils.sys, "executable",
                                     str(executable)), \
                        patch.object(path_utils, "_read_log_save_dir_from_settings",
                                     return_value=""):
                    if not frozen:
                        project_root = program_dir / "project"
                        with patch.object(path_utils, "get_project_root",
                                          return_value=project_root):
                            task_dir = path_utils.get_task_log_dir(
                                "ExampleTask")
                        expected_root = project_root
                    else:
                        task_dir = path_utils.get_task_log_dir("ExampleTask")
                        expected_root = program_dir

                self.assertEqual(
                    task_dir,
                    expected_root / "Logs" / "Tasks" / "ExampleTask",
                )

    def test_default_task_log_path_uses_year_and_month_directories(self):
        fixed_time = time.struct_time((2026, 1, 2, 3, 4, 5, 4, 2, -1))
        with tempfile.TemporaryDirectory() as temp_dir:
            logs_dir = Path(temp_dir) / "Logs"
            with patch.object(path_utils, "get_logs_dir",
                              return_value=logs_dir), \
                    patch.object(path_utils.time, "localtime",
                                 return_value=fixed_time), \
                    patch.object(path_utils.time, "time_ns",
                                 return_value=1767323045123456789):
                task_dir = path_utils.get_task_log_dir("ExampleTask")
                log_file = path_utils.get_task_log_file("ExampleTask")

            expected_dir = logs_dir / "Tasks" / "ExampleTask"
            self.assertEqual(task_dir, expected_dir)
            self.assertEqual(
                log_file,
                expected_dir / "2026" / "01" / "02" /
                "ExampleTask_2026-01-02_03-04-05-123456.log",
            )
            self.assertTrue(log_file.parent.is_dir())

    def test_custom_task_log_directory_is_used(self):
        fixed_time = time.struct_time((2026, 1, 2, 3, 4, 5, 4, 2, -1))
        with tempfile.TemporaryDirectory() as temp_dir:
            custom_dir = Path(temp_dir) / "custom" / "ExampleTask"
            with patch.object(path_utils.time, "localtime",
                              return_value=fixed_time), \
                    patch.object(path_utils.time, "time_ns",
                                 return_value=1767323045123456789):
                log_file = path_utils.get_task_log_file(
                    "ExampleTask", str(custom_dir))

            self.assertEqual(
                log_file,
                custom_dir / "2026" / "01" / "02" /
                "ExampleTask_2026-01-02_03-04-05-123456.log",
            )
            self.assertTrue(log_file.parent.is_dir())

    def test_task_logs_created_on_same_day_get_distinct_timestamps(self):
        fixed_time = time.struct_time((2026, 1, 2, 3, 4, 5, 4, 2, -1))
        timestamps = iter((1767323045123456789, 1767323045123457789))
        with tempfile.TemporaryDirectory() as temp_dir:
            logs_dir = Path(temp_dir) / "Logs"
            with patch.object(path_utils, "get_logs_dir",
                              return_value=logs_dir), \
                    patch.object(path_utils.time, "localtime",
                                 return_value=fixed_time), \
                    patch.object(path_utils.time, "time_ns",
                                 side_effect=lambda: next(timestamps)):
                first_log = path_utils.get_task_log_file("ExampleTask")
                second_log = path_utils.get_task_log_file("ExampleTask")

            self.assertEqual(first_log.parent, second_log.parent)
            self.assertNotEqual(first_log, second_log)
            self.assertTrue(first_log.parent.is_dir())

    def test_old_config_logs_default_is_replaced_but_custom_path_is_kept(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = Path(temp_dir) / "config"
            default_log_dir = Path(temp_dir) / "Logs" / "Tasks" / "ExampleTask"
            task = SimpleNamespace(
                config=SimpleNamespace(task_name="ExampleTask"))
            controller = SimpleNamespace(get_task=lambda task_id: task)

            for existing_path, expected_path in (
                    (str(config_dir / "logs" / "ExampleTask"),
                     str(default_log_dir)),
                    (str(Path(temp_dir) / "custom"), str(Path(temp_dir) /
                                                          "custom"))):
                path_edit = _TextWidget(existing_path)
                tab = SimpleNamespace(
                    log_box=_TextWidget(),
                    log_save_path_edit=path_edit,
                    log_browse_btn=_TextWidget(),
                    controller=controller,
                    task_id="task-1",
                )
                with patch(
                        "src.gui.content.task_settings_tab.get_configs_dir",
                        return_value=config_dir), patch(
                            "src.gui.content.task_settings_tab.get_task_log_dir",
                            return_value=default_log_dir):
                    TaskSettingsTab._update_log_save_state(tab, True)

                self.assertEqual(path_edit.text(), expected_path)

    def test_task_runner_only_creates_enabled_file_logs_at_custom_path(self):
        callback = lambda *args, **kwargs: None
        config = TaskConfig(
            task_name="ExampleTask",
            log_save_enabled=False,
            log_save_path="custom/logs",
        )
        runner = TaskRunner(config, "task-1", callback, callback, callback,
                            callback, callback)

        with patch("src.utils.logger.create_task_log_handler") as create:
            self.assertIsNone(runner._create_task_file_handler())
            create.assert_not_called()

            config.log_save_enabled = True
            config.debug = True
            handler = logging.NullHandler()
            create.return_value = handler

            self.assertIs(runner._create_task_file_handler(), handler)

        create.assert_called_once_with(
            "ExampleTask", debug=True, log_dir="custom/logs")


if __name__ == "__main__":
    unittest.main()
