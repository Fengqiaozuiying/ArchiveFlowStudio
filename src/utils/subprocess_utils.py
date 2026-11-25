"""跨平台子进程启动辅助。

PyInstaller 打包成无控制台（windowed/noconsole）GUI 后，直接派生
7z/rclone/powershell/wmic 等控制台子进程时，系统会为其单独分配一个
黑色 cmd 窗口。这里统一返回隐藏窗口所需的 ``startupinfo`` 与
``creationflags``，所有外部进程调用都应通过 :func:`hidden_process_kwargs`
注入，避免窗口闪烁。
"""

import subprocess
import sys

_IS_WIN = sys.platform == "win32"

# CREATE_NO_WINDOW: 子进程不创建控制台窗口（Win32）。
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def hidden_startupinfo():
    """返回隐藏子进程窗口的 STARTUPINFO；非 Windows 返回 None。"""
    if not _IS_WIN:
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = subprocess.SW_HIDE
    return info


def hidden_creationflags() -> int:
    """返回隐藏控制台窗口的进程创建标志；非 Windows 返回 0。"""
    return _CREATE_NO_WINDOW if _IS_WIN else 0


def hidden_process_kwargs() -> dict:
    """可直接展开到 ``subprocess.Popen/run`` 调用中的隐藏窗口参数。

    Example::

        subprocess.run(cmd, **hidden_process_kwargs(), capture_output=True)
    """
    return {
        "startupinfo": hidden_startupinfo(),
        "creationflags": hidden_creationflags(),
    }
