import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from src.gui.styles import apply_style  # noqa: E402
from src.gui.theme import get_theme_manager  # noqa: E402


class ThemeStyleLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_widget_destruction_disconnects_theme_refresh(self):
        manager = get_theme_manager()
        signal_signature = "2theme_changed(PyObject)"
        initial_receivers = manager.receivers(signal_signature)

        widget = QWidget()
        apply_style(widget, "QWidget { color: @text@; }")
        self.assertEqual(manager.receivers(signal_signature),
                         initial_receivers + 1)

        widget.deleteLater()
        QCoreApplication.sendPostedEvents(widget, QEvent.DeferredDelete)
        self.app.processEvents()

        self.assertEqual(manager.receivers(signal_signature),
                         initial_receivers)


if __name__ == "__main__":
    unittest.main()
