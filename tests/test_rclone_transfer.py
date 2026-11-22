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


if __name__ == "__main__":
    unittest.main()
