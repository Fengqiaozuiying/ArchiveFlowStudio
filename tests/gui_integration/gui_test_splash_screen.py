"""GUI integration tests for splash-screen rendering."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from src.gui.splash_screen import SplashScreen


class SplashScreenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_rounded_corners_stay_transparent_without_edge_stroke(self):
        splash = SplashScreen()
        splash.show()
        self.app.processEvents()

        image = QImage(splash.size(), QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        splash.render(image)

        try:
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            for edge, adjacent in (
                ((image.width() // 2, 0),
                 (image.width() // 2, 1)),
                ((image.width() - 1, image.height() // 2),
                 (image.width() - 2, image.height() // 2)),
            ):
                edge_color = image.pixelColor(*edge)
                adjacent_color = image.pixelColor(*adjacent)
                channel_differences = (
                    abs(edge_color.red() - adjacent_color.red()),
                    abs(edge_color.green() - adjacent_color.green()),
                    abs(edge_color.blue() - adjacent_color.blue()),
                )
                self.assertLessEqual(max(channel_differences), 2)
        finally:
            splash.close()


if __name__ == "__main__":
    unittest.main()
