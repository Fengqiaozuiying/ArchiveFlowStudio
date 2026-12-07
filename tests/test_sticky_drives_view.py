import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QApplication

from src.gui.sticky.drives_view import DrivesChart, _status_colors


class _Painter:

    def setPen(self, *_args):
        pass

    def setBrush(self, *_args):
        pass

    def drawText(self, *_args):
        pass


class StickyDrivesViewTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_bar_height_halved_without_changing_row_spacing(self):
        chart = DrivesChart()
        chart.set_drives([
            {"total": 300 * 1024**3, "used": 200 * 1024**3,
             "free": 100 * 1024**3, "percent": 66, "label": "C:"},
            {"total": 500 * 1024**3, "used": 250 * 1024**3,
             "free": 250 * 1024**3, "percent": 50, "label": "D:"},
        ])
        row_height = chart._row_height()
        painter = _Painter()
        fm = QFontMetrics(QFont())
        drive = chart._drives[0]

        with patch.object(chart, "_rounded_rect", Mock()) as draw_bar:
            chart._draw_row(
                painter, drive, 24, row_height, 56, 300, 244, 300,
                None, None, _status_colors(True), fm)

        expected_bar_height = row_height // 2
        expected_bar_y = 24 + (row_height - expected_bar_height) // 2
        self.assertEqual(draw_bar.call_args_list[0].args[2], expected_bar_y)
        self.assertEqual(draw_bar.call_args_list[0].args[4],
                         expected_bar_height)
        self.assertEqual(row_height, 28)
        self.assertEqual(chart.sizeHint().height(), 92)


if __name__ == "__main__":
    unittest.main()
