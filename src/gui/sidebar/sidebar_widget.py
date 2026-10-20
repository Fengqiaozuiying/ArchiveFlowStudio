# src/gui/sidebar/sidebar_widget.py
"""
侧边栏 - 任务操作栏 + 分割线 + 任务列表
"""

from typing import Optional, Dict, List

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QSizePolicy, QFrame, QPushButton,
                               QMessageBox)
from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import QFont

from ...models.task import TaskInfo
from ...models.enums import TaskStatus
from ...controllers.task_controller import TaskController
from .task_list_item import TaskListItem
from .task_action_bar import TaskActionBar
from ...core.core_Modules import ModuleRegistry


class SidebarWidget(QWidget):
    """侧边栏 - 支持主页/设置/模块/任务模式"""

    # 信号
    task_selected = Signal(str)
    new_task_selected = Signal(str)
    task_add_requested = Signal()
    task_delete_requested = Signal(str)
    task_run_requested = Signal(str, str)
    task_stop_requested = Signal(str)
    task_pause_requested = Signal(str)
    task_resume_requested = Signal(str)
    task_cancel_pause_requested = Signal(str)
    sidebar_item_clicked = Signal(str)
    status_message_requested = Signal(str, str)
    task_name_confirmed = Signal(str)

    # 模式常量
    MODE_HOME = "home"
    MODE_SETTINGS = "settings"
    MODE_TASKS = "tasks"
    MODE_MODULES = "modules"

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_controller = task_controller
        self.task_items: Dict[str, TaskListItem] = {}
        self.home_items: List[SidebarItem] = []
        self.settings_items: List[SidebarItem] = []
        self.module_items: List[SidebarItem] = []
        self.home_item: Optional[TaskListItem] = None
        self.settings_item: Optional[TaskListItem] = None
        self._current_mode = self.MODE_HOME
        self.is_collapsed = False
        self._selected_id: Optional[str] = None
        self._selected_task: Optional[TaskInfo] = None
        self._editing_task_id: Optional[str] = None
        self._is_dark = True

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._setup_ui()
        self._connect_signals()
        self._load_tasks()

        self.set_mode(self.MODE_HOME)

        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        """设置UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ===== 任务操作栏 =====
        self.action_bar = TaskActionBar()
        self.action_bar.add_clicked.connect(self._on_add_clicked)
        self.action_bar.delete_clicked.connect(self._on_delete_clicked)
        self.action_bar.run_once_clicked.connect(self._on_run_once_btn_clicked)
        self.action_bar.run_loop_clicked.connect(
            lambda: self._on_run_clicked("loop"))
        self.action_bar.stop_clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.action_bar)

        # ===== 分割线 =====
        self.divider = QFrame()
        self.divider.setFrameShape(QFrame.HLine)
        self.divider.setFrameShadow(QFrame.Sunken)
        self.divider.setStyleSheet("""
            QFrame {
                background-color: #3c3c3c;
                max-height: 1px;
                margin: 0px 8px;
            }
        """)
        layout.addWidget(self.divider)

        # ===== 滚动区域 (任务列表) =====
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

        # 内容容器
        self.content_widget = QWidget()
        self.content_widget.setObjectName("sidebar_content")
        self.content_widget.setStyleSheet("""
            QWidget#sidebar_content {
                background-color: transparent;
            }
        """)
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 8, 0, 8)
        self.content_layout.setSpacing(2)

        scroll.setWidget(self.content_widget)
        layout.addWidget(scroll)

    def _connect_signals(self):
        """连接信号"""
        self.task_controller.task_added.connect(self._on_task_added)
        self.task_controller.task_removed.connect(self._on_task_removed)
        self.task_controller.task_status_changed.connect(
            self._on_task_status_changed)
        self.task_controller.countdown_tick.connect(self._on_countdown_tick)

    def _load_tasks(self):
        """加载任务列表"""
        self._clear_task_items()

        self._create_home_items()
        self._create_settings_items()
        self._create_module_items()

        for task_id, task in self.task_controller.get_all_tasks().items():
            self._add_task_item(task_id, task)

        self.content_layout.addStretch()

    def _create_home_items(self):
        """创建主页侧边栏项"""
        items = [
            ("🏠", self.tr("欢迎"), "welcome"),
            ("📊", self.tr("总览"), "overview"),
            ("❓", self.tr("帮助"), "help"),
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
            ("🎨", self.tr("主题"), "theme"),
            ("🌐", self.tr("语言"), "language"),
            ("⏰", self.tr("定时"), "schedule"),
        ]

        for icon, text, item_id in items:
            btn = SidebarItem(icon, text, item_id)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.settings_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def _create_module_items(self):
        """创建已发现模块侧边栏项"""
        overview = SidebarItem("☷", self.tr("模块总览"), "module_overview")
        overview.clicked.connect(self._on_sidebar_item_clicked)
        self.module_items.append(overview)
        self.content_layout.addWidget(overview)
        overview.setVisible(False)

        registry = ModuleRegistry()
        for module in registry.discover():
            btn = SidebarItem("●", module.display_name, module.name)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.module_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def set_mode(self, mode: str):
        """切换侧边栏模式"""
        self._current_mode = mode

        for item in self.home_items:
            item.setVisible(False)
        for item in self.settings_items:
            item.setVisible(False)
        for item in self.module_items:
            item.setVisible(False)
        for item in self.task_items.values():
            item.setVisible(False)
        self.action_bar.setVisible(False)
        self.divider.setVisible(False)

        if mode == self.MODE_HOME:
            for item in self.home_items:
                item.setVisible(True)
        elif mode == self.MODE_SETTINGS:
            for item in self.settings_items:
                item.setVisible(True)
        elif mode == self.MODE_MODULES:
            for item in self.module_items:
                item.setVisible(True)
        elif mode == self.MODE_TASKS:
            for item in self.task_items.values():
                item.setVisible(True)
            self.action_bar.setVisible(True)
            self.divider.setVisible(True)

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
        """添加任务项 - 添加到列表末尾"""
        item = TaskListItem(icon_name="idle",
                            title=task.config.task_name,
                            status=task.status.value,
                            task_id=task_id)
        item._status = task.status
        item.set_task_status(task.status)
        item.clicked.connect(lambda: self._on_task_clicked(task_id))
        item.icon_clicked.connect(self._on_sidebar_icon_clicked)
        item.edit_finish_requested.connect(self._finish_editing)
        item.edit_focus_lost.connect(self._finish_editing)
        item.edit_cancel_requested.connect(self._cancel_editing)
        self.task_items[task_id] = item

        task_count = len(self.task_items)
        index = min(task_count - 1, self.content_layout.count() - 1)
        if index < 0:
            index = 0
        self.content_layout.insertWidget(index, item)

        if self._current_mode == self.MODE_TASKS:
            item.setVisible(True)
        else:
            item.setVisible(False)

    def _on_task_added(self, task_id: str):
        """任务添加回调"""
        task = self.task_controller.get_task(task_id)
        if task:
            self._add_task_item(task_id, task)
            self._select_item(task_id)
            self.task_selected.emit(task_id)

    def _on_task_removed(self, task_id: str):
        """任务移除回调"""
        if task_id in self.task_items:
            item = self.task_items[task_id]
            self.content_layout.removeWidget(item)
            item.deleteLater()
            del self.task_items[task_id]

        if self._selected_id == task_id:
            self._selected_id = None
            self._selected_task = None
            self.action_bar.set_task_selected(False)

        if self._editing_task_id == task_id:
            self._editing_task_id = None

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        """任务状态变化回调"""
        if task_id in self.task_items:
            self.task_items[task_id].set_task_status(status)
            if self._selected_id == task_id:
                self._update_action_bar_state()

    def _on_countdown_tick(self, task_id: str, remaining: int):
        """倒计时每秒 tick"""
        if task_id in self.task_items:
            self.task_items[task_id].set_countdown(remaining)

    def _on_sidebar_icon_clicked(self):
        """侧边栏任务图标点击 → 由当前状态决定行为"""
        if self._selected_id is None:
            return
        task = self.task_controller.get_task(self._selected_id)
        if not task:
            return
        s = task.status
        if s == TaskStatus.RUNNING:
            self.task_pause_requested.emit(self._selected_id)
        elif s == TaskStatus.PAUSING:
            self.task_cancel_pause_requested.emit(self._selected_id)
        elif s == TaskStatus.WAITING_RESUME:
            self.task_resume_requested.emit(self._selected_id)
        elif s in (TaskStatus.IDLE, TaskStatus.COMPLETED, TaskStatus.FAILED,
                   TaskStatus.INTERRUPTED):
            self.task_run_requested.emit(self._selected_id, "once")
        elif s == TaskStatus.COUNTDOWN:
            self.task_run_requested.emit(self._selected_id, "now")
        elif s in (TaskStatus.STOPPING, TaskStatus.PENDING):
            self.task_stop_requested.emit(self._selected_id)

    def _on_icon_clicked(self):
        self.toggle_collapse()

    def _on_task_clicked(self, task_id: str):
        """任务点击回调"""
        if self._editing_task_id:
            self._finish_editing()
        self._select_item(task_id)
        self.task_selected.emit(task_id)

    def _on_add_clicked(self):
        """新建按钮点击 - 创建新任务并进入编辑"""
        # 如果有正在编辑的任务，先提交
        if self._editing_task_id:
            self._finish_editing()

        # 创建新任务
        from ...models.task import TaskConfig
        modules = {}
        module_order = []
        registry = ModuleRegistry()
        registry.discover()
        for module in registry.modules():
            values = {
                setting.key: setting.default
                for setting in module.settings
            }
            values["enabled"] = True
            modules[module.name] = values
            module_order.append(module.name)

        config = TaskConfig(task_name=self._next_default_task_name(),
                            directory="",
                            modules=modules,
                            module_order=module_order)
        task_id = self.task_controller.add_task(config)

        # 设置编辑标记
        self._editing_task_id = task_id

        # 选中任务并切换到设置页
        self._select_item(task_id)
        # 使content_widget切换到新任务设置
        self.new_task_selected.emit(task_id)

        # 启动任务项编辑
        if task_id in self.task_items:
            self.task_items[task_id].start_editing()

    def _next_default_task_name(self) -> str:
        """生成不重复的新建任务默认名称"""
        existing_names = {
            task.config.task_name
            for task in self.task_controller.get_all_tasks().values()
        }
        index = 1
        while self.tr("新建任务%1", index) in existing_names:
            index += 1
        return self.tr("新建任务%1", index)

    def _finish_editing(self):
        """完成编辑 - 提交当前编辑的任务名称"""
        if not self._editing_task_id:
            return

        item = self.task_items.get(self._editing_task_id)
        if item:
            name = item.get_edit_text().strip()
            if not name:
                name = self.tr("新建任务")

            # 检查重名
            existing_names = [
                task.config.task_name
                for tid, task in self.task_controller.get_all_tasks().items()
                if tid != self._editing_task_id
            ]
            if name in existing_names:
                item.show_edit_error(self.tr("任务名称已存在"))
                self.status_message_requested.emit(self.tr("新建名称重复：%1", name),
                                                   "#e74c3c")
                return

            # 更新任务名称
            task = self.task_controller.get_task(self._editing_task_id)
            if task:
                task.config.task_name = name
                item.finish_editing(name)
                self.task_name_confirmed.emit(self._editing_task_id)

        self._editing_task_id = None

    def _cancel_editing(self):
        """取消编辑 - 删除任务"""
        if self._editing_task_id:
            self.task_controller.remove_task(self._editing_task_id)
            self._editing_task_id = None

    def _on_delete_clicked(self):
        """删除按钮点击"""
        # 如果有正在编辑的任务，取消编辑
        if self._editing_task_id:
            self._cancel_editing()
            return

        if self._selected_id is None:
            return

        task = self.task_controller.get_task(self._selected_id)
        if not task:
            return

        if task.status.is_active():
            QMessageBox.warning(
                self, self.tr("无法删除"),
                self.tr("任务 '%1' 正在运行，请先停止任务后再删除。", task.config.task_name))
            return

        reply = QMessageBox.question(
            self, self.tr("确认删除"),
            self.tr("确定要删除任务 '%1' 吗？", task.config.task_name),
            QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.task_controller.remove_task(self._selected_id)
            self._selected_id = None
            self._selected_task = None
            self.action_bar.set_task_selected(False)

    def _on_run_clicked(self, mode: str):
        """执行按钮点击"""
        if self._selected_id is None:
            return
        self.task_run_requested.emit(self._selected_id, mode)

    def _on_stop_clicked(self):
        """停止按钮点击"""
        if self._selected_id is None:
            return
        self.task_stop_requested.emit(self._selected_id)

    def _on_run_once_btn_clicked(self):
        """run_once_btn 点击 → 根据当前状态决定行为"""
        if self._selected_id is None:
            return
        task = self.task_controller.get_task(self._selected_id)
        if not task:
            return
        s = task.status

        if s == TaskStatus.RUNNING:
            self.task_pause_requested.emit(self._selected_id)
        elif s == TaskStatus.PAUSING:
            self.task_cancel_pause_requested.emit(self._selected_id)
        elif s == TaskStatus.WAITING_RESUME:
            # 等待中 → 继续执行
            self.task_resume_requested.emit(self._selected_id)
        elif s == TaskStatus.COUNTDOWN:
            # 倒计时中 → 立即执行
            self.task_run_requested.emit(self._selected_id, "now")
        elif s.can_start_once():
            # 其他可启动状态 → 单次运行
            self.task_run_requested.emit(self._selected_id, "once")

    def _select_item(self, item_id: Optional[str]):
        """选中项目"""
        self._selected_id = item_id

        if self.home_item:
            self.home_item.set_selected(False)
        if self.settings_item:
            self.settings_item.set_selected(False)
        for item in self.task_items.values():
            item.set_selected(False)
        for item in self.module_items:
            item.set_selected(False)

        if item_id and item_id in self.task_items:
            self.task_items[item_id].set_selected(True)
            self._selected_task = self.task_controller.get_task(item_id)
            self.action_bar.set_task_selected(True)
            self._update_action_bar_state()
        else:
            self._selected_task = None
            self.action_bar.set_task_selected(False)

        for item in self.module_items:
            if item.property("item_id") == item_id:
                item.set_selected(True)

    def _update_action_bar_state(self):
        """根据当前选中任务状态更新操作栏按钮"""
        if not self._selected_task:
            self.action_bar.set_task_selected(False)
            return
        task = self._selected_task
        s = task.status

        self.action_bar.set_task_selected(True)

        # run_loop 按钮: 空闲+终态可点击
        self.action_bar.run_loop_btn.setEnabled(s.can_start_loop())
        # stop 按钮
        self.action_bar.stop_btn.setEnabled(s.can_stop())
        self.action_bar.delete_btn.setEnabled(s.is_idle())

        # run_once_btn 根据状态切换图标和功能
        # 参考:
        #   IDLE / COMPLETED / FAILED / INTERRUPTED → MODE_RUN 绿色三角 "单次运行"
        #   COUNTDOWN                                → MODE_RUN 绿色三角 "立即执行"
        #   RUNNING                                  → MODE_PAUSE 黄色双竖 "暂停"
        #   PAUSING                                  → MODE_PAUSE 黄色双竖闪烁 "暂停"
        #   WAITING_RESUME                           → MODE_RESUME 绿色三角 "继续"
        #   STOPPING                                 → MODE_PAUSE 黄色双竖但禁用

        mode = TaskActionBar.MODE_RUN
        if s == TaskStatus.RUNNING:
            mode = TaskActionBar.MODE_PAUSE
        elif s == TaskStatus.PAUSING:
            mode = TaskActionBar.MODE_PAUSE
        elif s == TaskStatus.WAITING_RESUME:
            mode = TaskActionBar.MODE_RESUME
        elif s == TaskStatus.STOPPING:
            mode = TaskActionBar.MODE_PAUSE

        self.action_bar.set_run_btn_mode(mode)

        # run_once_btn 是否可点击
        if mode == TaskActionBar.MODE_PAUSE:
            # RUNNING 时可以暂停, PAUSING 时可以取消暂停请求
            self.action_bar.run_once_btn.setEnabled(s in (TaskStatus.RUNNING,
                                                          TaskStatus.PAUSING))
        elif mode == TaskActionBar.MODE_RESUME:
            self.action_bar.run_once_btn.setEnabled(True)
        else:
            self.action_bar.run_once_btn.setEnabled(
                s.can_start_once() or s == TaskStatus.COUNTDOWN)

        # 闪烁效果
        self.action_bar.stop_blink()
        if s == TaskStatus.PAUSING:
            self.action_bar.start_run_btn_blink()
        elif s == TaskStatus.STOPPING:
            self.action_bar.start_stop_blink()

        # run_loop tooltip
        self.action_bar.run_loop_btn.setToolTip(
            self.tr("循环运行中")
            if task.loop_enabled and s != TaskStatus.IDLE else self.tr("循环运行"))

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
        self._is_dark = is_dark

        # 分割线颜色
        if is_dark:
            divider_color = "#3c3c3c"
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
            divider_color = "#d0d0d0"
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

        # 更新分割线
        self.divider.setStyleSheet(f"""
            QFrame {{
                background-color: {divider_color};
                max-height: 1px;
                margin: 0px 8px;
            }}
        """)

        self.findChild(QScrollArea,
                       "sidebar_scroll").setStyleSheet(scroll_style)

        for item in self.task_items.values():
            item._update_theme_style(is_dark)

        for item in self.home_items:
            item._update_theme_style(is_dark)
        for item in self.settings_items:
            item._update_theme_style(is_dark)
        for item in self.module_items:
            item._update_theme_style(is_dark)

    def select_task(self, task_id: str):
        """导航窗格选中任务 (外部调用)"""
        self._select_item(task_id)

    def select_home(self):
        """导航窗格选中主页 (外部调用)"""
        self._select_item("home")

    def select_settings(self):
        """导航窗格选中设置 (外部调用)"""
        self._select_item("settings")

    def select_module_overview(self):
        """导航窗格默认定位模块总览 (外部调用)"""
        self._select_item("module_overview")

    def select_module(self, module_name: str):
        """导航窗格选中指定模块 (外部调用)"""
        self._select_item(module_name)

    def _retranslate(self):
        home_texts = [
            self.tr("欢迎"),
            self.tr("总览"),
            self.tr("帮助"),
        ]
        for item, text in zip(self.home_items, home_texts):
            item.set_text(text)

        settings_texts = [
            self.tr("主题"),
            self.tr("语言"),
            self.tr("定时"),
        ]
        for item, text in zip(self.settings_items, settings_texts):
            item.set_text(text)

        if self.module_items:
            self.module_items[0].set_text(self.tr("模块总览"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()


class SidebarItem(QPushButton):
    """侧边栏项目"""

    clicked = Signal(str)

    def __init__(self, icon: str, text: str, item_id: str, parent=None):
        super().__init__(parent)

        self._item_id = item_id
        self.setProperty("item_id", item_id)
        self._selected = False

        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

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

        self.icon_label = QLabel(icon)
        self.icon_label.setStyleSheet("""
            QLabel {
                background-color: transparent;
                font-size: 14px;
            }
        """)
        layout.addWidget(self.icon_label)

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

        selected_color = "#ffffff" if is_dark else "#1e1e1e"
        text_color = selected_color if self._selected else text_color
        selected_bg = ("rgba(0, 122, 204, 0.3)"
                       if is_dark else "rgba(0, 122, 204, 0.2)")

        self.text_label.setStyleSheet(f"""
            QLabel {{
                background-color: transparent;
                color: {text_color};
                font-size: 13px;
            }}
        """)

        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {selected_bg if self._selected else 'transparent'};
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
            }}
        """)

    def set_selected(self, selected: bool):
        """设置侧边栏项目选中状态"""
        self._selected = selected
        from ..theme import get_theme_manager
        self._update_theme_style(
            get_theme_manager().current_theme.value == "dark")

    def set_text(self, text: str):
        self.text_label.setText(text)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._item_id)
            event.accept()
        else:
            super().mousePressEvent(event)
