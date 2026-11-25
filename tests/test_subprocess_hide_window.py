"""回归测试: 外部子进程在 Windows 打包 GUI 下隐藏控制台窗口。"""

import os
import subprocess
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.subprocess_utils import (  # noqa: E402
    hidden_creationflags,
    hidden_process_kwargs,
    hidden_startupinfo,
)

IS_WIN = sys.platform == "win32"

_CALL_SITES = {
    "src/core/core_Modules/file_archiver.py": 2,
    "src/core/core_Modules/rclone_transfer.py": 2,
    "src/gui/sticky/perf_monitor.py": 2,
}


class HiddenProcessKwargsTests(unittest.TestCase):

    def test_kwargs_keys(self):
        kwargs = hidden_process_kwargs()
        self.assertEqual(set(kwargs), {"startupinfo", "creationflags"})

    def test_win32_hides_window(self):
        if not IS_WIN:
            self.skipTest("仅 Windows 校验 STARTUPINFO")
        info = hidden_startupinfo()
        self.assertIsNotNone(info)
        self.assertEqual(info.wShowWindow, subprocess.SW_HIDE)
        self.assertTrue(info.dwFlags & subprocess.STARTF_USESHOWWINDOW)
        self.assertEqual(hidden_creationflags(),
                         subprocess.CREATE_NO_WINDOW)

    def test_non_win32_plain(self):
        if IS_WIN:
            self.skipTest("仅非 Windows 校验空参数")
        self.assertIsNone(hidden_startupinfo())
        self.assertEqual(hidden_creationflags(), 0)

    def test_kwargs_splatable(self):
        # 参数必须能直接展开到 run/Popen 而不抛 TypeError
        kwargs = hidden_process_kwargs()
        self.assertIn("startupinfo", kwargs)
        self.assertIn("creationflags", kwargs)


class CallSiteWiringTests(unittest.TestCase):

    def test_each_subprocess_site_uses_hidden_kwargs(self):
        for rel_path, expected in _CALL_SITES.items():
            source = (PROJECT_ROOT / rel_path).read_text(encoding="utf-8")
            count = source.count("**hidden_process_kwargs()")
            self.assertGreaterEqual(
                count, expected,
                f"{rel_path} 子进程调用未全部接入隐藏窗口参数: {count}/{expected}")

    def test_no_raw_create_no_window_literal_left(self):
        for rel_path in _CALL_SITES:
            source = (PROJECT_ROOT / rel_path).read_text(encoding="utf-8")
            self.assertNotIn("0x08000000", source,
                             f"{rel_path} 仍残留裸 CREATE_NO_WINDOW 字面量")


if __name__ == "__main__":
    unittest.main()
