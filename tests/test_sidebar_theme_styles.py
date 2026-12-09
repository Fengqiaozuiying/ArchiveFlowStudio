import sys
from pathlib import Path

# Add project root to the Python path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

"""侧边栏组/任务项的主题样式回归测试。

这些控件在启动时会被逐项刷新样式；如果模板常量引用写错（例如把模块级
常量写成实例属性），程序会在启动阶段直接崩溃，因此这里做一次冒烟覆盖。
"""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from src.gui.sidebar.task_group_item import TaskGroupItem  # noqa: E402
from src.gui.sidebar.task_list_item import TaskListItem  # noqa: E402
from src.gui.theme import get_theme_manager  # noqa: E402
from src.models.enums import TaskStatus  # noqa: E402
from src.models.settings import ThemeColor, ThemeMode  # noqa: E402
from src.utils.icon_loader import get_icon_loader  # noqa: E402
from src.utils.theme_palette import (current_status_color,
                                     palette_for)  # noqa: E402
from src.gui.widgets.rounded_menu import RoundedMenu  # noqa: E402


class SidebarThemeStyleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _make_widgets(self):
        return TaskGroupItem("group-1", "测试组"), TaskListItem(
            title="测试任务", status="idle")

    def test_group_and_item_styles_survive_theme_switch(self):
        group, item = self._make_widgets()
        manager = get_theme_manager()
        for mode in (ThemeMode.LIGHT, ThemeMode.DARK):
            for color in (ThemeColor.NONE, ThemeColor.CORAL):
                manager.set_theme(mode, color)
                self.app.processEvents()
                group._update_theme_style(mode == ThemeMode.DARK)
                item._update_theme_style(mode == ThemeMode.DARK)
                for selected in (True, False):
                    group.set_selected(selected)
                    item.set_selected(selected)
                    if selected:
                        self.assertTrue(group.styleSheet())
                        self.assertTrue(item.styleSheet())

    def test_group_context_menu_has_opaque_background(self):
        container = QWidget()
        group = TaskGroupItem("group-1", "测试组", parent=container)
        menus = []

        def capture_rendered_menu(menu, *_args):
            menus.append(menu)
            menu.show()
            self.app.processEvents()
            image = menu.grab().toImage()
            menus.append(image.pixelColor(
                image.width() - 5, image.height() // 2).alpha())
            menu.close()

        with patch.object(
                RoundedMenu, "exec",
                new=capture_rendered_menu):
            group._show_context_menu(QPoint())

        menu, background_alpha = menus
        self.assertIs(menu.parentWidget(), group.window())
        self.assertFalse(menu.testAttribute(Qt.WA_TranslucentBackground))
        self.assertEqual(background_alpha, 255)

    def test_item_editing_states_do_not_raise(self):
        _, item = self._make_widgets()
        item.start_editing()
        item.show_edit_error("重名")
        item._clear_error()
        item._finish_editing()

    def test_sidebar_status_info_shows_runtime_and_queue_position(self):
        item = TaskListItem(status=TaskStatus.RUNNING.value)
        try:
            item.set_runtime_seconds(3661)
            self.assertEqual(item.countdown_label.text(), "01:01:01")
            self.assertIn(f"color: {TaskStatus.RUNNING.dot_color()}",
                          item.countdown_label.styleSheet())
            self.assertFalse(item.countdown_label.isHidden())
            item._tick_runtime()
            self.assertEqual(item.countdown_label.text(), "01:01:02")

            item.set_task_status(TaskStatus.QUEUED)
            item.set_queue_position(2)
            self.assertEqual(item.countdown_label.text(), "#2")
            self.assertIn(f"color: {TaskStatus.QUEUED.dot_color()}",
                          item.countdown_label.styleSheet())
            self.assertFalse(item.countdown_label.isHidden())

            item.set_task_status(TaskStatus.COUNTDOWN)
            item.set_countdown(90)
            self.assertEqual(item.countdown_label.text(), "00:01:30")
            countdown_color = current_status_color(
                "countdown", TaskStatus.COUNTDOWN.dot_color())
            self.assertIn(
                f"color: {countdown_color}",
                item.countdown_label.styleSheet())
        finally:
            item._runtime_timer.stop()
            item.close()

    def test_task_icon_keeps_status_colors_and_themed_ring(self):
        manager = get_theme_manager()
        original_theme = manager.current_theme
        original_color = manager.current_theme_color
        loader = get_icon_loader()
        ring_colors = []
        try:
            for mode in (ThemeMode.LIGHT, ThemeMode.DARK):
                manager.set_theme(mode, ThemeColor.NONE)
                palette = palette_for(mode)
                running = loader.get_task_icon(
                    TaskStatus.RUNNING.value, 20).pixmap(20, 20).toImage()
                failed = loader.get_task_icon(
                    TaskStatus.FAILED.value, 20).pixmap(20, 20).toImage()

                running_center = running.pixelColor(10, 10)
                failed_center = failed.pixelColor(10, 10)
                self.assertEqual(running_center, QColor(
                    TaskStatus.RUNNING.dot_color()))
                self.assertEqual(failed_center, QColor(
                    TaskStatus.FAILED.dot_color()))

                ring = running.pixelColor(10, 2)
                self.assertGreater(ring.alpha(), 0)
                actual_rgb = (ring.red(), ring.green(), ring.blue())
                expected_rgb = QColor(
                    palette.colors["icon_normal"]).getRgb()[:3]
                self.assertLessEqual(
                    max(abs(actual - expected)
                        for actual, expected in zip(actual_rgb, expected_rgb)),
                    2,
                )
                ring_colors.append(palette.colors["icon_normal"])

            self.assertNotEqual(ring_colors[0], ring_colors[1])
        finally:
            manager.set_theme(original_theme, original_color)


if __name__ == "__main__":
    unittest.main()
