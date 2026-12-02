import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLineEdit

from src.gui.dialogs.password_dialog import PasswordDialog


class PasswordDialogTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_password_dialog_shows_large_lock_on_right(self):
        dialog = PasswordDialog()

        self.assertEqual(dialog.pwd_edit.echoMode(), QLineEdit.Password)
        self.assertIsInstance(dialog.lock_icon_label.pixmap(), QPixmap)
        self.assertEqual(dialog.lock_icon_label.pixmap().size().width(), 96)
        self.assertEqual(dialog.lock_icon_label.pixmap().size().height(), 96)
        self.assertEqual(dialog.lock_icon_divider.size().width(), 1)
        self.assertEqual(dialog.lock_icon_divider.size().height(), 96)
        self.assertIn("@accent@",
                      dialog.lock_icon_divider._theme_qss_template)
        self.assertIn("color: @accent@;",
                      dialog.title_label._theme_qss_template)
        self.assertIn("font-weight: bold;",
                      dialog.title_label._theme_qss_template)
        self.assertIs(dialog.header_layout.itemAt(0).widget(),
                      dialog.lock_icon_label)
        self.assertIs(dialog.header_layout.itemAt(1).widget(),
                      dialog.lock_icon_divider)

        dialog.close()


if __name__ == "__main__":
    unittest.main()
