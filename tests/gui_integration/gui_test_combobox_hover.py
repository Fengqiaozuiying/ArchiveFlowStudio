import sys
from pathlib import Path

# Add project root to the Python path
project_root = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_root))

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.gui.styles import load_style
from src.gui.widgets.spinbox import NoWheelComboBox
from src.gui.widgets.rounded_menu import RoundedMenu
from src.models.settings import ThemeColor, ThemeMode
from src.utils.theme_palette import current_colors, palette_for


class ComboBoxHoverTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_hovered_popup_item_uses_theme_highlight(self):
        app = self.app
        original_palette = app.palette()
        original_stylesheet = app.styleSheet()
        original_style_name = app.style().objectName()
        theme = palette_for(ThemeMode.DARK)
        combo = NoWheelComboBox()

        try:
            app.setStyle("Fusion")
            palette = app.palette()
            palette.setColor(QPalette.Highlight,
                             QColor(theme.colors["native_highlight"]))
            palette.setColor(
                QPalette.HighlightedText,
                QColor(theme.colors.get("native_selection_text",
                                        theme.colors["selection_text"])))
            app.setPalette(palette)

            from src.gui.styles import load_style
            app.setStyleSheet(load_style("dark", ThemeColor.NONE))

            combo.addItems(["first", "second"])
            combo.show()
            combo.showPopup()
            app.processEvents()

            view = combo.view()
            popup = view.window()
            self.assertEqual(popup.objectName(), "combo_popup")
            self.assertTrue(popup.windowFlags() & Qt.FramelessWindowHint)
            self.assertTrue(popup.testAttribute(Qt.WA_TranslucentBackground))
            popup_colors = current_colors()
            self.assertIn(popup_colors["accent"], popup.styleSheet())
            self.assertGreater(view.geometry().left(), 0)
            self.assertGreater(popup.width() - view.geometry().right(), 0)
            popup_image = popup.grab().toImage()
            self.assertEqual(
                view.viewport().grab().toImage().pixelColor(0, 0).name(),
                popup_colors["base"])
            for x, y in ((0, 0), (popup_image.width() - 1, 0),
                         (0, popup_image.height() - 1),
                         (popup_image.width() - 1,
                          popup_image.height() - 1)):
                self.assertEqual(popup_image.pixelColor(x, y).alpha(), 0)
            hovered_index = view.model().index(1, 0)
            row_rect = view.visualRect(hovered_index)
            position = QPoint(view.viewport().width() - 8,
                              row_rect.center().y())
            QTest.mouseMove(view.viewport(), position)
            app.processEvents()
            view.viewport().update()
            app.processEvents()

            self.assertEqual(view.indexAt(position), hovered_index)
            self.assertEqual(view.currentIndex(), hovered_index)
            pixel = view.viewport().grab().toImage().pixelColor(
                position.x(), position.y())
            self.assertEqual(pixel.name(), theme.colors["selection"])
        finally:
            combo.hide()
            app.processEvents()
            app.setPalette(original_palette)
            app.setStyleSheet(original_stylesheet)
            if original_style_name:
                app.setStyle(original_style_name)

    def test_context_menu_uses_translucent_window(self):
        app = self.app
        original_stylesheet = app.styleSheet()
        original_style_name = app.style().objectName()
        app.setStyle("Fusion")
        app.setStyleSheet(load_style("dark", ThemeColor.NONE))
        menu = RoundedMenu()
        menu.addAction("Action")
        try:
            menu.show()
            app.processEvents()
            self.assertTrue(menu.testAttribute(Qt.WA_TranslucentBackground))
            self.assertGreater(menu.actionGeometry(menu.actions()[0]).top(),
                               5)
            menu_image = menu.grab().toImage()
            for x, y in ((0, 0), (menu_image.width() - 1, 0),
                         (0, menu_image.height() - 1),
                         (menu_image.width() - 1,
                          menu_image.height() - 1)):
                self.assertEqual(menu_image.pixelColor(x, y).alpha(), 0)
        finally:
            menu.close()
            app.setStyleSheet(original_stylesheet)
            if original_style_name:
                app.setStyle(original_style_name)


if __name__ == "__main__":
    unittest.main()
