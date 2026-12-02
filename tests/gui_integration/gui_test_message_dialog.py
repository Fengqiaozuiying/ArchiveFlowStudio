import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QPushButton

from src.gui.dialogs.message_dialog import MessageDialog, show_question
from src.gui.system_tray import SystemTrayIcon
from src.utils.theme_palette import current_colors


class MessageDialogTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _click_button(self, button_name, expected_text):
        def click():
            dialog = QApplication.activeModalWidget()
            self.assertIsInstance(dialog, MessageDialog)
            visible_buttons = [
                button for button in dialog.findChildren(QPushButton)
                if button.isVisible()
            ]
            self.assertEqual(len(visible_buttons), 2)
            button = getattr(dialog, button_name)
            self.assertEqual(button.text(), expected_text)
            self.assertTrue(dialog.btn_no.isDefault())
            button.click()

        QTimer.singleShot(0, click)

    def test_question_accept_button_can_use_action_text(self):
        self._click_button("btn_yes", "退出")

        self.assertTrue(
            show_question("确认退出", "确认关闭？",
                          yes_text="退出",
                          no_text="取消"))

    def test_question_reject_button_can_use_action_text(self):
        self._click_button("btn_no", "下次启动")

        self.assertFalse(
            show_question("应用主题", "立即切换主题？",
                          yes_text="立即应用",
                          no_text="下次启动"))

    def test_dialog_types_share_dialog_size_and_render_large_icons(self):
        dialog_types = (
            MessageDialog.TYPE_INFO,
            MessageDialog.TYPE_WARNING,
            MessageDialog.TYPE_ERROR,
            MessageDialog.TYPE_QUESTION,
            MessageDialog.TYPE_SUCCESS,
        )
        dialog_sizes = []

        for dialog_type in dialog_types:
            with self.subTest(dialog_type=dialog_type):
                dialog = MessageDialog("Title", "Message", dialog_type)
                pixmap = dialog.icon_label.pixmap()
                self.assertIsInstance(pixmap, QPixmap)
                self.assertEqual(pixmap.size().width(), 96)
                self.assertEqual(pixmap.size().height(), 96)
                self.assertEqual(dialog.icon_label.size().width(), 104)
                self.assertEqual(dialog.icon_divider.width(), 1)
                self.assertEqual(dialog.icon_divider.height(), 96)
                self.assertIn("@accent@",
                              dialog.icon_divider._theme_qss_template)
                self.assertEqual(dialog.minimumWidth(), dialog.maximumWidth())
                self.assertEqual(dialog.minimumHeight(), 200)
                self.assertFalse(dialog.icon_label.text())
                self.assertIn("color: @accent@;",
                              dialog.title_label._theme_qss_template)
                self.assertIn("font-weight: bold;",
                              dialog.title_label._theme_qss_template)
                dialog.adjustSize()
                dialog_sizes.append(dialog.size())
                dialog.close()

        self.assertTrue(all(size == dialog_sizes[0]
                            for size in dialog_sizes[1:]))

    def test_question_icon_stroke_uses_theme_accent(self):
        with patch("src.gui.dialogs.message_dialog.get_icon_loader") as loader:
            loader.return_value.get_colored_icon.return_value = QIcon()
            dialog = MessageDialog(dialog_type=MessageDialog.TYPE_QUESTION)

        loader.return_value.get_colored_icon.assert_called_once_with(
            "dialogs/question.svg", current_colors()["accent"], 96)
        dialog.close()

    def test_tray_exit_always_requests_confirmation_without_active_tasks(self):
        tray = SystemTrayIcon(QIcon())
        tray._task_controller = type(
            "TaskControllerStub", (), {
                "get_active_tasks": lambda self: []
            })()
        requests = []
        tray.request_quit.connect(lambda: requests.append(True))

        with patch("src.gui.system_tray.show_question",
                   return_value=False) as prompt:
            tray._on_quit_triggered()

        prompt.assert_called_once()
        self.assertIn("退出", prompt.call_args.args[1])
        self.assertEqual(requests, [])

        with patch("src.gui.system_tray.show_question",
                   return_value=True) as prompt:
            tray._on_quit_triggered()

        prompt.assert_called_once()
        self.assertEqual(requests, [True])
        tray.deleteLater()


if __name__ == "__main__":
    unittest.main()
