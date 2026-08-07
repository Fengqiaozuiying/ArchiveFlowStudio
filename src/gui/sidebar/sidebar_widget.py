# src/gui/sidebar/sidebar_widget.py
"""
侧边栏主组件 - 标题行仅显示，图标点击切换
"""

from typing import Optional, Dict

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QScrollArea, QLabel,
                               QSizePolicy, QFrame)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont

from ...models.task import TaskInfo, TaskStatus
from ...controllers.task_controller import TaskController
from .task_list_item import TaskListItem
from .add_task_item import AddTaskItem


class SidebarWidget(QWidget):
    """侧边栏主组件"""

    task_selected = Signal(str)  # task_id
    task_add_requested = Signal()  # 请求添加任务
    home_selected = Signal()  # 主页被选中
    settings_selected = Signal()  # 设置被选中
    toggle_collapse = Signal(bool)  # 折叠/展开切换

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_controller = task_controller
        self.task_items: Dict[str, TaskListItem] = {}
        self.add_item: Optional[AddTaskItem] = None
        self.home_item: Optional[TaskListItem] = None
        self.settings_item: Optional[TaskListItem] = None
        self.is_collapsed = False
        self._selected_id: Optional[str] = None
        self._editing_task_id: Optional[str] = None

        self._setup_ui()
        self._connect_signals()
        self._load_tasks()

    def _setup_ui(self):
        """设置UI - 标题行仅显示，不可点击"""
        self.setMinimumWidth(220)
        self.setMaximumWidth(320)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 标题栏 - 仅显示 "≡ Auto Archive Manager"，不可点击切换
        self.title_widget = QWidget()
        self.title_widget.setFixedHeight(36)
        self.title_widget.setObjectName("sidebar_title")
        self.title_widget.setStyleSheet("""
            QWidget#sidebar_title {
                background-color: #2c2c2c;
                border-bottom: 1px solid #3c3c3c;
            }
        """)
        title_layout = QVBoxLayout(self.title_widget)
        title_layout.setContentsMargins(10, 0, 10, 0)

        self.title_label = QLabel("≡ Auto Archive Manager")
        self.title_label.setStyleSheet("""
            QLabel {
                color: #cccccc;
                font-size: 13px;
                font-weight: bold;
            }
        """)
        # 不可点击切换 - 不设置 mousePressEvent
        title_layout.addWidget(self.title_label)

        layout.addWidget(self.title_widget)

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: #252526;
                border: none;
            }
            QScrollArea > QWidget > QWidget {
                background-color: #252526;
            }
            QScrollBar:vertical {
                background-color: #252526;
                width: 8px;
            }
            QScrollBar::handle:vertical {
                background-color: #3c3c3c;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #4c4c4c;
            }
        """)

        # 内容容器
        self.content_widget = QWidget()
        self.content_widget.setObjectName("sidebar_content")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 4, 0, 4)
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

        # 添加首页 - 图标点击切换侧边栏
        self.home_item = self._create_home_item()
        self.content_layout.addWidget(self.home_item)
        self.home_item.set_selected(True)
        self._selected_id = "home"

        # 添加任务
        for task_id, task in self.task_controller.get_all_tasks().items():
            self._add_task_item(task_id, task)

        # 添加"添加任务"项
        self.add_item = AddTaskItem()
        self.add_item.add_requested.connect(self._on_add_requested)
        self.add_item.task_name_submitted.connect(self._on_task_name_submitted)
        self.add_item.editing_canceled.connect(self._on_editing_canceled)
        self.content_layout.addWidget(self.add_item)

        # 添加弹性空间
        self.content_layout.addStretch()

    def _create_home_item(self) -> TaskListItem:
        """创建首页项 - 图标点击切换侧边栏"""
        item = TaskListItem(icon="🏠",
                            title="主页",
                            status="home",
                            is_home=True,
                            is_icon_clickable=True)
        item.clicked.connect(self._on_home_clicked)
        item.icon_clicked.connect(self._on_icon_clicked)
        return item

    def _create_settings_item(self) -> TaskListItem:
        """创建设置项 - 图标点击切换侧边栏"""
        item = TaskListItem(icon="⚙️",
                            title="设置",
                            status="settings",
                            is_settings=True,
                            is_icon_clickable=True)
        item.clicked.connect(self._on_settings_clicked)
        item.icon_clicked.connect(self._on_icon_clicked)
        return item

    def _clear_task_items(self):
        """清空任务项"""
        items_to_remove = []
        for i in range(self.content_layout.count()):
            widget = self.content_layout.itemAt(i).widget()
            if widget and isinstance(widget, TaskListItem):
                if not widget.is_home and not widget.is_settings:
                    items_to_remove.append(widget)

        for widget in items_to_remove:
            self.content_layout.removeWidget(widget)
            widget.deleteLater()

        self.task_items.clear()

    def _add_task_item(self, task_id: str, task: TaskInfo):
        """添加任务项 - 图标点击切换侧边栏"""
        item = TaskListItem(icon=task.status.icon(),
                            title=task.config.task_name,
                            status=task.status.value,
                            task_id=task_id,
                            is_icon_clickable=True)
        item.clicked.connect(lambda: self._on_task_clicked(task_id))
        item.icon_clicked.connect(self._on_icon_clicked)
        self.task_items[task_id] = item

        index = self.content_layout.count() - 1
        self.content_layout.insertWidget(index, item)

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
        self._select_item(task_id)
        self.task_selected.emit(task_id)

    def _on_home_clicked(self):
        """首页点击回调"""
        self._select_item("home")
        self.home_selected.emit()

    def _on_settings_clicked(self):
        """设置点击回调"""
        if not self.settings_item:
            self.settings_item = self._create_settings_item()
            index = 1
            self.content_layout.insertWidget(index, self.settings_item)

        self._select_item("settings")
        self.settings_selected.emit()

    def _on_icon_clicked(self):
        """图标点击 - 切换折叠模式"""
        self.toggle_collapse_mode()

    def _on_add_requested(self):
        """添加任务请求回调"""
        if self._editing_task_id:
            self._cancel_editing()

        self.add_item.start_editing()
        self.task_add_requested.emit()

    def _on_task_name_submitted(self, name: str):
        """任务名称提交回调"""
        existing_names = [
            task.config.task_name
            for task in self.task_controller.get_all_tasks().values()
        ]
        if name in existing_names:
            self.add_item.show_error("任务名称已存在")
            return

        from ...models.task import TaskConfig
        config = TaskConfig(task_name=name, machine_index=0, directory="")
        task_id = self.task_controller.add_task(config)
        self.add_item.reset()

        self._select_item(task_id)
        self.task_selected.emit(task_id)

    def _on_editing_canceled(self):
        """编辑取消回调"""
        self.add_item.reset()

    def _cancel_editing(self):
        """取消编辑状态"""
        if self.add_item:
            self.add_item.reset()

    def toggle_collapse_mode(self):
        """切换折叠模式 - 由图标点击触发"""
        self.is_collapsed = not self.is_collapsed
        if self.is_collapsed:
            self.setMaximumWidth(50)
            self.setMinimumWidth(50)
            self.title_label.setText("≡")
            self._set_items_text_visible(False)
        else:
            self.setMinimumWidth(220)
            self.setMaximumWidth(320)
            self.title_label.setText("≡ Auto Archive Manager")
            self._set_items_text_visible(True)

        self.toggle_collapse.emit(self.is_collapsed)

    def _set_items_text_visible(self, visible: bool):
        """设置所有项的文本可见性"""
        for item in self.task_items.values():
            item.set_text_visible(visible)
        if self.home_item:
            self.home_item.set_text_visible(visible)
        if self.settings_item:
            self.settings_item.set_text_visible(visible)
        if self.add_item:
            self.add_item.set_text_visible(visible)

    def _select_item(self, item_id: str):
        """选中项目"""
        self._selected_id = item_id

        if self.home_item:
            self.home_item.set_selected(False)
        if self.settings_item:
            self.settings_item.set_selected(False)
        for item in self.task_items.values():
            item.set_selected(False)

        if item_id == "home" and self.home_item:
            self.home_item.set_selected(True)
        elif item_id == "settings" and self.settings_item:
            self.settings_item.set_selected(True)
        elif item_id in self.task_items:
            self.task_items[item_id].set_selected(True)

    def select_task(self, task_id: str):
        """选中任务 (外部调用)"""
        self._select_item(task_id)

    def select_home(self):
        """选中主页 (外部调用)"""
        self._select_item("home")

    def select_settings(self):
        """选中设置 (外部调用)"""
        self._select_item("settings")

    def add_task_item(self, task_id: str, task: TaskInfo):
        """添加任务项 (外部调用)"""
        self._add_task_item(task_id, task)
