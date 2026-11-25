import unittest

from src.resources.Modules.Image_Compressor.image_compressor import (
    MODULE,
    paraCheck,
)


class ImageCompressorParaCheckTests(unittest.TestCase):

    def _errors(self, name):
        return paraCheck(
            MODULE,
            {
                "markDepth": 0,
                "task_lists": [{
                    "name": name,
                    "format": "jpg",
                    "matchs": [r".*"],
                }],
            },
        )

    def test_empty_task_name_is_reported(self):
        for bad_name in ("", "   "):
            errors = self._errors(bad_name)
            self.assertIn("task_lists[0].name",
                          [error.key for error in errors])

    def test_disabled_task_name_is_skipped(self):
        for disabled_name in ("-", "-压缩图片"):
            errors = self._errors(disabled_name)
            self.assertNotIn("task_lists[0].name",
                             [error.key for error in errors])

    def test_valid_task_name_passes_name_check(self):
        errors = self._errors("压缩图片")
        self.assertNotIn("task_lists[0].name",
                         [error.key for error in errors])


if __name__ == "__main__":
    unittest.main()
