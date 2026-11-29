"""Transfer files with the bundled rclone executable."""

import configparser
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections import deque
from pathlib import Path
from typing import Callable, List, Optional

from ...utils.path_utils import get_resources_dir
from ...utils.subprocess_utils import hidden_process_kwargs

_PROTOCOLS = {
    "SFTP": ("sftp", 22),
    "FTP": ("ftp", 21),
    "FTPS": ("ftp", 21),
}

# rclone 日志行前缀: "2026/11/25 18:41:59 INFO  : body"
_RE_RCLONE_PREFIX = re.compile(
    r"^\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2}\s+\w+\s*:\s?")
# --stats-one-line 统计行: "3.125 MiB / 10 MiB, 31%, 0 B/s, ETA - (xfr#10/40)"
_RE_STATS = re.compile(r"[\d.]+\s*\S+\s*/\s*[\d.]+\s*\S+\s*,\s*(?P<pct>\d+)%")
# 单文件成功提示，属于噪音，不计入失败详情
_RE_SUCCESS_LINE = re.compile(
    r":\s*(?:Copied|Modified|Hashes equal|Waiting for deletes|"
    r"Removed|Deleted|Transferred|Queued)\b")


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
        names = ("rclone.exe", "rclone") if os.name == "nt" else ("rclone",
                                                                  "rclone.exe")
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
                        "rclone could not prepare the remote password: " +
                        obscure.stderr.strip())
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

    def copy(
        self,
        source: str,
        destination: str,
        is_directory: bool,
        verify: bool = True,
        progress_callback: Optional[Callable[[float, str],
                                             None]] = None) -> None:
        executable = self.executable_path()
        config_path = self._ensure_config(executable)

        if self.protocol == "本地":
            remote_destination = destination
        else:
            remote_destination = f"destination:{destination}"

        streaming = progress_callback is not None
        command = [str(executable)]
        if config_path is not None:
            command.extend(("--config", str(config_path)))
        command.extend((
            "--log-level",
            "INFO" if streaming else "ERROR",
            "--retries",
            "3",
            "--low-level-retries",
            "10",
            "--transfers",
            "4",
            "--checkers",
            "8",
        ))
        if streaming:
            # 统计信息只在 INFO 级别输出；1s 一行，单行格式便于解析
            command.extend(("--stats", "1s", "--stats-one-line"))
        command.extend((
            "copy" if is_directory else "copyto",
            source,
            remote_destination,
        ))
        if is_directory:
            command.append("--create-empty-src-dirs")
        if verify:
            command.append("--checksum")

        if streaming:
            self._copy_streaming(command, progress_callback)
            return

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
            raise RuntimeError(f"rclone exited with code {result.returncode}" +
                               (f": {details[-3000:]}" if details else ""))

    def _copy_streaming(
            self, command: List[str],
            progress_callback: Callable[[float, str], None]) -> None:
        """逐行读取 rclone 输出，解析统计行并回调实时进度。"""
        error_lines: "deque[str]" = deque(maxlen=200)
        with subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                **hidden_process_kwargs(),
        ) as proc:
            if proc.stdout is None:
                return
            for raw in proc.stdout:
                line = raw.rstrip()
                if not line.strip():
                    continue
                body = _RE_RCLONE_PREFIX.sub("", line).strip()
                stats = _RE_STATS.search(body)
                if stats:
                    pct = float(stats.group("pct"))
                    try:
                        progress_callback(pct, body)
                    except Exception:
                        # 进度回调异常不能中断拷贝主流程
                        pass
                    continue
                if _RE_SUCCESS_LINE.search(body):
                    continue
                error_lines.append(body)
            proc.wait()

        if proc.returncode != 0:
            details = "\n".join(error_lines).strip()
            if self.password and details:
                details = details.replace(self.password, "<redacted>")
            raise RuntimeError(f"rclone exited with code {proc.returncode}" +
                               (f": {details[-3000:]}" if details else ""))

    def close(self) -> None:
        if self._config_path is None:
            return
        temp_dir = self._config_path.parent
        self._config_path = None
        shutil.rmtree(temp_dir)
