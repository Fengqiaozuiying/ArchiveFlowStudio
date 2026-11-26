"""GUI integration tests for the welcome page."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from src.gui.content.welcome_tab import WelcomeTab


class WelcomeTabTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_shows_program_flow_without_unsupported_shortcuts(self):
        welcome_tab = WelcomeTab()
        try:
            content = welcome_tab._info.toPlainText()

            self.assertIn("1.", content)
            self.assertIn("5.", content)
            self.assertNotIn("Ctrl + N", content)
            self.assertNotIn("Ctrl + S", content)
            self.assertNotIn("Ctrl + Q", content)
            self.assertNotIn("F5", content)
        finally:
            welcome_tab.close()

    def test_diagram_uses_current_theme_colors(self):
        colors = {
            "surface": "#252526",
            "text": "#d4d4d4",
            "accent": "#dc6b5b",
            "muted": "#888888",
        }
        welcome_tab = WelcomeTab()
        try:
            with patch(
                    "src.gui.content.welcome_tab.current_colors",
                    return_value=colors):
                welcome_tab._apply_theme_style()
                html = welcome_tab._info.toHtml()

            self.assertIn("#252526", html)
            self.assertIn("#d4d4d4", html)
            self.assertIn("#dc6b5b", html)
            self.assertIn("#d4d4d4", welcome_tab._title.styleSheet())
            self.assertIn("#d4d4d4", welcome_tab._info.styleSheet())
        finally:
            welcome_tab.close()


if __name__ == "__main__":
    unittest.main()
