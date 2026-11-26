import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.resources.Modules.Image_Compressor.image_compressor import (
    ImageCompress,
    convert_image,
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

    def test_failed_conversion_is_not_reported_as_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bmp_path = Path(temp_dir) / "sample.bmp"
            Image.new("RGB", (4, 4), (255, 0, 0)).save(
                bmp_path, format="BMP")
            compressor = ImageCompress(temp_dir, [], Mock())

            with patch(
                    "src.resources.Modules.Image_Compressor.image_compressor.convert_image",
                    return_value=-1):
                compressed, skipped, all_ok = compressor.run(
                    [("CompressBMP", "jpg", 0, [r".*"])], 0)

            self.assertEqual(compressed, 0)
            self.assertEqual(skipped, 1)
            self.assertFalse(all_ok)
            self.assertTrue(bmp_path.is_file())
            self.assertFalse(bmp_path.with_suffix(".jpg").exists())


if __name__ == "__main__":
    unittest.main()
