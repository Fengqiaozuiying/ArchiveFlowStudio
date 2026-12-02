import os
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from src.core.core_Modules.file_handler import FileHandler, MODULE, paraCheck
from src.core.core_Modules.file_processing_base import PermanentActionError


class _Context:

    def mtr(self, key):
        if key == "Action_Error":
            return "Action %s failed for %s: %s"
        return key

    def log(self, *args, **kwargs):
        pass

    def tick(self, *args, **kwargs):
        pass

    def store_log(self, *args, **kwargs):
        pass


class FileHandlerCopyCutTests(unittest.TestCase):

    def _handler(self, source):
        return FileHandler(source, [], _Context())

    @staticmethod
    def _task(action, target, **options):
        return ("copy-task", action, 0, [r".*"], target, options)

    def test_local_copy_verifies_content(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as target:
            source_file = os.path.join(source, "sample.txt")
            with open(source_file, "wb") as file:
                file.write(b"archive-data")

            result = self._handler(source)._fh_action(
                source_file,
                self._task("copy", target, protocol="local", verify=True),
                os.path.join(target, "sample.txt"))

            self.assertTrue(result)
            with open(os.path.join(target, "sample.txt"), "rb") as file:
                self.assertEqual(file.read(), b"archive-data")

    def test_cut_keeps_source_when_remote_copy_fails(self):
        with tempfile.TemporaryDirectory() as source:
            source_file = os.path.join(source, "sample.txt")
            with open(source_file, "wb") as file:
                file.write(b"archive-data")

            transfer = Mock()
            transfer.copy.side_effect = RuntimeError("connection failed")
            task = self._task(
                "cut",
                "",
                protocol="SFTP",
                remotePath="/backup",
                verify=True,
                transfer=transfer,
            )

            result = self._handler(source)._fh_action(
                source_file, task, "/backup/sample.txt")

            self.assertFalse(result)
            self.assertTrue(os.path.isfile(source_file))

    def test_cut_keeps_source_when_local_verification_fails(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as target:
            source_file = os.path.join(source, "sample.txt")
            with open(source_file, "wb") as file:
                file.write(b"archive-data")
            handler = self._handler(source)

            with patch.object(handler,
                              "_verify_local_copy",
                              return_value=False):
                result = handler._fh_action(
                    source_file,
                    self._task("cut", target, protocol="local", verify=True),
                    os.path.join(target, "sample.txt"))

            self.assertFalse(result)
            self.assertTrue(os.path.isfile(source_file))

    def test_copy_and_cut_reject_target_matching_current_path(self):
        with tempfile.TemporaryDirectory() as source:
            source_file = os.path.join(source, "sample.txt")
            with open(source_file, "wb") as file:
                file.write(b"archive-data")

            target = os.path.join(source, "nested", "..")
            handler = FileHandler(source, ["nested"], _Context())
            for action in ("copy", "cut"):
                with self.subTest(action=action):
                    with self.assertRaisesRegex(
                            PermanentActionError,
                            "目标路径不能与当前路径相同"):
                        handler._perform_action(
                            source_file,
                            self._task(action, target, protocol="local"),
                            [],
                            "sample.txt",
                        )

                    self.assertTrue(os.path.isfile(source_file))
                    with open(source_file, "rb") as file:
                        self.assertEqual(file.read(), b"archive-data")

    def test_file_copies_run_concurrently(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as target:
            for index in range(6):
                with open(os.path.join(source, f"{index}.txt"), "w") as file:
                    file.write(str(index))

            handler = self._handler(source)
            lock = threading.Lock()
            active = 0
            max_active = 0

            def slow_copy(*_args):
                nonlocal active, max_active
                with lock:
                    active += 1
                    max_active = max(max_active, active)
                time.sleep(0.03)
                with lock:
                    active -= 1
                return True

            with patch.object(handler, "_fh_action", side_effect=slow_copy):
                copied, skipped, succeeded = handler.run(
                    [self._task("copy", target, protocol="local")], 0)

            self.assertTrue(succeeded)
            self.assertEqual((copied, skipped), (6, 0))
            self.assertGreater(max_active, 1)

    def test_time_threshold_skip_is_successful_but_not_fully_processed(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as target:
            with open(os.path.join(source, "sample.txt"), "w") as file:
                file.write("data")
            handler = self._handler(source)
            task = ("copy-task", "copy", 3600, [r".*"], target, {
                "protocol": "local"
            })

            _copied, skipped, succeeded = handler.run([task], 0)

            self.assertTrue(succeeded)
            self.assertEqual(skipped, 1)
            self.assertFalse(handler.all_processed)

    def test_action_error_is_unsuccessful_but_fully_processed(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as target:
            with open(os.path.join(source, "sample.txt"), "w") as file:
                file.write("data")
            handler = self._handler(source)

            with patch.object(handler, "_fh_action", return_value=False):
                _copied, skipped, succeeded = handler.run(
                    [self._task("copy", target, protocol="local")], 0)

            self.assertFalse(succeeded)
            self.assertEqual(skipped, 1)
            self.assertTrue(handler.all_processed)

    def test_sftp_requires_a_known_hosts_file(self):
        errors = paraCheck(
            MODULE,
            {
                "markDepth": 0,
                "task_lists": [{
                    "name": "remote",
                    "action": "copy",
                    "targetProtocol": "SFTP",
                    "remoteHost": "example.test",
                    "matchs": [],
                }],
            },
        )

        self.assertIn("task_lists[0].remoteKnownHosts",
                      [error.key for error in errors])

    def test_local_target_matching_current_path_is_invalid(self):
        with tempfile.TemporaryDirectory() as source:
            nested = os.path.join(source, "nested")
            os.mkdir(nested)
            target = os.path.join(nested, "..")
            errors = paraCheck(
                MODULE,
                {
                    "_current_path": source,
                    "markDepth": 0,
                    "task_lists": [{
                        "name": "copy",
                        "action": "copy",
                        "targetProtocol": "local",
                        "targetDir": target,
                        "matchs": [r".*"],
                    }],
                },
            )

        self.assertIn("task_lists[0].targetDir", [error.key for error in errors])

    def test_mark_depth_validation_uses_parsed_integer(self):
        task = {
            "name": "delete",
            "action": "delete",
            "matchs": [r".*"],
        }

        for value, expected_error in (
                (1, True),
                ("1", True),
                ("0", False),
                (None, False),
                ("invalid", True),
        ):
            with self.subTest(markDepth=value):
                errors = paraCheck(MODULE, {
                    "markDepth": value,
                    "task_lists": [task],
                })
                self.assertEqual(
                    "markDepth" in [error.key for error in errors],
                    expected_error,
                )

    def test_empty_task_name_is_reported(self):
        for bad_name in ("", "   "):
            errors = paraCheck(
                MODULE,
                {
                    "markDepth": 0,
                    "task_lists": [{
                        "name": bad_name,
                        "action": "delete",
                        "matchs": [r".*"],
                    }],
                },
            )
            self.assertIn("task_lists[0].name",
                          [error.key for error in errors])

    def test_disabled_task_name_is_skipped(self):
        for disabled_name in ("-", "-备份日志"):
            errors = paraCheck(
                MODULE,
                {
                    "markDepth": 0,
                    "task_lists": [{
                        "name": disabled_name,
                        "action": "delete",
                        "matchs": [r".*"],
                    }],
                },
            )
            self.assertNotIn("task_lists[0].name",
                             [error.key for error in errors])

    def test_valid_task_name_passes_name_check(self):
        errors = paraCheck(
            MODULE,
            {
                "markDepth": 0,
                "task_lists": [{
                    "name": "备份日志",
                    "action": "delete",
                    "matchs": [r".*"],
                }],
            },
        )
        self.assertNotIn("task_lists[0].name",
                         [error.key for error in errors])


if __name__ == "__main__":
    unittest.main()
