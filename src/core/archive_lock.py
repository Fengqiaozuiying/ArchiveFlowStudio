# src/core/archive_lock.py
"""归档目录的进程间锁文件生命周期。"""

import os
import psutil
from typing import Callable, Optional, TextIO


class ArchiveDirectoryLock:
    """通过锁文件阻止多个进程同时处理同一目录。"""

    def __init__(self, path: str, lock_content: Callable[[], str]):
        self._path = path
        self._lock_content = lock_content

    def acquire(self) -> Optional[TextIO]:
        """原子创建锁文件；清除确认已失效的旧锁后重试。"""
        if not self._is_usable_path():
            return None
        lock_content = f"PID={os.getpid()}\n{self._lock_content()}"
        for _ in range(3):
            try:
                fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR,
                             0o644)
            except FileExistsError:
                try:
                    with open(self._path, 'r', encoding='utf-8') as file:
                        first_line = file.readline().strip()
                    pid_str = (first_line.split('=', 1)[1]
                               if first_line.startswith('PID=') else None)
                    if pid_str is not None and pid_str.isdigit():
                        if psutil.pid_exists(int(pid_str)):
                            return None
                except OSError:
                    return None
                try:
                    os.remove(self._path)
                except FileNotFoundError:
                    continue
                except OSError:
                    return None
                continue
            except OSError:
                return None
            os.write(fd, lock_content.encode('utf-8'))
            os.lseek(fd, 0, os.SEEK_SET)
            return os.fdopen(fd, 'a+', encoding='utf-8')
        return None

    def _is_usable_path(self) -> bool:
        """锁文件必须是绝对路径且所在目录存在, 避免写到当前工作目录。"""
        if not self._path or not os.path.isabs(self._path):
            return False
        return os.path.isdir(os.path.dirname(self._path))

    def release(self, lock_file: Optional[TextIO]):
        try:
            if lock_file:
                lock_file.close()
        except Exception:
            pass
        try:
            if os.path.exists(self._path):
                os.remove(self._path)
        except Exception:
            pass
