import os
import tempfile
import unittest
from unittest.mock import patch

from src.core.core_Modules.file_handler import FileHandler


class _Context:

    def mtr(self, key):
        return "Skipped link: %s" if key == "Symlink_Skip" else key

    def log(self, *args, **kwargs):
        pass

    def tick(self, *args, **kwargs):
        pass

    def store_log(self, *args, **kwargs):
        pass


class FileHandlerSymlinkTests(unittest.TestCase):

    def _create_symlink(self, target, link, target_is_directory=False):
        try:
            os.symlink(target, link, target_is_directory=target_is_directory)
            return True
        except (OSError, NotImplementedError):
            return False

    def _mock_link_detection(self, handler, link):
        original = handler._is_symlink_or_junction
        link = os.path.normcase(os.path.abspath(link))
        return patch.object(
            handler,
            "_is_symlink_or_junction",
            side_effect=lambda path: (
                os.path.normcase(os.path.abspath(path)) == link
                or original(path)))

    def _handler(self, source):
        return FileHandler(source, [], _Context())

    def test_lookup_does_not_recurse_into_directory_symlink(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as outside:
            outside_file = os.path.join(outside, "keep.txt")
            with open(outside_file, "w", encoding="utf-8") as file:
                file.write("keep")
            link = os.path.join(source, "outside")
            has_symlink = self._create_symlink(
                outside, link, target_is_directory=True)
            if not has_symlink:
                os.mkdir(link)
                outside_file = os.path.join(link, "keep.txt")
                with open(outside_file, "w", encoding="utf-8") as file:
                    file.write("keep")

            task = ("delete outside", "delete", 0,
                    [r"^outside$", r".*"], "")
            handler = self._handler(source)

            if has_symlink:
                result = handler.run([task], mark_level=1)
            else:
                with self._mock_link_detection(handler, link):
                    result = handler.run([task], mark_level=1)

            self.assertTrue(result[2])
            self.assertTrue(os.path.isfile(outside_file))
            with open(outside_file, encoding="utf-8") as file:
                self.assertEqual(file.read(), "keep")

    def test_action_rejects_source_path_outside_root(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as outside, \
                tempfile.TemporaryDirectory() as target:
            outside_file = os.path.join(outside, "keep.txt")
            with open(outside_file, "w", encoding="utf-8") as file:
                file.write("keep")
            handler = self._handler(source)
            task = ("delete outside", "delete", 0, [r".*"], "")

            result = handler._fh_action(outside_file, task, target)

            self.assertFalse(result)
            self.assertTrue(os.path.isfile(outside_file))
            with open(outside_file, encoding="utf-8") as file:
                self.assertEqual(file.read(), "keep")

    def test_copy_directory_does_not_follow_nested_symlink(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as outside, \
                tempfile.TemporaryDirectory() as target:
            source_dir = os.path.join(source, "bundle")
            os.mkdir(source_dir)
            with open(os.path.join(source_dir, "inside.txt"),
                      "w",
                      encoding="utf-8") as file:
                file.write("inside")
            outside_file = os.path.join(outside, "secret.txt")
            with open(outside_file, "w", encoding="utf-8") as file:
                file.write("secret")
            link = os.path.join(source_dir, "external")
            has_symlink = self._create_symlink(
                outside, link, target_is_directory=True)
            if not has_symlink:
                os.mkdir(link)
                with open(os.path.join(link, "secret.txt"),
                          "w",
                          encoding="utf-8") as file:
                    file.write("secret")

            task = ("copy bundle", "copy", 0, [r"^bundle$"], target)
            handler = self._handler(source)

            if has_symlink:
                result = handler.run([task], mark_level=1)
            else:
                with self._mock_link_detection(handler, link):
                    result = handler.run([task], mark_level=1)

            copied_dir = os.path.join(target, "bundle")
            self.assertEqual(result[0], 1)
            self.assertTrue(os.path.isfile(os.path.join(copied_dir,
                                                        "inside.txt")))
            self.assertFalse(os.path.exists(os.path.join(copied_dir,
                                                         "external")))
            with open(outside_file, encoding="utf-8") as file:
                self.assertEqual(file.read(), "secret")

    def test_mark_file_symlink_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as source, \
                tempfile.TemporaryDirectory() as outside:
            outside_file = os.path.join(outside, "mark.json")
            with open(outside_file, "w", encoding="utf-8") as file:
                file.write("keep")
            link = os.path.join(source, "FileHandlerTasks.mark")
            has_symlink = self._create_symlink(outside_file, link)
            if not has_symlink:
                with open(link, "w", encoding="utf-8") as file:
                    file.write("keep")
            task = ("unmatched", "delete", 0, [r"^never-matches$"], "")
            handler = self._handler(source)

            if has_symlink:
                handler.run([task], mark_level=0)
            else:
                with self._mock_link_detection(handler, link):
                    handler.run([task], mark_level=0)

            for path in (outside_file, link):
                if os.path.isfile(path) and not os.path.islink(path):
                    with open(path, encoding="utf-8") as file:
                        self.assertEqual(file.read(), "keep")


if __name__ == "__main__":
    unittest.main()
