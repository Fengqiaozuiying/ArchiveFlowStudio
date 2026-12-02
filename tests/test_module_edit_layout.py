import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QApplication, QGroupBox, QLabel, QSplitter

from src.gui.content.modules_tab import ModuleEditPage
from src.gui.theme import get_theme_manager
from src.models.settings import ThemeMode
from src.utils.theme_palette import palette_for


class _ModuleRegistryStub:

    def __init__(self, module):
        self.module = module

    def discover(self):
        return [self.module]

    def modules_all(self):
        return [self.module]

    def get_loaded_module_names(self):
        return [self.module.name]

    def get(self, name):
        return self.module if name == self.module.name else None


class ModuleEditLayoutTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_module_lists_actions_and_details_layout(self):
        module = SimpleNamespace(
            name="sample",
            display_name="Sample module",
            version="2.1",
            author="Example author",
            description="A longer module description.",
            source="user",
            install_time="2026-12-01",
        )
        with patch("src.gui.content.modules_tab.ModuleRegistry",
                   return_value=_ModuleRegistryStub(module)):
            page = ModuleEditPage(None)
        self.addCleanup(page.close)
        page.resize(1200, 800)
        page.show()
        self.app.processEvents()

        splitter = page.findChild(QSplitter, "module_edit_splitter")
        info_box = page.findChild(QGroupBox, "module_info_box")
        self.assertIsNotNone(splitter)
        self.assertIsNotNone(info_box)
        self.assertEqual(page._page_header.title_label.text(), "编辑模块")
        self.assertIn("安装或卸载",
                      page._page_header.description_label.text())
        self.assertEqual(splitter.widget(0).height(),
                         splitter.widget(2).height())
        self.assertEqual(info_box.geometry().right(),
                         splitter.geometry().right())

        middle = splitter.widget(1)
        buttons = (page._btn_up, page._btn_down, page._btn_right,
                   page._btn_left)
        buttons_top = min(button.geometry().top() for button in buttons)
        buttons_bottom = max(button.geometry().bottom()
                             for button in buttons)
        self.assertAlmostEqual((buttons_top + buttons_bottom) / 2,
                               middle.height() / 2,
                               delta=2)

        install_center = page._install_btn.mapTo(
            page, QPoint(0, 0)).y() + page._install_btn.height() / 2
        save_center = page._save_edit_btn.mapTo(
            page, QPoint(0, 0)).y() + page._save_edit_btn.height() / 2
        self.assertAlmostEqual(install_center, save_center, delta=1)
        self.assertGreater(info_box.geometry().top(),
                           page._save_edit_btn.mapTo(
                               page, QPoint(0, 0)).y())

        self.assertEqual(page._left_list.font().pixelSize(), 14)
        self.assertEqual(page._right_list.font().pixelSize(), 14)
        list_titles = {
            label.text()
            for label in page.findChildren(QLabel)
        }
        self.assertIn("已安装模块", list_titles)
        self.assertIn("已加载模块（执行顺序）", list_titles)
        self.assertEqual(
            page._info_label.toPlainText(),
            "请选择已安装模块或已加载模块查看详情")

        page._right_list.setCurrentRow(0)
        self.assertIsNone(page._left_list.currentItem())
        self.assertIn("sample", page._info_label.toPlainText())
        self.assertEqual(page._description_label.toPlainText(),
                         module.description)

        page._left_list.setCurrentRow(0)
        self.assertIsNone(page._right_list.currentItem())
        self.assertIn("sample", page._info_label.toPlainText())
        self.assertIn("2.1", page._info_label.toPlainText())
        self.assertIn("Example author", page._info_label.toPlainText())
        self.assertEqual(page._description_label.toPlainText(),
                         module.description)
        self.assertEqual(page._description_label.verticalScrollBarPolicy(),
                         Qt.ScrollBarAsNeeded)
        self.assertFalse(any(
            label.text() in ("通用信息", "简介")
            for label in info_box.findChildren(QLabel)))

        for theme in (ThemeMode.LIGHT, ThemeMode.DARK):
            page._apply_info_theme(theme)
            expected_border = palette_for(
                theme, get_theme_manager().current_theme_color).colors[
                    "border"]
            self.assertIn(expected_border,
                          page._info_separator.styleSheet())
        self.assertEqual(page._info_separator.width(), 1)

    def test_module_install_success_uses_standard_success_dialog(self):
        module = SimpleNamespace(name="sample", display_name="Sample module")
        registry = _ModuleRegistryStub(module)
        registry.install_module = lambda *_args, **_kwargs: (True, "", None)

        with patch("src.gui.content.modules_tab.ModuleRegistry",
                   return_value=registry), \
                patch(
                    "src.gui.dialogs.password_dialog.check_password_if_needed",
                    return_value=True), \
                patch(
                    "src.gui.content.modules_tab.QFileDialog.getOpenFileName",
                    return_value=("sample.ygtpkg", "")), \
                patch("src.gui.content.modules_tab.show_question",
                      return_value=True), \
                patch("src.gui.content.modules_tab.show_success"
                      ) as success_dialog, \
                patch("src.gui.content.modules_tab.QMessageBox.information"
                      ) as native_information:
            page = ModuleEditPage(None)
            self.addCleanup(page.close)
            page.refresh_all = lambda: None
            page._on_install_module()

        success_dialog.assert_called_once()
        native_information.assert_not_called()


if __name__ == "__main__":
    unittest.main()
