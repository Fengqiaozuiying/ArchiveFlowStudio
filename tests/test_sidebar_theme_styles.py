"""侧边栏组/任务项的主题样式回归测试。

这些控件在启动时会被逐项刷新样式；如果模板常量引用写错（例如把模块级
常量写成实例属性），程序会在启动阶段直接崩溃，因此这里做一次冒烟覆盖。
"""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from src.gui.sidebar.task_group_item import TaskGroupItem  # noqa: E402
from src.gui.sidebar.task_list_item import TaskListItem  # noqa: E402
from src.gui.theme import get_theme_manager  # noqa: E402
from src.models.settings import ThemeColor, ThemeMode  # noqa: E402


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

    def test_item_editing_states_do_not_raise(self):
        _, item = self._make_widgets()
        item.start_editing()
        item.show_edit_error("重名")
        item._clear_error()
        item._finish_editing()


if __name__ == "__main__":
    unittest.main()
