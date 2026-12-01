import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QApplication, QLabel

from src.gui.content.page_title import (PAGE_TITLE_HINT_SPACING,
                                        PAGE_TITLE_MARGINS, PAGE_TITLE_SIZE,
                                        PageHeader, apply_page_title)
from src.gui.content.overview_tab import OverviewTab
from src.gui.content.statistics_tab import StatisticsTab
from src.gui.content.help_tab import HelpTab
from src.gui.content.modules_tab import ModuleHomePage


class PageTitleTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_shared_title_style_sets_standard_pixel_size_and_weight(self):
        title = QLabel("Page title")
        app = QApplication.instance()
        previous_style = app.styleSheet()
        app.setStyleSheet("QWidget { font-size: 13px; }")
        self.addCleanup(app.setStyleSheet, previous_style)

        apply_page_title(title)

        self.assertIn(f"font-size: {PAGE_TITLE_SIZE}px", title.styleSheet())
        self.assertIn("font-weight: bold", title.styleSheet())
        self.assertIn("background: transparent", title.styleSheet())

    def test_shared_page_margins_match_loaded_modules_reference(self):
        self.assertEqual(PAGE_TITLE_MARGINS, (24, 20, 24, 20))

    def test_title_and_subtitle_spacing_is_shared(self):
        self.assertEqual(PAGE_TITLE_HINT_SPACING, 6)

    def test_page_header_builds_a_shared_title_and_description(self):
        header = PageHeader("Title", "Description")

        self.assertEqual(header.title_label.text(), "Title")
        self.assertEqual(header.description_label.text(), "Description")
        self.assertTrue(header.description_label.wordWrap())

    def test_overview_title_uses_standard_position_and_size(self):
        controller = Mock()
        controller.get_all_tasks.return_value = {}
        page = OverviewTab(controller)
        self.addCleanup(page.close)
        self.addCleanup(page.stop_refresh)
        page.resize(1000, 700)
        page.show()
        self.app.processEvents()

        title_position = page._title.mapTo(page, QPoint(0, 0))
        self.assertEqual((title_position.x(), title_position.y()), (24, 20))
        self.assertEqual(page._title.font().pixelSize(), PAGE_TITLE_SIZE)

    def test_statistics_page_header_constructs_with_action_buttons(self):
        controller = Mock()
        with patch("src.gui.content.statistics_tab.ModuleRegistry") as registry, \
                patch("src.gui.content.statistics_tab.StatisticsManager"), \
                patch.object(StatisticsTab, "_load_data"), \
                patch.object(StatisticsTab, "_update_buttons"), \
                patch.object(StatisticsTab, "_equalize_action_buttons"):
            registry.return_value.modules.return_value = []
            page = StatisticsTab(controller)

        self.addCleanup(page.close)
        self.assertEqual(page._title.text(), "模块统计")
        self.assertEqual(page._hint.text(),
                         "统计模块每次运行的成功/失败/跳过等数量。"
                         "卸载模块后记录不会消失，可删除历史记录。"
                         "已安装模块仅允许重置，未安装模块可删除记录。")

    def test_help_page_constructs_with_shared_page_header(self):
        page = HelpTab()
        self.addCleanup(page.close)

        self.assertEqual(page._header.text(), "操作文档")
        self.assertEqual(page._browser.objectName(), "help_browser")

    def test_module_home_page_constructs_with_shared_page_header(self):
        with patch("src.gui.content.modules_tab.ModuleRegistry") as registry:
            registry.return_value.modules_in_loaded_order.return_value = []
            page = ModuleHomePage(None)
        self.addCleanup(page.close)

        self.assertEqual(page._home_title.text(), "已加载模块")
        self.assertIsNotNone(page._home_hint)


if __name__ == "__main__":
    unittest.main()
