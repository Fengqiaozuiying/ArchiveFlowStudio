# src/gui/content/content_widget.py
"""
内容区域主组件
"""

from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QStackedWidget)
from PySide6.QtCore import Qt, Signal

from ...controllers.task_controller import TaskController
from .welcome_tab import WelcomeTab
from .task_view import TaskView


class ContentWidget(QWidget):
    """内容区域主组件"""

    task_selected = Signal(str)

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_controller = task_controller
        self.current_task_id: Optional[str] = None
        self.task_views: dict[str, TaskView] = {}

        self._setup_ui()

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.stacked = QStackedWidget()
        layout.addWidget(self.stacked)

        # 欢迎页 (包含欢迎 + 全局设置Tab)
        self.welcome_tab = WelcomeTab()
        self.stacked.addWidget(self.welcome_tab)

        # 连接设置变更信号
        if hasattr(self.welcome_tab, 'settings_changed'):
            self.welcome_tab.settings_changed.connect(
                self._on_settings_changed)

    def _on_settings_changed(self):
        """设置变更回调"""
        # 通知主窗口刷新
        pass

    def show_home(self):
        """显示主页"""
        self.stacked.setCurrentWidget(self.welcome_tab)
        self.current_task_id = None

    def show_settings(self):
        """显示设置页 - 切换到欢迎页的全局设置Tab"""
        self.stacked.setCurrentWidget(self.welcome_tab)
        # 切换到全局设置Tab
        self.welcome_tab.tab_widget.setCurrentIndex(1)
        self.current_task_id = None

    def show_task(self, task_id: str):
        """显示任务详情"""
        self.current_task_id = task_id

        if task_id not in self.task_views:
            task = self.task_controller.get_task(task_id)
            if task:
                view = TaskView(task_id, self.task_controller)
                self.task_views[task_id] = view
                self.stacked.addWidget(view)

        view = self.task_views.get(task_id)
        if view:
            self.stacked.setCurrentWidget(view)
            # 如果任务状态是 PENDING，切换到设置Tab
            if view.task_info and view.task_info.status.value == "pending":
                view.tab_widget.setCurrentIndex(2)  # 设置Tab
            elif view.task_info and view.task_info.status.value == "idle":
                view.tab_widget.setCurrentIndex(2)  # 设置Tab

    def refresh_task(self, task_id: str):
        """刷新任务视图"""
        if task_id in self.task_views:
            self.task_views[task_id].refresh()

    def remove_task(self, task_id: str):
        """移除任务视图"""
        if task_id in self.task_views:
            view = self.task_views[task_id]
            self.stacked.removeWidget(view)
            view.deleteLater()
            del self.task_views[task_id]

        if self.current_task_id == task_id:
            self.current_task_id = None
            self.show_home()
