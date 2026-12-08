import hashlib
import logging
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.core.core_Modules.file_archiver import (
    MODULE,
    MODULE_TRANSLATIONS,
    FileArchiver,
    _explain_exit_code,
    execute,
    paraCheck,
)
from src.core.module_context import ModuleContext
from src.core.control_event import ControlEvent


class FileArchiverVerifyTests(unittest.TestCase):
    """测试压缩后完整性检验与安全删除门禁功能。"""

    @staticmethod
    def _create_archiver(settings=None, delete=True, verify_archive=None, control=None):
        class DummyFolder:
            relative_path = ["subfolder"]
            orig_path = "C:/dummy/source/subfolder"
            directory = "C:/dummy/source"

        context = ModuleContext(logging.getLogger("test_file_archiver_verify"), backend="gui")
        with patch.object(FileArchiver, "_find_7zip", return_value="C:/dummy/7z.exe"):
            return FileArchiver(
                folder=DummyFolder(),
                zip_opts=["-t7z", "-mx5"],
                target_path="C:/dummy/target",
                ctx=context,
                settings=settings,
                delete=delete,
                control=control,
                verify_archive=verify_archive,
            )

    def test_setting_definition_and_paracheck(self):
        """测试 verify_archive 设置项存在且 paraCheck 校验正确。"""
        verify_setting = next(
            (s for s in MODULE.settings if s.key == "verify_archive"), None
        )
        self.assertIsNotNone(verify_setting)
        assert verify_setting is not None
        self.assertEqual(verify_setting.value_type, "boolean")
        self.assertTrue(verify_setting.default)

        # 合法布尔值
        self.assertEqual(paraCheck(MODULE, {"verify_archive": True}), [])
        self.assertEqual(paraCheck(MODULE, {"verify_archive": False}), [])
        self.assertEqual(paraCheck(MODULE, {"verify_archive": "true"}), [])
        self.assertEqual(paraCheck(MODULE, {"verify_archive": "false"}), [])
        self.assertEqual(paraCheck(MODULE, {"verify_archive": "1"}), [])
        self.assertEqual(paraCheck(MODULE, {"verify_archive": "0"}), [])

        # 非法布尔值
        errors = paraCheck(MODULE, {"verify_archive": "invalid_value"})
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].key, "verify_archive")

    def test_archiver_init_verify_archive_option(self):
        """测试 FileArchiver 初始化时对 verify_archive 的解析。"""
        # 默认开启
        archiver_default = self._create_archiver(settings={})
        self.assertTrue(archiver_default.verify_archive)

        # settings 关闭
        archiver_off = self._create_archiver(settings={"verify_archive": False})
        self.assertFalse(archiver_off.verify_archive)

        # settings 字符串关闭
        archiver_str_off = self._create_archiver(settings={"verify_archive": "false"})
        self.assertFalse(archiver_str_off.verify_archive)

        # 构造函数显式指定
        archiver_explicit = self._create_archiver(settings={"verify_archive": False}, verify_archive=True)
        self.assertTrue(archiver_explicit.verify_archive)

    def test_calculate_sha256(self):
        """测试 SHA-256 摘要计算及中断响应。"""
        archiver = self._create_archiver()
        with tempfile.NamedTemporaryFile(delete=False) as tf:
            tf.write(b"ArchiveFlowStudio Data Integrity Test Content")
            temp_path = tf.name

        try:
            expected = hashlib.sha256(b"ArchiveFlowStudio Data Integrity Test Content").hexdigest()
            digest = archiver.calculate_sha256(temp_path)
            self.assertEqual(digest, expected)

            # 文件不存在返回 None
            self.assertIsNone(archiver.calculate_sha256("C:/non_existent_file_12345.7z"))

            # 中断时返回 None
            archiver.interrupted = True
            self.assertIsNone(archiver.calculate_sha256(temp_path))
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)

    def test_extract_password_opt(self):
        """测试从 settings 或 zip_opts 提取密码参数。"""
        # 从 settings 读取
        archiver1 = self._create_archiver(settings={"password": "SecretPassword123"})
        self.assertEqual(archiver1._extract_password_opt(), "-pSecretPassword123")

        # 从 zip_opts 读取
        archiver2 = self._create_archiver(settings={})
        archiver2.zip_opts = ["-t7z", "-mx5", "-pOptsPassword"]
        self.assertEqual(archiver2._extract_password_opt(), "-pOptsPassword")

        # 无密码
        archiver3 = self._create_archiver(settings={})
        archiver3.zip_opts = ["-t7z", "-mx5"]
        self.assertIsNone(archiver3._extract_password_opt())

    def test_verify_archive_integrity_success(self):
        """测试 7z t 返回 0 且包含 'Everything is Ok' 时校验成功。"""
        archiver = self._create_archiver()

        fake_output = [
            "7-Zip 26.04 (x64) : Copyright (c) 1999-2026 Igor Pavlov\n",
            "Scanning the drive for archives:\n",
            "1 file, 100 bytes\n",
            "Testing archive: test.7z\n",
            "Everything is Ok\n",
            "Size: 100\n",
        ]

        class FakeProc:
            def __init__(self):
                self.stdout = iter(fake_output)
                self.returncode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def wait(self, timeout=None):
                return 0

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            arc_path = tf.name

        try:
            with patch("src.core.core_Modules.file_archiver.subprocess.Popen", return_value=FakeProc()), \
                 patch.object(os.path, "isfile", return_value=True):
                is_valid, msg = archiver.verify_archive_integrity(arc_path)

            self.assertTrue(is_valid)
            self.assertEqual(msg, "Everything is Ok")
        finally:
            if os.path.exists(arc_path):
                os.remove(arc_path)

    def test_verify_archive_integrity_crc_error(self):
        """测试 7z t 检测到 CRC Failed 报错时判定校验失败。"""
        archiver = self._create_archiver()

        fake_output = [
            "7-Zip 26.04 (x64)\n",
            "Testing archive: test.7z\n",
            "ERROR: CRC Failed : file.dat\n",
            "Sub items Errors: 1\n",
        ]

        class FakeProc:
            def __init__(self):
                self.stdout = iter(fake_output)
                self.returncode = 2

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def wait(self, timeout=None):
                return 2

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            arc_path = tf.name

        try:
            with patch("src.core.core_Modules.file_archiver.subprocess.Popen", return_value=FakeProc()), \
                 patch.object(os.path, "isfile", return_value=True):
                is_valid, msg = archiver.verify_archive_integrity(arc_path)

            self.assertFalse(is_valid)
            self.assertIn("退出码", msg)
        finally:
            if os.path.exists(arc_path):
                os.remove(arc_path)

    def test_verify_archive_integrity_missing_everything_ok(self):
        """测试 7z t 虽退出码为 0 但缺少 'Everything is Ok' 时的安全兜底。"""
        archiver = self._create_archiver()

        fake_output = [
            "7-Zip 26.04 (x64)\n",
            "Testing archive: test.7z\n",
            "Abnormal truncated output\n",
        ]

        class FakeProc:
            def __init__(self):
                self.stdout = iter(fake_output)
                self.returncode = 0

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def wait(self, timeout=None):
                return 0

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            arc_path = tf.name

        try:
            with patch("src.core.core_Modules.file_archiver.subprocess.Popen", return_value=FakeProc()), \
                 patch.object(os.path, "isfile", return_value=True):
                is_valid, msg = archiver.verify_archive_integrity(arc_path)

            self.assertFalse(is_valid)
            self.assertIn("未返回 'Everything is Ok' 标识", msg)
        finally:
            if os.path.exists(arc_path):
                os.remove(arc_path)

    def test_verify_archive_integrity_interrupted_by_control(self):
        """测试校验过程中响应 stop_requested 信号并终止子进程。"""
        control = ControlEvent()
        control.request_stop()

        terminate_called = False

        class FakeProc:
            def __init__(self):
                self.stdout = iter(["Testing archive...\n"])
                self.returncode = None

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def terminate(self):
                nonlocal terminate_called
                terminate_called = True

            def wait(self, timeout=None):
                return -1

        archiver = self._create_archiver(control=control)

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            arc_path = tf.name

        try:
            with patch("src.core.core_Modules.file_archiver.subprocess.Popen", return_value=FakeProc()), \
                 patch.object(os.path, "isfile", return_value=True):
                is_valid, msg = archiver.verify_archive_integrity(arc_path)

            self.assertFalse(is_valid)
            self.assertEqual(msg, "interrupted")
            self.assertTrue(terminate_called)
            self.assertTrue(archiver.interrupted)
        finally:
            if os.path.exists(arc_path):
                os.remove(arc_path)

    def test_safety_deletion_gate_blocks_deletion_on_verify_fail(self):
        """严格测试安全删除门禁：压缩包损坏时，绝对禁止删除源文件，且将源文件夹完整恢复。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source_data"
            src_dir.mkdir()
            (src_dir / "important_file.txt").write_text("Crucial business data", encoding="utf-8")
            (src_dir / "sub").mkdir()
            (src_dir / "sub" / "data.bin").write_bytes(b"\x01\x02\x03\x04")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            dummy_7z = Path(temp_dir) / "fake_7z.exe"
            dummy_7z.write_text("dummy")

            class DummyFolder:
                relative_path = ["source_data"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("test_verify_fail"), backend="gui")
            logs = []
            context.log = lambda msg, level="info": logs.append((level, msg))

            with patch.object(FileArchiver, "_find_7zip", return_value=str(dummy_7z)):
                archiver = FileArchiver(
                    folder=DummyFolder(),
                    zip_opts=["-t7z"],
                    target_path=str(target_dir),
                    ctx=context,
                    settings={"verify_archive": True},
                    delete=True,
                )

            # 模拟 7z 压缩返回成功 (0)，但校验失败
            with patch.object(archiver, "_zip_core", return_value=0), \
                 patch.object(archiver, "verify_archive_integrity", return_value=(False, "CRC Failed in data.bin")):
                result = archiver.run()

            # 门禁生效：返回 -85 校验失败
            self.assertEqual(result, -85)

            # 验证源文件必须完好无损地存在！绝对没有被删除！
            self.assertTrue(src_dir.exists(), "源文件夹必须保留！")
            self.assertEqual(
                (src_dir / "important_file.txt").read_text(encoding="utf-8"),
                "Crucial business data"
            )
            self.assertEqual(
                (src_dir / "sub" / "data.bin").read_bytes(),
                b"\x01\x02\x03\x04"
            )

            # 验证错误日志记录了拦截删除报警
            has_alarm = any("已拦截删除源文件操作并报警" in msg for _, msg in logs)
            self.assertTrue(has_alarm, f"必须包含拦截删除报警日志: {logs}")

    def test_safety_deletion_gate_allows_deletion_on_verify_pass(self):
        """测试校验完全通过时，允许执行删除源文件逻辑并生成 SHA-256。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source_data"
            src_dir.mkdir()
            (src_dir / "file.txt").write_text("Hello", encoding="utf-8")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            dummy_7z = Path(temp_dir) / "fake_7z.exe"
            dummy_7z.write_text("dummy")

            class DummyFolder:
                relative_path = ["source_data"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("test_verify_pass"), backend="gui")
            logs = []
            context.log = lambda msg, level="info": logs.append((level, msg))

            with patch.object(FileArchiver, "_find_7zip", return_value=str(dummy_7z)):
                archiver = FileArchiver(
                    folder=DummyFolder(),
                    zip_opts=["-t7z"],
                    target_path=str(target_dir),
                    ctx=context,
                    settings={"verify_archive": True},
                    delete=True,
                )

            # 预先创建伪压缩包
            archiver.create_zip_name()
            Path(archiver.new_path_name_type).write_bytes(b"dummy archive content")

            with patch.object(archiver, "_zip_core", return_value=0), \
                 patch.object(archiver, "verify_archive_integrity", return_value=(True, "Everything is Ok")):
                result = archiver.run()

            self.assertEqual(result, 0)
            # 源文件夹应被正常清理
            self.assertFalse(src_dir.exists(), "校验通过后源文件夹应被删除")
            # SHA-256 被计算并记录
            self.assertIsNotNone(archiver.archive_sha256)
            self.assertEqual(
                archiver.archive_sha256,
                hashlib.sha256(b"dummy archive content").hexdigest()
            )
            has_pass_log = any("压缩包完整性校验通过" in msg for _, msg in logs)
            self.assertTrue(has_pass_log)

    def test_execute_handles_verify_fail_status(self):
        """测试 execute 函数在校验失败 (-85) 时正确更新 folder 状态并报警。"""
        context = Mock()
        context.mtr.side_effect = lambda key: MODULE_TRANSLATIONS.get(key, key)
        folder = SimpleNamespace(
            m_time=100.0,
            orig_path="C:/logs/folder",
            relative_path=["folder"],
            directory="C:/logs",
            set_module_status=Mock(),
        )
        manager = SimpleNamespace(
            module_context=context,
            control=None,
            report_module_progress=None,
            _check_interrupted=lambda: False,
            _flush_locker=Mock(),
        )

        with patch("src.core.core_Modules.file_archiver.time.time", return_value=1000.0), \
             patch.object(FileArchiver, "run", return_value=-85):
            execute(folder, manager, {"time_threshold": 0, "verify_archive": True})

        status = folder.set_module_status.call_args
        self.assertFalse(status.kwargs["success"])
        self.assertIn("压缩包损坏，已拦截删除源文件操作并报警", status.kwargs["error_message"])

    def test_explain_exit_code_for_verify_fail(self):
        """测试 _explain_exit_code 对 -85 内部错误码的说明。"""
        desc = _explain_exit_code(-85)
        self.assertIn("完整性校验失败", desc)
        self.assertIn("-85", desc)

    def test_verify_archive_disabled_skips_verification(self):
        """测试当 verify_archive 为 False 时，跳过完整性校验直接进行删除。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source_data"
            src_dir.mkdir()
            (src_dir / "file.txt").write_text("Hello", encoding="utf-8")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            dummy_7z = Path(temp_dir) / "fake_7z.exe"
            dummy_7z.write_text("dummy")

            class DummyFolder:
                relative_path = ["source_data"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("test_verify_disabled"), backend="gui")

            with patch.object(FileArchiver, "_find_7zip", return_value=str(dummy_7z)):
                archiver = FileArchiver(
                    folder=DummyFolder(),
                    zip_opts=["-t7z"],
                    target_path=str(target_dir),
                    ctx=context,
                    settings={"verify_archive": False},
                    delete=True,
                )

            archiver.create_zip_name()
            Path(archiver.new_path_name_type).write_bytes(b"dummy")

            with patch.object(archiver, "_zip_core", return_value=0), \
                 patch.object(archiver, "verify_archive_integrity") as mock_verify:
                result = archiver.run()

            self.assertEqual(result, 0)
            mock_verify.assert_not_called()
            self.assertFalse(src_dir.exists())

    def test_safety_deletion_gate_branch_a_marker_corrupted(self):
        """测试 Branch A（有待删除标志重试时），若压缩包损坏，依然严禁删除源文件。"""
        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source_data"
            src_dir.mkdir()
            (src_dir / "file.txt").write_text("Original content", encoding="utf-8")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            dummy_7z = Path(temp_dir) / "fake_7z.exe"
            dummy_7z.write_text("dummy")

            class DummyFolder:
                relative_path = ["source_data"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("test_branch_a_gate"), backend="gui")

            with patch.object(FileArchiver, "_find_7zip", return_value=str(dummy_7z)):
                archiver = FileArchiver(
                    folder=DummyFolder(),
                    zip_opts=["-t7z"],
                    target_path=str(target_dir),
                    ctx=context,
                    settings={"verify_archive": True},
                    delete=True,
                )

            archiver.create_zip_name()
            # 建立伪压缩包与删除标记
            arc_path = Path(archiver.new_path_name_type)
            arc_path.write_bytes(b"corrupt archive")
            archiver._write_delete_marker(str(src_dir))

            # 模拟校验失败
            with patch.object(archiver, "verify_archive_integrity", return_value=(False, "CRC Failed")):
                result = archiver.run()

            self.assertEqual(result, -85)
            # 源文件夹绝对不能被删除
            self.assertTrue(src_dir.exists())
            self.assertEqual((src_dir / "file.txt").read_text(encoding="utf-8"), "Original content")


class RealBundled7ZipIntegrationTests(unittest.TestCase):
    """使用自带 7-Zip 26.04 运行真实压缩与完整性校验。"""

    def test_real_7zip_verify_and_tamper_detection(self):
        exe = FileArchiver._bundled_7zip_26_04_path()
        if not exe or not os.path.isfile(exe):
            self.skipTest("未找到自带 7-Zip 26.04")

        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source"
            src_dir.mkdir()
            for i in range(5):
                (src_dir / f"test_{i}.txt").write_text(f"Real data content {i} * 100\n" * 100, encoding="utf-8")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            class DummyFolder:
                relative_path = ["source"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("real_test"), backend="gui")
            archiver = FileArchiver(
                folder=DummyFolder(),
                zip_opts=["-t7z", "-mx1"],
                target_path=str(target_dir),
                ctx=context,
                settings={"verify_archive": True},
                delete=False,
            )

            # 真实运行 run() 压缩
            res = archiver.run()
            self.assertEqual(res, 0)
            self.assertTrue(os.path.isfile(archiver.new_path_name_type))
            self.assertIsNotNone(archiver.archive_sha256)

            # 对正常生成的压缩包执行真实 verify_archive_integrity
            is_valid, msg = archiver.verify_archive_integrity(archiver.new_path_name_type)
            self.assertTrue(is_valid)
            self.assertEqual(msg, "Everything is Ok")

            # 故意损坏压缩包：覆写中间字节模拟数据损毁
            with open(archiver.new_path_name_type, "r+b") as f:
                f.seek(20)
                f.write(b"\x00" * 30)

            # 损坏后再次校验：必须失败！
            is_valid_tampered, fail_msg = archiver.verify_archive_integrity(archiver.new_path_name_type)
            self.assertFalse(is_valid_tampered, "损坏的压缩包必须无法通过校验！")
            self.assertTrue(
                "退出码" in fail_msg or "错误" in fail_msg or "error" in fail_msg.lower()
            )

    def test_real_7zip_password_archive_verify(self):
        """使用自带 7-Zip 测试带密码压缩包的真实校验与密码错误阻断。"""
        exe = FileArchiver._bundled_7zip_26_04_path()
        if not exe or not os.path.isfile(exe):
            self.skipTest("未找到自带 7-Zip 26.04")

        with tempfile.TemporaryDirectory() as temp_dir:
            src_dir = Path(temp_dir) / "source"
            src_dir.mkdir()
            (src_dir / "confidential.txt").write_text("Top secret content 12345", encoding="utf-8")

            target_dir = Path(temp_dir) / "archives"
            target_dir.mkdir()

            class DummyFolder:
                relative_path = ["source"]
                orig_path = str(src_dir)
                directory = temp_dir

            context = ModuleContext(logging.getLogger("real_pwd_test"), backend="gui")
            archiver = FileArchiver(
                folder=DummyFolder(),
                zip_opts=["-t7z", "-mx1"],
                target_path=str(target_dir),
                ctx=context,
                settings={"verify_archive": True, "password": "SuperSecretPassword!"},
                delete=False,
            )

            # 执行带密码压缩
            res = archiver.run()
            self.assertEqual(res, 0)
            self.assertTrue(os.path.isfile(archiver.new_path_name_type))

            # 用正确密码校验 -> PASS
            is_valid, msg = archiver.verify_archive_integrity(archiver.new_path_name_type)
            self.assertTrue(is_valid)
            self.assertEqual(msg, "Everything is Ok")

            # 用错误密码校验 -> FAIL
            archiver.settings["password"] = "WrongPassword"
            is_valid_wrong, fail_msg = archiver.verify_archive_integrity(archiver.new_path_name_type)
            self.assertFalse(is_valid_wrong)
            self.assertTrue("退出码" in fail_msg or "错误" in fail_msg or "error" in fail_msg.lower())


if __name__ == "__main__":
    unittest.main()
