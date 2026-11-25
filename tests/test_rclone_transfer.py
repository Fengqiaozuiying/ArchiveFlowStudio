import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.core.core_Modules.rclone_transfer import RcloneTransfer


class RcloneTransferTests(unittest.TestCase):

    def test_remote_copy_uses_obscured_password_and_checksum(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir) / "rclone.exe"
            executable.touch()
            calls = []

            def run(command, **kwargs):
                calls.append((command, kwargs))
                if command[1:3] == ["obscure", "-"]:
                    self.assertEqual(kwargs["input"], "test-password\n")
                    return SimpleNamespace(returncode=0, stdout="encoded\n",
                                           stderr="")
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            transfer = RcloneTransfer(
                "FTPS",
                host="example.test",
                user="test-user",
                password="test-password",
            )
            with patch.object(RcloneTransfer, "executable_path",
                              return_value=executable), \
                    patch("src.core.core_Modules.rclone_transfer.subprocess.run",
                          side_effect=run):
                transfer.copy("C:\\source\\file.txt", "/target/file.txt",
                              False, True)

            config_arg = calls[1][0][
                calls[1][0].index("--config") + 1]
            config_path = Path(config_arg)
            config_text = config_path.read_text(encoding="utf-8")
            self.assertIn("explicit_tls = true", config_text)
            self.assertIn("pass = encoded", config_text)
            self.assertNotIn("test-password", config_text)
            self.assertIn("destination:/target/file.txt", calls[1][0])
            self.assertIn("--checksum", calls[1][0])

            transfer.close()
            self.assertFalse(config_path.exists())

    def test_local_copy_omits_remote_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir) / "rclone.exe"
            executable.touch()
            with patch.object(RcloneTransfer, "executable_path",
                              return_value=executable), \
                    patch("src.core.core_Modules.rclone_transfer.subprocess.run",
                          return_value=SimpleNamespace(
                              returncode=0, stdout="", stderr="")) as run:
                RcloneTransfer("local").copy(
                    "C:\\source\\file.txt",
                    "D:\\target\\file.txt",
                    False,
                    False,
                )

            command = run.call_args.args[0]
            self.assertIn("copyto", command)
            self.assertNotIn("--config", command)
            self.assertNotIn("--checksum", command)


class _FakeProc:
    def __init__(self, lines, returncode=0):
        self._lines = lines
        self.returncode = returncode
        self.stdout = iter(lines)

    def wait(self):
        return self.returncode

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class RcloneStreamingTests(unittest.TestCase):

    def test_streaming_reports_percent_from_stats_lines(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir) / "rclone.exe"
            executable.touch()
            lines = [
                "2026/11/25 18:41:59 INFO  : file_1.bin: Copied (new)\n",
                "2026/11/25 18:41:59 INFO  :     3.125 MiB / 10 MiB, 31%, "
                "0 B/s, ETA - (xfr#10/40)\n",
                "2026/11/25 18:42:00 INFO  :     6.156 MiB / 10 MiB, 62%, "
                "3.124 MiB/s, ETA 1s (xfr#23/40)\n",
                "2026/11/25 18:42:02 INFO  :        10 MiB / 10 MiB, 100%, "
                "3.052 MiB/s, ETA 0s\n",
            ]
            progress = []

            def reporter(pct, detail):
                progress.append((pct, detail))

            with patch.object(RcloneTransfer, "executable_path",
                              return_value=executable), \
                    patch(
                        "src.core.core_Modules.rclone_transfer.subprocess.Popen",
                        return_value=_FakeProc(lines)) as popen:
                RcloneTransfer("local").copy(
                    "C:\\source", "D:\\target", True, False,
                    progress_callback=reporter)

            command = popen.call_args.args[0]
            self.assertIn("--stats-one-line", command)
            self.assertIn("--stats", command)
            self.assertIn("INFO", command[command.index("--log-level") + 1])

            self.assertEqual([p for p, _ in progress], [31.0, 62.0, 100.0])
            self.assertIn("xfr#10/40", progress[0][1])
            self.assertNotIn("Copied (new)", progress[0][1])

    def test_streaming_failure_keeps_only_error_lines_and_redacts_password(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable = Path(temp_dir) / "rclone.exe"
            executable.touch()
            lines = [
                "2026/11/25 18:41:59 INFO  : file_1.bin: Copied (new)\n",
                "2026/11/25 18:42:00 ERROR : file_2.bin: "
                "Remote host said: 500 failure\n",
            ]

            def reporter(pct, detail):
                pass

            transfer = RcloneTransfer(
                "FTPS", host="example.test", user="u",
                password="secret-password")
            with patch.object(RcloneTransfer, "executable_path",
                              return_value=executable), \
                    patch(
                        "src.core.core_Modules.rclone_transfer.subprocess.run",
                        return_value=SimpleNamespace(
                            returncode=0, stdout="", stderr="")), \
                    patch(
                        "src.core.core_Modules.rclone_transfer.subprocess.Popen",
                        return_value=_FakeProc(lines, returncode=3)):
                with self.assertRaises(RuntimeError) as ctx:
                    transfer.copy("/src", "/dst", False, True,
                                  progress_callback=reporter)

            message = str(ctx.exception)
            self.assertIn("500 failure", message)
            self.assertNotIn("Copied (new)", message)
            self.assertNotIn("secret-password", message)
            transfer.close()


if __name__ == "__main__":
    unittest.main()
