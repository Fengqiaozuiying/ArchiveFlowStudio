# src/gui/content/content_widget.py
"""
内容区域主组件 - 管理欢迎页、设置页和任务视图
"""

from typing import Optional

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QStackedWidget, QLabel)
from PySide6.QtCore import Qt, Signal, QEvent

from ...controllers.task_controller import TaskController
from .welcome_tab import WelcomeTab
from .settings_tab import SettingsTab
from .task_view import TaskView
from .modules_tab import ModulesTab


class ContentWidget(QWidget):
    """内容区域主组件"""

    task_selected = Signal(str)
    task_settings_saved = Signal(str)
    task_stop_requested = Signal(str)

    # 页面索引
    PAGE_WELCOME = 0
    PAGE_SETTINGS = 1
    PAGE_TASK = 2
    PAGE_TASKS_OVERVIEW = 2  # 无任务提示页
    PAGE_MODULES = 3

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

        # 堆叠容器
        self.stacked = QStackedWidget()
        layout.addWidget(self.stacked)

        # ===== 页面0: 欢迎页 =====
        self.welcome_tab = WelcomeTab()
        self.stacked.addWidget(self.welcome_tab)

        # ===== 页面1: 全局设置页 =====
        self.settings_tab = SettingsTab()
        self.settings_tab.settings_changed.connect(self._on_settings_changed)
        self.stacked.addWidget(self.settings_tab)

        # ===== 页面3: 无任务提示页 =====
        self.tasks_overview = QWidget()
        tasks_layout = QVBoxLayout(self.tasks_overview)
        tasks_layout.setContentsMargins(20, 20, 20, 20)
        tasks_layout.setAlignment(Qt.AlignCenter)

        self._no_task_label = QLabel(self.tr("暂无任务\n\n请点击侧边栏顶部的“+”按钮添加任务"))
        self._no_task_label.setAlignment(Qt.AlignCenter)
        self._no_task_label.setStyleSheet(
            "font-size: 16px; color: #888888; line-height: 1.5;")
        tasks_layout.addWidget(self._no_task_label)

        self.stacked.addWidget(self.tasks_overview)

        self.modules_tab = ModulesTab()
        self.stacked.addWidget(self.modules_tab)

    def _on_settings_changed(self):
        """设置变更回调"""
        pass

    def show_home(self):
        """显示欢迎页"""
        self.stacked.setCurrentIndex(self.PAGE_WELCOME)
        self.current_task_id = None

    def show_settings(self):
        """显示全局设置页"""
        self.stacked.setCurrentIndex(self.PAGE_SETTINGS)
        self.current_task_id = None
        self.settings_tab._load_settings()

    def show_tasks(self):
        """显示任务导航页的空状态"""
        self.stacked.setCurrentIndex(self.PAGE_TASKS_OVERVIEW)
        self.current_task_id = None

    def show_modules(self):
        """显示模块页"""
        self.stacked.setCurrentIndex(self.PAGE_MODULES)
        self.current_task_id = None

    def show_task(self, task_id: str, initial_tab: Optional[int] = None):
        """显示任务详情"""
        self.current_task_id = task_id
        view_created = False

        if task_id not in self.task_views:
            task = self.task_controller.get_task(task_id)
            if task:
                view = TaskView(task_id, self.task_controller)
                self.task_views[task_id] = view
                view.settings_saved.connect(self.task_settings_saved.emit)
                view.task_stop_requested.connect(self.task_stop_requested.emit)
                self.stacked.addWidget(view)
                view_created = True

        view = self.task_views.get(task_id)
        if view:
            self.stacked.setCurrentWidget(view)
            view.refresh()
            if view_created or initial_tab is not None:
                view.tab_widget.setCurrentIndex(0 if initial_tab is
                                                None else initial_tab)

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

    def _retranslate(self):
        self._no_task_label.setText(self.tr("暂无任务\n\n请点击侧边栏顶部的“+”按钮添加任务"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()
