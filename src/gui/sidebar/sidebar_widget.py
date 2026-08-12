# src/gui/sidebar/sidebar_widget.py
"""
侧边栏 - 支持主页/设置/任务三种模式
"""

from typing import Optional, Dict, List

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QSizePolicy, QFrame, QPushButton)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont

from ...models.task import TaskInfo, TaskStatus
from ...controllers.task_controller import TaskController
from .task_list_item import TaskListItem
from .add_task_item import AddTaskItem


class SidebarWidget(QWidget):
    """侧边栏 - 支持多种模式"""

    # 信号
    task_selected = Signal(str)
    task_add_requested = Signal()
    sidebar_item_clicked = Signal(str)

    # 模式常量
    MODE_HOME = "home"
    MODE_SETTINGS = "settings"
    MODE_TASKS = "tasks"

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_controller = task_controller
        self.task_items: Dict[str, TaskListItem] = {}
        self.add_item: Optional[AddTaskItem] = None
        self.home_items: List[SidebarItem] = []
        self.settings_items: List[SidebarItem] = []
        self._current_mode = self.MODE_HOME
        self.is_collapsed = False

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._setup_ui()
        self._connect_signals()
        self._load_tasks()

        self.set_mode(self.MODE_HOME)

        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        """设置UI - 背景完全透明"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 滚动区域 - 完全透明
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setObjectName("sidebar_scroll")
        scroll.setStyleSheet("""
            QScrollArea#sidebar_scroll {
                border: none;
                background-color: transparent;
            }
            QScrollArea#sidebar_scroll > QWidget > QWidget {
                background-color: transparent;
            }
            QScrollBar:vertical {
                background-color: transparent;
                width: 6px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                border-radius: 3px;
            }
        """)

        # 内容容器 - 完全透明
        self.content_widget = QWidget()
        self.content_widget.setObjectName("sidebar_content")
        self.content_widget.setStyleSheet("""
            QWidget#sidebar_content {
                background-color: transparent;
            }
        """)
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(4, 8, 4, 8)
        self.content_layout.setSpacing(2)

        scroll.setWidget(self.content_widget)
        layout.addWidget(scroll)

    def _connect_signals(self):
        """连接信号"""
        self.task_controller.task_added.connect(self._on_task_added)
        self.task_controller.task_removed.connect(self._on_task_removed)
        self.task_controller.task_status_changed.connect(
            self._on_task_status_changed)

    def _load_tasks(self):
        """加载任务列表"""
        self._clear_task_items()

        self._create_home_items()
        self._create_settings_items()

        for task_id, task in self.task_controller.get_all_tasks().items():
            self._add_task_item(task_id, task)

        self.add_item = AddTaskItem()
        self.add_item.add_requested.connect(self._on_add_requested)
        self.add_item.task_name_submitted.connect(self._on_task_name_submitted)
        self.add_item.editing_canceled.connect(self._on_editing_canceled)
        self.content_layout.addWidget(self.add_item)

        self.content_layout.addStretch()

    def _create_home_items(self):
        """创建主页侧边栏项"""
        items = [
            ("🏠", "欢迎", "welcome"),
            ("📊", "总览", "overview"),
            ("❓", "帮助", "help"),
        ]

        for icon, text, item_id in items:
            btn = SidebarItem(icon, text, item_id)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.home_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def _create_settings_items(self):
        """创建设置侧边栏项"""
        items = [
            ("🎨", "主题", "theme"),
            ("🌐", "语言", "language"),
            ("⏱️", "时间阈值", "time"),
            ("📦", "压缩", "archive"),
            ("⏰", "定时", "schedule"),
        ]

        for icon, text, item_id in items:
            btn = SidebarItem(icon, text, item_id)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.settings_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def set_mode(self, mode: str):
        """切换侧边栏模式"""
        self._current_mode = mode

        for item in self.home_items:
            item.setVisible(False)
        for item in self.settings_items:
            item.setVisible(False)
        for item in self.task_items.values():
            item.setVisible(False)
        if self.add_item:
            self.add_item.setVisible(False)

        if mode == self.MODE_HOME:
            for item in self.home_items:
                item.setVisible(True)
        elif mode == self.MODE_SETTINGS:
            for item in self.settings_items:
                item.setVisible(True)
        elif mode == self.MODE_TASKS:
            for item in self.task_items.values():
                item.setVisible(True)
            if self.add_item:
                self.add_item.setVisible(True)

        self.content_widget.update()

    def _on_sidebar_item_clicked(self, item_id: str):
        """侧边栏项目点击"""
        self.sidebar_item_clicked.emit(item_id)

    def _clear_task_items(self):
        """清空任务项"""
        items_to_remove = []
        for i in range(self.content_layout.count()):
            widget = self.content_layout.itemAt(i).widget()
            if widget and isinstance(widget, TaskListItem):
                items_to_remove.append(widget)

        for widget in items_to_remove:
            self.content_layout.removeWidget(widget)
            widget.deleteLater()

        self.task_items.clear()

    def _add_task_item(self, task_id: str, task: TaskInfo):
        """添加任务项"""
        item = TaskListItem(icon_name=task.status.value,
                            title=task.config.task_name,
                            status=task.status.value,
                            task_id=task_id,
                            is_icon_clickable=True)
        item.clicked.connect(lambda: self._on_task_clicked(task_id))
        item.icon_clicked.connect(self._on_icon_clicked)
        self.task_items[task_id] = item

        index = self.content_layout.count() - 1
        self.content_layout.insertWidget(index, item)
        item.setVisible(False)

    def _on_task_added(self, task_id: str):
        """任务添加回调"""
        task = self.task_controller.get_task(task_id)
        if task:
            self._add_task_item(task_id, task)

    def _on_task_removed(self, task_id: str):
        """任务移除回调"""
        if task_id in self.task_items:
            item = self.task_items[task_id]
            self.content_layout.removeWidget(item)
            item.deleteLater()
            del self.task_items[task_id]

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        """任务状态变化回调"""
        if task_id in self.task_items:
            self.task_items[task_id].set_status(status.value, status.icon())

    def _on_task_clicked(self, task_id: str):
        """任务点击回调"""
        self.task_selected.emit(task_id)

    def _on_icon_clicked(self):
        """图标点击 - 切换折叠"""
        self.toggle_collapse()

    def _on_add_requested(self):
        """添加任务请求"""
        self.task_add_requested.emit()

    def _on_task_name_submitted(self, name: str):
        """任务名称提交"""
        existing_names = [
            task.config.task_name
            for task in self.task_controller.get_all_tasks().values()
        ]
        if name in existing_names:
            self.add_item.show_error("任务名称已存在")
            return

        from ...models.task import TaskConfig
        config = TaskConfig(task_name=name, machine_index=0, directory="")
        self.task_controller.add_task(config)
        self.add_item.reset()

    def _on_editing_canceled(self):
        """编辑取消"""
        self.add_item.reset()

    def toggle_collapse(self):
        """切换折叠"""
        self.is_collapsed = not self.is_collapsed
        if self.is_collapsed:
            self.setVisible(False)
        else:
            self.setVisible(True)

    def _on_theme_changed(self, theme):
        """主题变更"""
        is_dark = (theme.value == "dark")

        # 滚动条样式
        if is_dark:
            scroll_style = """
                QScrollArea#sidebar_scroll {
                    border: none;
                    background-color: transparent;
                }
                QScrollArea#sidebar_scroll > QWidget > QWidget {
                    background-color: transparent;
                }
                QScrollBar:vertical {
                    background-color: transparent;
                    width: 6px;
                    border-radius: 3px;
                }
                QScrollBar::handle:vertical {
                    background-color: #3c3c3c;
                    border-radius: 3px;
                }
                QScrollBar::handle:vertical:hover {
                    background-color: #4c4c4c;
                }
            """
        else:
            scroll_style = """
                QScrollArea#sidebar_scroll {
                    border: none;
                    background-color: transparent;
                }
                QScrollArea#sidebar_scroll > QWidget > QWidget {
                    background-color: transparent;
                }
                QScrollBar:vertical {
                    background-color: transparent;
                    width: 6px;
                    border-radius: 3px;
                }
                QScrollBar::handle:vertical {
                    background-color: #d0d0d0;
                    border-radius: 3px;
                }
                QScrollBar::handle:vertical:hover {
                    background-color: #c0c0c0;
                }
            """

        self.findChild(QScrollArea,
                       "sidebar_scroll").setStyleSheet(scroll_style)

        # 更新任务列表项
        for item in self.task_items.values():
            item._update_theme_style(is_dark)
        if self.add_item:
            self.add_item._update_theme_style(is_dark)

        # 更新侧边栏项目文字颜色
        for item in self.home_items:
            item._update_theme_style(is_dark)
        for item in self.settings_items:
            item._update_theme_style(is_dark)


class SidebarItem(QPushButton):
    """侧边栏项目 - 文字背景透明"""

    clicked = Signal(str)

    def __init__(self, icon: str, text: str, item_id: str, parent=None):
        super().__init__(parent)

        self._item_id = item_id

        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        # 按钮本身背景透明
        self.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: rgba(128, 128, 128, 0.1);
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(8)

        # 图标 - 背景透明
        self.icon_label = QLabel(icon)
        self.icon_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                font-size: 14px;
            }
        """)
        layout.addWidget(self.icon_label)

        # 文字 - 背景透明
        self.text_label = QLabel(text)
        self.text_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                color: #cccccc;
                font-size: 13px;
            }
        """)
        layout.addWidget(self.text_label)

        layout.addStretch()

    def _update_theme_style(self, is_dark: bool):
        """更新主题样式"""
        if is_dark:
            text_color = "#cccccc"
            hover_bg = "rgba(255, 255, 255, 0.05)"
        else:
            text_color = "#3b3b3b"
            hover_bg = "rgba(0, 0, 0, 0.05)"

        self.text_label.setStyleSheet(f"""
            QLabel {{
                background-color: transparent;
                color: {text_color};
                font-size: 13px;
            }}
        """)

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._item_id)
            event.accept()
        else:
            super().mousePressEvent(event)
