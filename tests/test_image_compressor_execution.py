import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.models.folder import ModuleStatusInfo
from src.resources.Modules.Image_Compressor.image_compressor import (
    ImageCompress,
    convert_image,
    convert_image_with_error,
    execute,
)
from PIL import Image


class ImageCompressorExecutionTests(unittest.TestCase):

    def test_bare_jpg_format_creates_jpeg_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")

            result = convert_image(str(bmp_path), "jpg")

            self.assertEqual(result, 0)
            self.assertTrue(bmp_path.with_suffix(".jpg").is_file())

    def test_conversion_failure_returns_exception_reason(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "invalid.bmp"
            bmp_path.write_bytes(b"not an image")

            result, reason = convert_image_with_error(str(bmp_path), "jpg")

            self.assertEqual(result, -3)
            self.assertIn("UnidentifiedImageError", reason)
            self.assertNotIn("未知原因", reason)

    def test_failed_conversion_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            compressor = ImageCompress(temp_dir, [], Mock())

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.convert_image_with_error",
                    return_value=(-1, "不支持的输出格式")):
                compressed, skipped, all_ok = compressor.run(
                    [("CompressBMP", "jpg", 0, [r".*"])], 0)

            self.assertEqual(compressed, 0)
            self.assertEqual(skipped, 1)
            self.assertFalse(all_ok)
            self.assertTrue(compressor.all_processed)
            self.assertTrue(bmp_path.is_file())
            self.assertFalse(bmp_path.with_suffix(".jpg").exists())
            self.assertIn("不支持的输出格式", compressor.error_message)

    def test_transient_conversion_failure_is_retried(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            compressor = ImageCompress(temp_dir, [], Mock())

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.convert_image_with_error",
                    side_effect=[(-3, "OSError: temporary read failure"),
                                 (-3, "OSError: temporary read failure"),
                                 (0, "")]) as convert, patch(
                                     "src.resources.Modules.Image_Compressor.image_compressor.time.sleep"
                                 ):
                compressed, skipped, all_ok = compressor.run(
                    [("CompressBMP", "jpg", 0, [r".*"])], 0)

            self.assertEqual(convert.call_count, 3)
            self.assertEqual(compressed, 1)
            self.assertEqual(skipped, 0)
            self.assertTrue(all_ok)

    def test_final_conversion_error_is_available_for_display(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            compressor = ImageCompress(temp_dir, [], Mock())

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.convert_image_with_error",
                    return_value=(-3, "OSError: device is not ready")), patch(
                        "src.resources.Modules.Image_Compressor.image_compressor.time.sleep"
                    ) as sleep:
                _compressed, _skipped, all_ok = compressor.run(
                    [("CompressBMP", "jpg", 0, [r".*"])], 0)

            self.assertFalse(all_ok)
            self.assertIn("OSError: device is not ready",
                          compressor.error_message)
            self.assertIn("重试 2 次仍失败", compressor.error_message)
            self.assertEqual(sleep.call_count, 2)

    def test_execute_passes_conversion_reason_to_folder_status(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            folder = Mock(orig_path=temp_dir, relative_path=[])
            context = Mock()
            context.mtr.side_effect = lambda key: {
                "Tasks_Start": "%d",
                "Done": "%d %s",
                "Skip": "%d",
                "Start": "start",
                "NotAllDone": "not all done",
            }.get(key, key)
            manager = Mock(module_context=context)
            manager._check_interrupted.return_value = False

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.convert_image_with_error",
                    return_value=(-3, "OSError: device is not ready")), patch(
                        "src.resources.Modules.Image_Compressor.image_compressor.time.sleep"
                    ):
                execute(
                    folder,
                    manager,
                    {
                        "time_threshold": 0,
                        "task_lists": [{
                            "name": "CompressBMP",
                            "format": "jpg",
                            "remaining": 0,
                            "matchs": [r".*"],
                        }],
                    },
                )

            status = folder.set_module_status.call_args.kwargs
            self.assertFalse(status["success"])
            self.assertIn("OSError: device is not ready",
                          status["error_message"])
            display_text = ModuleStatusInfo(
                module_name="Image_Compressor",
                status="failed",
                error_message=status["error_message"],
            ).display_text()
            self.assertIn("OSError: device is not ready", display_text)

    def test_time_threshold_skip_is_successful_but_not_fully_processed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            os.utime(bmp_path, (950, 950))
            context = Mock()
            compressor = ImageCompress(temp_dir, [], context)

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.time.time",
                    return_value=1000):
                _compressed, skipped, all_ok = compressor.run(
                    [("CompressBMP", "jpg", 60, [r".*"])], 0)

            self.assertEqual(skipped, 1)
            self.assertTrue(all_ok)
            self.assertFalse(compressor.all_processed)
            self.assertIn("已静置 50 秒", compressor.error_summary())
            self.assertIn("要求至少 60 秒", compressor.error_summary())
            self.assertIn("还需等待 10 秒", compressor.error_summary())
            context.log.assert_any_call(
                "压缩前置时间条件未满足：文件 sample.bmp，已静置 50 秒，"
                "要求至少 60 秒，还需等待 10 秒",
                level="warning",
            )


if __name__ == "__main__":
    unittest.main()
