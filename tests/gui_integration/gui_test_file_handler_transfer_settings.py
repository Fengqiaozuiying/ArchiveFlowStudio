"""GUI tests for File Handler transfer settings."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QLineEdit

from src.core.core_Modules.file_handler import MODULE
from src.gui.widgets.array_editor import StructArrayEditor, _StructForm
from src.gui.widgets import create_control, read_control


class FileHandlerTransferSettingsTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_protocol_switch_shows_matching_target_fields(self):
        setting = next(item for item in MODULE.settings
                       if item.key == "task_lists")
        editor = create_control(
            setting,
            [{
                "name": "daily",
                "action": "copy",
                "targetProtocol": "本地",
            }],
        )
        self.assertIsInstance(editor, StructArrayEditor)
        form = editor.findChild(_StructForm)
        self.assertIsNotNone(form)

        protocol = form.controls["targetProtocol"]
        self.assertFalse(form.controls["targetDir"].isHidden())
        self.assertTrue(form.controls["remoteHost"].isHidden())
        self.assertTrue(form.controls["remoteKnownHosts"].isHidden())

        protocol.setCurrentText("SFTP")
        self.app.processEvents()
        self.assertTrue(form.controls["targetDir"].isHidden())
        self.assertFalse(form.controls["remoteHost"].isHidden())
        self.assertFalse(form.controls["remoteKnownHosts"].isHidden())
        self.assertEqual(form.controls["remotePassword"].echoMode(),
                         QLineEdit.Password)
        self.assertFalse(form.controls["verify"].isHidden())

        form.controls["action"].setCurrentText("delete")
        self.app.processEvents()
        self.assertTrue(form.controls["verify"].isHidden())
        self.assertEqual(
            read_control(form.controls["remotePassword"]), "")
        editor.close()


if __name__ == "__main__":
    unittest.main()
