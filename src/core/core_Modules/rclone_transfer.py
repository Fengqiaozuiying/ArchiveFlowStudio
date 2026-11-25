"""Transfer files with the bundled rclone executable."""

import configparser
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Optional

from ...utils.path_utils import get_resources_dir
from ...utils.subprocess_utils import hidden_process_kwargs


_PROTOCOLS = {
    "SFTP": ("sftp", 22),
    "FTP": ("ftp", 21),
    "FTPS": ("ftp", 21),
}


class RcloneTransfer:
    """Run rclone copy/copyto with an optional temporary remote config."""

    def __init__(self,
                 protocol: str,
                 host: str = "",
                 port: int = 0,
                 user: str = "",
                 password: str = "",
                 known_hosts_file: str = ""):
        protocol_names = {
            "本地": "本地",
            "local": "本地",
            "SFTP": "SFTP",
            "sftp": "SFTP",
            "FTP": "FTP",
            "ftp": "FTP",
            "FTPS": "FTPS",
            "ftps": "FTPS",
        }
        try:
            self.protocol = protocol_names[protocol]
        except KeyError as exc:
            raise ValueError(
                f"Unsupported transfer protocol: {protocol}") from exc
        self.host = host
        self.port = int(port or 0)
        self.user = user
        self.password = password
        self.known_hosts_file = str(
            Path(known_hosts_file).expanduser()) if known_hosts_file else ""
        if self.port < 0 or self.port > 65535:
            raise ValueError("Remote port must be between 0 and 65535")
        if self.protocol != "本地":
            if not self.host.strip():
                raise ValueError("Remote host cannot be empty")
            for value in (self.host, self.user, self.password,
                          self.known_hosts_file):
                if "\n" in value or "\r" in value:
                    raise ValueError("Remote settings cannot contain newlines")
        if self.protocol == "SFTP" and not Path(
                self.known_hosts_file).is_file():
            raise ValueError(
                "SFTP requires a valid known_hosts file for host verification")
        self._config_path: Optional[Path] = None
        self._config_lock = threading.Lock()

    @staticmethod
    def executable_path() -> Path:
        resources = get_resources_dir()
        names = ("rclone.exe", "rclone") if os.name == "nt" else (
            "rclone", "rclone.exe")
        for name in names:
            path = resources / "bin" / "rclone" / name
            if path.is_file():
                return path
        executable = shutil.which("rclone")
        if executable:
            return Path(executable)
        raise FileNotFoundError(
            "rclone executable was not found in resources/bin/rclone or PATH")

    def _ensure_config(self, executable: Path) -> Optional[Path]:
        if self.protocol == "本地":
            return None

        with self._config_lock:
            if self._config_path is not None:
                return self._config_path

            backend, default_port = _PROTOCOLS[self.protocol]
            config = configparser.RawConfigParser()
            config.optionxform = str
            config["destination"] = {
                "type": backend,
                "host": self.host,
                "user": self.user,
                "port": str(self.port or default_port),
            }
            if self.password:
                obscure = subprocess.run(
                    [str(executable), "obscure", "-"],
                    input=self.password + "\n",
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    check=False,
                    **hidden_process_kwargs(),
                )
                if obscure.returncode != 0:
                    raise RuntimeError(
                        "rclone could not prepare the remote password: "
                        + obscure.stderr.strip())
                config["destination"]["pass"] = obscure.stdout.strip()
            if self.protocol == "SFTP":
                config["destination"][
                    "known_hosts_file"] = self.known_hosts_file
            if self.protocol == "FTPS":
                config["destination"]["explicit_tls"] = "true"

            temp_dir = Path(tempfile.mkdtemp(prefix="file-handler-rclone-"))
            path = temp_dir / "rclone.conf"
            try:
                with path.open("w", encoding="utf-8", newline="\n") as file:
                    config.write(file)
            except OSError:
                shutil.rmtree(temp_dir, ignore_errors=True)
                raise
            self._config_path = path
            return path

    def copy(self,
             source: str,
             destination: str,
             is_directory: bool,
             verify: bool = True) -> None:
        executable = self.executable_path()
        config_path = self._ensure_config(executable)

        if self.protocol == "本地":
            remote_destination = destination
        else:
            remote_destination = f"destination:{destination}"

        command = [str(executable)]
        if config_path is not None:
            command.extend(("--config", str(config_path)))
        command.extend((
            "--log-level",
            "ERROR",
            "--retries",
            "3",
            "--low-level-retries",
            "10",
            "--transfers",
            "4",
            "--checkers",
            "8",
            "copy" if is_directory else "copyto",
            source,
            remote_destination,
        ))
        if is_directory:
            command.append("--create-empty-src-dirs")
        if verify:
            command.append("--checksum")

        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            **hidden_process_kwargs(),
        )
        if result.returncode != 0:
            details = result.stdout.strip()
            if self.password and details:
                details = details.replace(self.password, "<redacted>")
            raise RuntimeError(
                f"rclone exited with code {result.returncode}"
                + (f": {details[-3000:]}" if details else ""))

    def close(self) -> None:
        if self._config_path is None:
            return
        temp_dir = self._config_path.parent
        self._config_path = None
        shutil.rmtree(temp_dir)
