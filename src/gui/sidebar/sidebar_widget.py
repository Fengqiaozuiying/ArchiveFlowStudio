import random
from typing import Optional, Dict, List

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QScrollArea,
                               QLabel, QSizePolicy, QFrame, QPushButton,
                               QMessageBox, QInputDialog, QFileDialog,
                               QGraphicsOpacityEffect)
from PySide6.QtCore import Qt, Signal, QSize, QEvent, QPoint, QMimeData
from PySide6.QtGui import QDrag, QDragEnterEvent, QDropEvent, QMovie

from ...models.task import TaskInfo
from ...models.enums import TaskStatus
from ...models.group import TaskGroup, DEFAULT_GROUP_ID
from ...controllers.task_controller import TaskController
from .task_list_item import TaskListItem
from .task_group_item import TaskGroupItem
from .task_action_bar import TaskActionBar
from ...core.core_Modules import ModuleRegistry
from ..styles import apply_style
from ..widgets.rounded_menu import RoundedMenu
from ..dialogs.message_dialog import (show_question, show_info, show_warning,
                                      show_error, show_success)
from ..dialogs.task_conflict_dialog import TaskConflictDialog
from ...utils.theme_palette import current_colors


class _DnDHelper:
    MIME_TASK = "application/x-sidebar-task-id"
    MIME_GROUP = "application/x-sidebar-group-id"

    @staticmethod
    def make_drag(widget: QWidget,
                  mime_task: str | None = None,
                  mime_group: str | None = None):
        drag = QDrag(widget)
        mime = QMimeData()
        if mime_task:
            mime.setData(_DnDHelper.MIME_TASK, mime_task.encode())
        if mime_group:
            mime.setData(_DnDHelper.MIME_GROUP, mime_group.encode())
        drag.setMimeData(mime)
        from PySide6.QtGui import QPixmap
        pix = QPixmap(widget.size())
        widget.render(pix)
        drag.setPixmap(pix)
        drag.exec(Qt.MoveAction)


class SidebarWidget(QWidget):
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

    MODE_HOME = "home"
    MODE_SETTINGS = "settings"
    MODE_TASKS = "tasks"
    MODE_MODULES = "modules"
    MODE_INFO = "info"

    def __init__(self, task_controller: TaskController, parent=None):
        super().__init__(parent)

        self.task_controller = task_controller
        self.task_items: Dict[str, TaskListItem] = {}
        self.group_items: Dict[str, TaskGroupItem] = {}
        self.home_items: List[SidebarItem] = []
        self.settings_items: List[SidebarItem] = []
        self.info_items: List[SidebarItem] = []
        self.module_items: List[SidebarItem] = []
        self.home_item: Optional[TaskListItem] = None
        self.settings_item: Optional[TaskListItem] = None
        self._current_mode = self.MODE_HOME
        self.is_collapsed = False
        self._selected_id: Optional[str] = None
        self._selected_kind: Optional[str] = None
        self._selected_task: Optional[TaskInfo] = None
        self._selected_group_id: Optional[str] = None
        self._editing_task_id: Optional[str] = None
        self._is_dark = True

        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAcceptDrops(True)

        self._setup_ui()
        self._connect_signals()
        self._load_tasks()

        self.set_mode(self.MODE_HOME)

        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

    # ================================================================
    # UI Setup
    # ================================================================

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        from ...utils.path_utils import get_icons_dir
        icons_dir = get_icons_dir() / "Yingest"
        gif_candidates = list(icons_dir.glob("*.gif"))
        gif_path = random.choice(
            gif_candidates
        ) if gif_candidates else icons_dir / "Logo-Yingest.gif"
        self.logo_label = QLabel(self)
        self.logo_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.logo_label.setAttribute(Qt.WA_NoSystemBackground)
        self.logo_label.setStyleSheet("background: transparent;")
        self.logo_label.setAlignment(Qt.AlignCenter)
        self.logo_label.setFixedSize(100, 100)
        self.logo_opacity = QGraphicsOpacityEffect(self.logo_label)
        self.logo_opacity.setOpacity(0.5 if self._is_dark else 0.7)
        self.logo_label.setGraphicsEffect(self.logo_opacity)
        if gif_path.exists():
            self.logo_movie = QMovie(str(gif_path))
            self.logo_movie.setScaledSize(QSize(100, 100))
            self.logo_label.setMovie(self.logo_movie)
            self.logo_movie.start()
        self.logo_label.lower()

        self.action_bar = TaskActionBar()
        self.action_bar.add_clicked.connect(self._on_add_clicked)
        self.action_bar.clone_clicked.connect(self._on_clone_clicked)
        self.action_bar.delete_clicked.connect(self._on_delete_clicked)
        self.action_bar.run_once_clicked.connect(self._on_run_once_btn_clicked)
        self.action_bar.run_clicked.connect(self._on_run_btn_clicked)
        self.action_bar.stop_clicked.connect(self._on_stop_clicked)
        layout.addWidget(self.action_bar)

        self.divider = QFrame()
        self.divider.setObjectName("sidebar_divider")
        self.divider.setFrameShape(QFrame.HLine)
        self.divider.setFrameShadow(QFrame.Sunken)
        layout.addWidget(self.divider)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.viewport().setAttribute(Qt.WA_NoSystemBackground)
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setObjectName("sidebar_scroll")

        self.content_widget = QWidget()
        self.content_widget.setObjectName("sidebar_content")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 8, 0, 8)
        self.content_layout.setSpacing(2)

        scroll.setWidget(self.content_widget)
        layout.addWidget(scroll)

        # 侧边栏空白区域上下文菜单
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(
            lambda pos: self._show_blank_context_menu(self.mapToGlobal(pos)))
        scroll.setContextMenuPolicy(Qt.CustomContextMenu)
        scroll.customContextMenuRequested.connect(
            lambda pos: self._show_blank_context_menu(scroll.mapToGlobal(pos)))
        scroll.viewport().setContextMenuPolicy(Qt.CustomContextMenu)
        scroll.viewport().customContextMenuRequested.connect(
            lambda pos: self._show_blank_context_menu(scroll.viewport().mapToGlobal(pos)))
        self.content_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.content_widget.customContextMenuRequested.connect(
            lambda pos: self._show_blank_context_menu(self.content_widget.mapToGlobal(pos)))

        self._drag_hint_widget = None

    def resizeEvent(self, event):
        super().resizeEvent(event)
        margin = 8
        x = self.width() - self.logo_label.width() - margin + 10
        y = self.height() - self.logo_label.height() - margin
        self.logo_label.move(x, y)
        self.logo_label.lower()

    def set_logo_visible(self, visible: bool):
        self.logo_label.setVisible(visible)
        if hasattr(self, 'logo_movie'):
            if visible:
                if self.logo_movie.state() != QMovie.Running:
                    self.logo_movie.start()
            else:
                self.logo_movie.stop()

    def _connect_signals(self):
        tc = self.task_controller
        tc.task_added.connect(self._on_task_added)
        tc.task_removed.connect(self._on_task_removed)
        tc.task_status_changed.connect(self._on_task_status_changed)
        tc.countdown_tick.connect(self._on_countdown_tick)
        tc.groups_changed.connect(self._on_groups_changed)
        tc.group_renamed.connect(self._on_group_renamed)
        tc.group_collapsed_changed.connect(self._on_group_collapsed_changed)

    def _load_tasks(self):
        self._clear_all_items()
        self._create_home_items()
        self._create_settings_items()
        self._create_module_items()
        self._create_info_items()
        self._rebuild_task_tree()

    def _clear_all_items(self):
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self.task_items.clear()
        self.group_items.clear()
        self.home_items.clear()
        self.settings_items.clear()
        self.module_items.clear()
        self.info_items.clear()

    def _rebuild_task_tree(self):
        self._clear_all_spacers()

        for gid in list(self.group_items.keys()):
            w = self.group_items.pop(gid)
            self.content_layout.removeWidget(w)
            w.deleteLater()
        for tid in list(self.task_items.keys()):
            w = self.task_items.pop(tid)
            self.content_layout.removeWidget(w)
            w.deleteLater()

        groups_order = list(self.task_controller.groups.keys())

        for index, gid in enumerate(groups_order):
            group = self.task_controller.groups[gid]
            is_default = (gid == DEFAULT_GROUP_ID)

            gitem = TaskGroupItem(
                group_id=gid,
                name=group.name,
                collapsed=group.collapsed,
                is_default=is_default,
            )
            gitem.set_position(index, len(groups_order))
            gitem._update_theme_style(self._is_dark)
            gitem.clicked.connect(self._on_group_clicked)
            gitem.double_clicked.connect(self._on_group_double_clicked)
            gitem.rename_requested.connect(self._rename_group_dialog)
            gitem.new_task_requested.connect(self._add_task_to_group)
            gitem.new_group_requested.connect(self._new_group_dialog)
            gitem.delete_requested.connect(self._delete_group_dialog)
            gitem.start_loop_requested.connect(self._start_group_loop)
            gitem.stop_loop_requested.connect(self._stop_group_loop)
            gitem.move_up_requested.connect(self._move_group_up)
            gitem.move_down_requested.connect(self._move_group_down)
            gitem.sort_requested.connect(self._sort_group_tasks)
            gitem.export_group_requested.connect(self._export_group_dialog)
            gitem.import_config_requested.connect(
                lambda _gid=gid: self._import_config_dialog(target_group_id=_gid))
            self.group_items[gid] = gitem
            self.content_layout.addWidget(gitem)

            if not group.collapsed:
                for tid in self.task_controller.get_task_order_in_group(gid):
                    task = self.task_controller.tasks.get(tid)
                    if task:
                        titem = TaskListItem(
                            icon_name=task.status.sidebar_icon_state(),
                            title=task.config.task_name,
                            status=task.status.value,
                            task_id=tid,
                            show_status_dot=False,
                        )
                        if task.status.is_active():
                            titem.set_runtime_seconds(int(task.duration or 0))
                        if task.status == TaskStatus.COUNTDOWN:
                            titem.set_countdown(task.countdown_remaining)
                        titem.set_indent(1)
                        titem.clicked.connect(
                            lambda _tid=tid: self._on_task_clicked(_tid))
                        titem.icon_clicked.connect(
                            self._on_sidebar_icon_clicked)
                        titem.right_clicked.connect(
                            lambda pt, _tid=tid: self._show_task_context_menu(
                                _tid, pt))
                        titem.edit_finish_requested.connect(
                            self._finish_editing)
                        titem.edit_focus_lost.connect(self._finish_editing)
                        titem.edit_cancel_requested.connect(
                            self._cancel_editing)
                        self.task_items[tid] = titem
                        self.content_layout.addWidget(titem)

            self._update_group_dots(gid)

        self.content_layout.addStretch()
        self._refresh_queue_positions()

    def _refresh_queue_positions(self):
        positions = {
            task_id: position
            for position, task_id in enumerate(
                self.task_controller.get_queued_task_ids(), 1)
        }
        for task_id, item in self.task_items.items():
            item.set_queue_position(positions.get(task_id, 0))

    def _clear_all_spacers(self):
        i = self.content_layout.count() - 1
        while i >= 0:
            item = self.content_layout.itemAt(i)
            if item and item.spacerItem():
                self.content_layout.takeAt(i)
            i -= 1

    def _update_group_dots(self, group_id: str):
        gitem = self.group_items.get(group_id)
        if not gitem:
            return
        statuses = []
        for tid in self.task_controller.get_task_order_in_group(group_id):
            task = self.task_controller.tasks.get(tid)
            if task:
                statuses.append(task.status)
        gitem.set_status_dots(statuses)

    def _update_all_group_dots(self):
        for gid in self.group_items:
            self._update_group_dots(gid)

    # ================================================================
    # Home/Settings/Modules items
    # ================================================================

    def _create_home_items(self):
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        items = [
            (loader.get_sidebar_home_icon("Dashboard", 20), self.tr("总览"),
             "overview", loader.icons_dir / "sidebar" / "home_Dashboard.svg"),
            (loader.get_sidebar_home_icon("Statistics",
                                          20), self.tr("统计"), "statistics",
             loader.icons_dir / "sidebar" / "home_Statistics.svg"),
        ]
        for icon, text, item_id, svg_path in items:
            btn = SidebarItem(icon, text, item_id)
            btn.set_icon_path(svg_path)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.home_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def _create_settings_items(self):
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        items = [
            (loader.get_sidebar_settings_icon("theme", 20), self.tr("主题"),
             "theme", loader.icons_dir / "sidebar" / "settings_theme.svg"),
            (loader.get_sidebar_settings_icon("starup", 20), self.tr("启动页"),
             "startup", loader.icons_dir / "sidebar" / "settings_starup.svg"),
            (loader.get_sidebar_settings_icon("language",
                                              20), self.tr("语言"), "language",
             loader.icons_dir / "sidebar" / "settings_language.svg"),
            (loader.get_sidebar_settings_icon("schedule",
                                              20), self.tr("定时"), "schedule",
             loader.icons_dir / "sidebar" / "settings_schedule.svg"),
            (loader.get_sidebar_settings_icon("task", 20), self.tr("任务管理"),
             "taskmanager",
             loader.icons_dir / "sidebar" / "settings_task.svg"),
            (loader.get_sidebar_settings_icon("hotkey", 20), self.tr("快捷键"),
             "shortcuts",
             loader.icons_dir / "sidebar" / "settings_hotkey.svg"),
            (loader.get_sidebar_settings_icon("adv", 20), self.tr("高级设置"),
             "advanced", loader.icons_dir / "sidebar" / "settings_adv.svg"),
        ]
        for icon, text, item_id, svg_path in items:
            btn = SidebarItem(icon, text, item_id)
            btn.set_icon_path(svg_path)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.settings_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def _create_module_items(self):
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        items = [
            (loader.get_sidebar_modules_icon("modules", 20), self.tr("已加载模块"),
             "loaded_modules",
             loader.icons_dir / "sidebar" / "modules_modules.svg"),
            (loader.get_sidebar_modules_icon("change", 20), self.tr("编辑模块"),
             "edit_modules",
             loader.icons_dir / "sidebar" / "modules_change.svg"),
            (loader.get_sidebar_modules_icon("setup", 20), self.tr("默认设置"),
             "module_defaults",
             loader.icons_dir / "sidebar" / "modules_setup.svg"),
        ]
        for icon, text, item_id, svg_path in items:
            btn = SidebarItem(icon, text, item_id)
            btn.set_icon_path(svg_path)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.module_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    def _create_info_items(self):
        from ...utils.icon_loader import get_icon_loader
        loader = get_icon_loader()
        items = [
            (loader.get_sidebar_info_icon("about", 20), self.tr("关于"), "about",
             loader.icons_dir / "sidebar" / "info_about.svg"),
            (loader.get_sidebar_info_icon("help", 20), self.tr("帮助"), "help",
             loader.icons_dir / "sidebar" / "info_help.svg"),
        ]
        for icon, text, item_id, svg_path in items:
            btn = SidebarItem(icon, text, item_id)
            btn.set_icon_path(svg_path)
            btn.clicked.connect(self._on_sidebar_item_clicked)
            self.info_items.append(btn)
            self.content_layout.addWidget(btn)
            btn.setVisible(False)

    # ================================================================
    # Mode switching
    # ================================================================

    def set_mode(self, mode: str):
        self._current_mode = mode

        for item in self.home_items:
            item.setVisible(False)
        for item in self.settings_items:
            item.setVisible(False)
        for item in self.module_items:
            item.setVisible(False)
        for item in self.info_items:
            item.setVisible(False)
        for gitem in self.group_items.values():
            gitem.setVisible(False)
        for titem in self.task_items.values():
            titem.setVisible(False)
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
        elif mode == self.MODE_INFO:
            for item in self.info_items:
                item.setVisible(True)
        elif mode == self.MODE_TASKS:
            for gitem in self.group_items.values():
                gitem.setVisible(True)
            for titem in self.task_items.values():
                titem.setVisible(True)
            self.action_bar.setVisible(True)
            self.divider.setVisible(True)

        self.content_widget.update()

    def _on_sidebar_item_clicked(self, item_id: str):
        if self._current_mode in (self.MODE_HOME, self.MODE_INFO,
                                  self.MODE_SETTINGS, self.MODE_MODULES):
            self._select_current_mode_item(item_id)
        self.sidebar_item_clicked.emit(item_id)

    # ================================================================
    # Signals from TaskController
    # ================================================================

    def _on_groups_changed(self):
        if self._current_mode == self.MODE_TASKS:
            self._rebuild_task_tree()

    def _on_group_renamed(self, group_id: str):
        group = self.task_controller.get_group(group_id)
        gitem = self.group_items.get(group_id)
        if group and gitem:
            gitem.set_name(group.name)

    def _on_group_collapsed_changed(self, group_id: str):
        group = self.task_controller.get_group(group_id)
        gitem = self.group_items.get(group_id)
        if group and gitem:
            gitem.set_collapsed(group.collapsed)
            if self._current_mode == self.MODE_TASKS:
                self._rebuild_task_tree()

    def _on_task_added(self, task_id: str):
        task = self.task_controller.get_task(task_id)
        if task:
            gid = task.config.group_id or DEFAULT_GROUP_ID
            if self._current_mode == self.MODE_TASKS:
                self._rebuild_task_tree()
            self._select_task_item(task_id)
            self.task_selected.emit(task_id)

    def _on_task_removed(self, task_id: str):
        if self._selected_kind == "task" and self._selected_id == task_id:
            self._selected_id = None
            self._selected_task = None
            self.action_bar.set_no_context()
        if self._editing_task_id == task_id:
            self._editing_task_id = None

        if self._current_mode == self.MODE_TASKS:
            self._rebuild_task_tree()
        self._update_all_group_dots()

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        titem = self.task_items.get(task_id)
        if titem:
            titem.set_task_status(status)
            task = self.task_controller.get_task(task_id)
            if task and status.is_active():
                titem.set_runtime_seconds(int(task.duration or 0))
            if self._selected_kind == "task" and self._selected_id == task_id:
                self._update_action_bar_state()
            elif self._selected_kind == "group" and self._selected_group_id:
                has_idle = self._group_has_idle_tasks(self._selected_group_id)
                has_stoppable = self._group_has_stoppable_tasks(
                    self._selected_group_id)
                self.action_bar.set_group_context(has_idle, has_stoppable)
        self._refresh_queue_positions()
        self._update_all_group_dots()

    def _on_countdown_tick(self, task_id: str, remaining: int):
        titem = self.task_items.get(task_id)
        if titem:
            titem.set_countdown(remaining)

    # ================================================================
    # Click / select handlers
    # ================================================================

    def _on_group_clicked(self, group_id: str):
        self._select_group_item(group_id)

    def _on_group_double_clicked(self, group_id: str):
        self.task_controller.toggle_group_collapsed(group_id)

    def _on_task_clicked(self, task_id: str):
        if self._editing_task_id:
            self._finish_editing()
        self._select_task_item(task_id)
        self.task_selected.emit(task_id)

    def _select_group_item(self, group_id: str):
        self._selected_id = group_id
        self._selected_kind = "group"
        self._selected_group_id = group_id
        self._selected_task = None

        has_idle = self._group_has_idle_tasks(group_id)
        has_stoppable = self._group_has_stoppable_tasks(group_id)
        self.action_bar.set_group_context(has_idle, has_stoppable)

        for gitem in self.group_items.values():
            gitem.set_selected(gitem.group_id == group_id)
        for titem in self.task_items.values():
            titem.set_selected(False)
        for item in self.home_items:
            item.set_selected(False)
        for item in self.settings_items:
            item.set_selected(False)
        for item in self.module_items:
            item.set_selected(False)
        for item in self.info_items:
            item.set_selected(False)

    def _group_has_idle_tasks(self, group_id: str) -> bool:
        for tid in self.task_controller.get_task_order_in_group(group_id):
            task = self.task_controller.get_task(tid)
            if task and task.status.can_start_loop():
                return True
        return False

    def _group_has_stoppable_tasks(self, group_id: str) -> bool:
        for tid in self.task_controller.get_task_order_in_group(group_id):
            task = self.task_controller.get_task(tid)
            if task and task.status.can_stop():
                return True
        return False

    def _select_task_item(self, task_id: str):
        self._selected_id = task_id
        self._selected_kind = "task"
        self._selected_group_id = None
        task = self.task_controller.get_task(task_id)
        self._selected_task = task

        for gitem in self.group_items.values():
            gitem.set_selected(False)
        for tid, titem in self.task_items.items():
            titem.set_selected(tid == task_id)
        for item in self.home_items:
            item.set_selected(False)
        for item in self.settings_items:
            item.set_selected(False)
        for item in self.module_items:
            item.set_selected(False)
        for item in self.info_items:
            item.set_selected(False)

        if task:
            self._selected_group_id = task.config.group_id
        self.action_bar.set_task_context(False, False)
        self._update_action_bar_state()

    # ================================================================
    # Add / delete / run (from action bar)
    # ================================================================

    def _on_add_clicked(self):
        if self._editing_task_id:
            self._finish_editing()

        target_group = DEFAULT_GROUP_ID
        if self._selected_kind == "group" and self._selected_group_id:
            target_group = self._selected_group_id
        elif self._selected_kind == "task" and self._selected_task:
            target_group = self._selected_task.config.group_id

        if not self.task_controller.tasks:
            if DEFAULT_GROUP_ID not in self.task_controller.groups:
                self.task_controller.groups[DEFAULT_GROUP_ID] = TaskGroup(
                    group_id=DEFAULT_GROUP_ID, name=self.tr("默认组"))
            self.task_controller._save_groups()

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
            saved = registry.load_default_settings(module.name)
            saved_settings = saved.get("settings", {}) if isinstance(
                saved, dict) else {}
            for key in values:
                if key in saved_settings:
                    values[key] = saved_settings[key]
            values["enabled"] = saved.get("enabled", True) if isinstance(
                saved, dict) else True
            values["on_failure"] = (saved.get("on_failure", "continue")
                                    if isinstance(saved, dict)
                                    else "continue")
            modules[module.name] = values
            module_order.append(module.name)

        config = TaskConfig(
            task_name=self._next_default_task_name(),
            directory="",
            exclude_empty_folders=True,
            modules=modules,
            module_order=module_order,
            group_id=target_group,
        )
        task_id = self.task_controller.add_task(config, group_id=target_group)

        self._editing_task_id = task_id
        self._select_task_item(task_id)
        self.new_task_selected.emit(task_id)

        if task_id in self.task_items:
            self.task_items[task_id].start_editing()

        self._update_all_group_dots()

    def _add_task_to_group(self, group_id: str):
        self._selected_group_id = group_id
        self._on_add_clicked()

    def _next_default_task_name(self) -> str:
        existing_names = {
            task.config.task_name
            for task in self.task_controller.get_all_tasks().values()
        }
        index = 1
        while self.tr("新建任务%1", index) in existing_names:
            index += 1
        return self.tr("新建任务%1", index)

    def _finish_editing(self):
        if not self._editing_task_id:
            return

        item = self.task_items.get(self._editing_task_id)
        if item:
            name = item.get_edit_text().strip()
            if not name:
                name = self.tr("新建任务")

            existing_names = [
                task.config.task_name
                for tid, task in self.task_controller.get_all_tasks().items()
                if tid != self._editing_task_id
            ]
            if name in existing_names:
                item.show_edit_error(self.tr("任务名称已存在"))
                self.status_message_requested.emit(
                    self.tr("新建名称重复：%1", name),
                    current_colors()["status_error"])
                return

            task = self.task_controller.get_task(self._editing_task_id)
            if task:
                task.config.task_name = name
                item.finish_editing(name)
                self.task_name_confirmed.emit(self._editing_task_id)

        self._editing_task_id = None

    def _cancel_editing(self):
        if self._editing_task_id:
            self.task_controller.remove_task(self._editing_task_id)
            self._editing_task_id = None

    def _on_clone_clicked(self):
        if self._selected_id is None or self._selected_kind != "task":
            return
        self._clone_task(self._selected_id)

    def _on_delete_clicked(self):
        if self._editing_task_id:
            self._cancel_editing()
            return

        if self._selected_id is None or self._selected_kind != "task":
            return

        task = self.task_controller.get_task(self._selected_id)
        if not task:
            return

        if task.status.is_active():
            QMessageBox.warning(
                self, self.tr("无法删除"),
                self.tr("任务 '%1' 正在运行，请先停止任务后再删除。", task.config.task_name))
            return

        should_delete = show_question(
            self.tr("确认删除"),
            self.tr("确定要删除任务 '%1' 吗？", task.config.task_name),
            parent=self,
            yes_text=self.tr("删除"),
            no_text=self.tr("取消"))
        if should_delete:
            self.task_controller.remove_task(self._selected_id)
            self._selected_id = None
            self._selected_task = None
            self.action_bar.set_no_context()

    def _on_run_clicked(self, mode: str):
        if self._selected_id is None or self._selected_kind != "task":
            return
        self.task_run_requested.emit(self._selected_id, mode)

    def _on_run_btn_clicked(self, context: str):
        if context == "group" and self._selected_group_id:
            self._start_group_loop(self._selected_group_id)
        elif context == "task" and self._selected_id:
            self.task_run_requested.emit(self._selected_id, "loop")

    def _on_stop_clicked(self):
        if self._selected_kind == "group" and self._selected_group_id:
            self._stop_group_all(self._selected_group_id)
        elif self._selected_kind == "task" and self._selected_id:
            self.task_stop_requested.emit(self._selected_id)

    def _stop_group_all(self, group_id: str):
        stoppable_tasks = []
        running_names = []
        for tid in self.task_controller.get_task_order_in_group(group_id):
            task = self.task_controller.get_task(tid)
            if task and task.status.can_stop():
                stoppable_tasks.append(tid)
                if task.status.is_active():
                    running_names.append(task.config.task_name)

        if not stoppable_tasks:
            return

        if running_names:
            msg = self.tr("以下任务正在运行，确定要强制停止吗？\n\n%1").arg("\n".join(
                "• " + n for n in running_names))
            should_stop = show_question(
                self.tr("确认停止"),
                msg,
                parent=self,
                yes_text=self.tr("强制停止"),
                no_text=self.tr("取消"))
            if not should_stop:
                return

        for tid in stoppable_tasks:
            self.task_controller.stop_task(tid)

    def _on_run_once_btn_clicked(self):
        if self._selected_id is None or self._selected_kind != "task":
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
        elif s == TaskStatus.COUNTDOWN:
            self.task_run_requested.emit(self._selected_id, "now")
        elif s.can_start_once():
            self.task_run_requested.emit(self._selected_id, "once")

    # ================================================================
    # Context menus
    # ================================================================

    def _show_task_context_menu(self, task_id: str, global_pos: QPoint):
        task = self.task_controller.get_task(task_id)
        if not task:
            return

        self._select_task_item(task_id)

        menu = RoundedMenu(parent=self)

        s = task.status
        can_run_once = s.can_start_once() or s == TaskStatus.COUNTDOWN
        can_loop = s.can_toggle_loop()
        can_stop = s.can_stop()
        is_active = s.is_active()

        # 上移/下移根据任务在组内的位置决定是否可用
        current_gid = task.config.group_id or DEFAULT_GROUP_ID
        order = self.task_controller.get_task_order_in_group(current_gid)
        task_index = order.index(task_id) if task_id in order else -1
        can_move_up = task_index > 0
        can_move_down = 0 <= task_index < len(order) - 1

        # 第一组：立即运行 / 开始循环 / 立即停止
        act_run = menu.addAction(self.tr("立即运行"))
        act_run.setEnabled(can_run_once and not is_active)

        act_loop = menu.addAction(self.tr("开始循环"))
        act_loop.setEnabled(can_loop and not task.loop_enabled)

        act_stop = menu.addAction(self.tr("立即停止"))
        act_stop.setEnabled(can_stop)

        menu.addSeparator()

        # 第二组：上移一行 / 下移一行 / 移动到组
        act_move_up = menu.addAction(self.tr("上移一行"))
        act_move_up.setEnabled(can_move_up)

        act_move_down = menu.addAction(self.tr("下移一行"))
        act_move_down.setEnabled(can_move_down)

        move_menu = RoundedMenu(self.tr("移动到组"), menu)
        menu.addMenu(move_menu)
        for gid, grp in self.task_controller.groups.items():
            grp_name = grp.name
            if gid == DEFAULT_GROUP_ID:
                grp_name = self.tr("默认组")
            act = move_menu.addAction(grp_name)
            if gid == current_gid:
                act.setEnabled(False)
            act.triggered.connect(lambda _checked, _gid=gid: self.
                                  _move_task_to_group(task_id, _gid))

        menu.addSeparator()

        # 第三组：重命名 / 创建副本 / 导出任务 / 删除任务
        act_rename = menu.addAction(self.tr("重命名"))
        act_clone = menu.addAction(self.tr("创建副本"))
        act_export = menu.addAction(self.tr("导出任务"))
        act_delete = menu.addAction(self.tr("删除任务"))
        act_delete.setEnabled(not is_active)

        act_run.triggered.connect(
            lambda: self.task_run_requested.emit(task_id, "once"))
        act_loop.triggered.connect(
            lambda: self.task_run_requested.emit(task_id, "loop"))
        act_stop.triggered.connect(
            lambda: self.task_stop_requested.emit(task_id))
        act_move_up.triggered.connect(
            lambda: self._move_task_in_group(task_id, -1))
        act_move_down.triggered.connect(
            lambda: self._move_task_in_group(task_id, 1))
        act_rename.triggered.connect(lambda: self._rename_task_dialog(task_id))
        act_clone.triggered.connect(lambda: self._clone_task(task_id))
        act_export.triggered.connect(lambda: self._export_task_dialog(task_id))
        act_delete.triggered.connect(lambda: self._delete_task_dialog(task_id))

        menu.exec(global_pos)

    def _move_task_in_group(self, task_id: str, direction: int):
        task = self.task_controller.get_task(task_id)
        if not task:
            return
        self.task_controller.move_task_in_group(
            task_id, task.config.group_id or DEFAULT_GROUP_ID, direction)

    def _rename_task_dialog(self, task_id: str):
        task = self.task_controller.get_task(task_id)
        if not task:
            return
        new_name, ok = QInputDialog.getText(self,
                                            self.tr("重命名任务"),
                                            self.tr("任务名称:"),
                                            text=task.config.task_name)
        if not ok or not new_name.strip():
            return
        new_name = new_name.strip()

        existing = [
            t.config.task_name
            for tid, t in self.task_controller.get_all_tasks().items()
            if tid != task_id
        ]
        if new_name in existing:
            QMessageBox.warning(self, self.tr("重命名失败"),
                                self.tr("任务名称 '%1' 已存在", new_name))
            return

        self.task_controller.rename_task(task_id, new_name)
        titem = self.task_items.get(task_id)
        if titem:
            titem.set_title(new_name)
        if self._selected_kind == "task" and self._selected_id == task_id:
            self.task_selected.emit(task_id)

    def _clone_task(self, task_id: str):
        self.task_controller.clone_task(task_id)

    def _move_task_to_group(self, task_id: str, group_id: str):
        task = self.task_controller.get_task(task_id)
        if not task:
            return
        if task.config.group_id == group_id:
            return
        self.task_controller.move_task_to_group(task_id, group_id)

    def _delete_task_dialog(self, task_id: str):
        task = self.task_controller.get_task(task_id)
        if not task:
            return
        if task.status.is_active():
            QMessageBox.warning(
                self, self.tr("无法删除"),
                self.tr("任务 '%1' 正在运行，请先停止任务后再删除。", task.config.task_name))
            return
        should_delete = show_question(
            self.tr("确认删除"),
            self.tr("确定要删除任务 '%1' 吗？", task.config.task_name),
            parent=self,
            yes_text=self.tr("删除"),
            no_text=self.tr("取消"))
        if should_delete:
            self.task_controller.remove_task(task_id)

    def _rename_group_dialog(self, group_id: str):
        group = self.task_controller.get_group(group_id)
        if not group:
            return
        new_name, ok = QInputDialog.getText(self,
                                            self.tr("重命名组"),
                                            self.tr("组名:"),
                                            text=group.name)
        if ok and new_name.strip():
            self.task_controller.rename_group(group_id, new_name.strip())

    def _new_group_dialog(self):
        name, ok = QInputDialog.getText(self,
                                        self.tr("新建组"),
                                        self.tr("组名:"),
                                        text=self.tr("新组"))
        if ok and name.strip():
            new_gid = self.task_controller.create_group(name.strip())
            self._select_group_item(new_gid)

    def _delete_group_dialog(self, group_id: str):
        group = self.task_controller.get_group(group_id)
        if not group or group_id == DEFAULT_GROUP_ID:
            return
        should_delete = show_question(
            self.tr("删除组"),
            self.tr("确定要删除组 '%1' 吗？组内任务将移至默认组。", group.name),
            parent=self,
            yes_text=self.tr("删除组"),
            no_text=self.tr("取消"))
        if should_delete:
            self.task_controller.delete_group(group_id)

    def _show_blank_context_menu(self, global_pos: QPoint):
        menu = RoundedMenu(parent=self)
        act_new_task = menu.addAction(self.tr("新建任务"))
        act_new_group = menu.addAction(self.tr("新建分组"))
        menu.addSeparator()
        act_import = menu.addAction(self.tr("导入配置..."))

        act_new_task.triggered.connect(lambda: self._add_task_to_group(DEFAULT_GROUP_ID))
        act_new_group.triggered.connect(self._new_group_dialog)
        act_import.triggered.connect(lambda: self._import_config_dialog(target_group_id=None))

        menu.exec(global_pos)

    def _export_task_dialog(self, task_id: str):
        task = self.task_controller.get_task(task_id)
        if not task:
            return
        safe_name = "".join(
            c for c in task.config.task_name
            if c not in r'\/:*?"<>|').strip() or "task"
        default_file = f"{safe_name}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("导出任务配置"),
            default_file,
            self.tr("JSON 配置文件 (*.json);;所有文件 (*.*)"),
        )
        if not file_path:
            return
        if self.task_controller.export_task(task_id, file_path):
            show_success(
                self.tr("导出成功"),
                self.tr("任务配置已成功导出至：\n%1").replace("%1", file_path),
                parent=self,
            )
        else:
            show_error(
                self.tr("导出失败"),
                self.tr("无法导出任务配置至指定路径。"),
                parent=self,
            )

    def _export_group_dialog(self, group_id: str):
        group = self.task_controller.get_group(group_id)
        if not group:
            return
        safe_name = "".join(
            c for c in group.name if c not in r'\/:*?"<>|').strip() or "group"
        default_file = f"{safe_name}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            self.tr("导出分组配置"),
            default_file,
            self.tr("JSON 配置文件 (*.json);;所有文件 (*.*)"),
        )
        if not file_path:
            return
        if self.task_controller.export_group(group_id, file_path):
            show_success(
                self.tr("导出成功"),
                self.tr("分组配置及组内任务已成功导出至：\n%1").replace("%1", file_path),
                parent=self,
            )
        else:
            show_error(
                self.tr("导出失败"),
                self.tr("无法导出分组配置至指定路径。"),
                parent=self,
            )

    def _import_config_dialog(self, target_group_id: Optional[str] = None):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("导入任务配置"),
            "",
            self.tr("JSON 配置文件 (*.json);;所有文件 (*.*)"),
        )
        if not file_path:
            return

        conflicts = self.task_controller.preview_import_conflicts(file_path)
        conflict_policy = "rename"
        if conflicts:
            chosen = TaskConflictDialog.prompt_conflict(conflicts, parent=self)
            if chosen is None:
                return
            conflict_policy = chosen

        result = self.task_controller.import_tasks_from_file(
            file_path,
            conflict_policy=conflict_policy,
            target_group_id=target_group_id,
        )

        if not result.success and not result.imported_task_ids and not result.skipped_tasks:
            err_msg = "\n".join(result.errors) if result.errors else self.tr("未能导入任何任务配置。")
            show_error(self.tr("导入失败"), err_msg, parent=self)
            return

        lines = [self.tr("成功导入 %1 个任务。").replace("%1", str(len(result.imported_task_ids)))]
        if result.renamed_tasks:
            details = ", ".join(f"{k} → {v}" for k, v in result.renamed_tasks.items())
            lines.append(self.tr("已重命名冲突任务：%1").replace("%1", details))
        if result.overwritten_tasks:
            lines.append(self.tr("已覆盖同名任务：%1").replace("%1", ", ".join(result.overwritten_tasks)))
        if result.skipped_tasks:
            lines.append(self.tr("已跳过同名任务：%1").replace("%1", ", ".join(result.skipped_tasks)))
        if result.errors:
            lines.append(self.tr("部分错误：\n%1").replace("%1", "\n".join(f"• {e}" for e in result.errors)))

        if result.invalid_path_warnings:
            lines.append("\n" + self.tr("⚠️ 路径警告（源目录在当前主机不存在，请稍后检查配置）：\n%1").replace(
                "%1", "\n".join(f"• {w}" for w in result.invalid_path_warnings)
            ))
            show_warning(self.tr("导入完成（包含警告）"), "\n".join(lines), parent=self)
        else:
            show_success(self.tr("导入成功"), "\n".join(lines), parent=self)

    def _start_group_loop(self, group_id: str):
        for tid in self.task_controller.get_task_order_in_group(group_id):
            self.task_controller.start_loop(tid)

    def _stop_group_loop(self, group_id: str):
        for tid in self.task_controller.get_task_order_in_group(group_id):
            t = self.task_controller.get_task(tid)
            if t and t.loop_enabled:
                self.task_controller.stop_loop(tid)

    def _move_group_up(self, group_id: str):
        keys = list(self.task_controller.groups.keys())
        if group_id not in keys:
            return
        idx = keys.index(group_id)
        if idx <= 0:
            return
        keys[idx], keys[idx - 1] = keys[idx - 1], keys[idx]
        self.task_controller.reorder_groups(keys)

    def _move_group_down(self, group_id: str):
        keys = list(self.task_controller.groups.keys())
        if group_id not in keys:
            return
        idx = keys.index(group_id)
        if idx >= len(keys) - 1:
            return
        keys[idx], keys[idx + 1] = keys[idx + 1], keys[idx]
        self.task_controller.reorder_groups(keys)

    def _sort_group_tasks(self, group_id: str, sort_mode: str):
        self.task_controller.sort_group_tasks(group_id, sort_mode)

    # ================================================================
    # Icon click handling (from sidebar icon in task item)
    # ================================================================

    def _on_sidebar_icon_clicked(self):
        if self._selected_id is None or self._selected_kind != "task":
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

    # ================================================================
    # Action bar state updates
    # ================================================================

    def _update_action_bar_state(self):
        if self._selected_kind != "task" or not self._selected_id:
            if self._selected_kind == "group" and self._selected_group_id:
                has_idle = self._group_has_idle_tasks(self._selected_group_id)
                has_stoppable = self._group_has_stoppable_tasks(
                    self._selected_group_id)
                self.action_bar.set_group_context(has_idle, has_stoppable)
            else:
                self.action_bar.set_no_context()
            return
        task = self.task_controller.get_task(self._selected_id)
        if not task:
            self.action_bar.set_no_context()
            return
        self._selected_task = task
        self._update_action_bar_for_task(task)

    def _update_action_bar_for_task(self, task: TaskInfo):
        s = task.status
        has_loop = (not task.loop_enabled) and s.can_toggle_loop()
        has_stoppable = s.can_stop()
        self.action_bar.set_task_context(has_loop, has_stoppable)
        self.action_bar.delete_btn.setEnabled(s.is_idle())

        mode = TaskActionBar.MODE_RUN
        if s == TaskStatus.RUNNING:
            mode = TaskActionBar.MODE_PAUSE
        elif s == TaskStatus.PAUSING:
            mode = TaskActionBar.MODE_PAUSE
        elif s == TaskStatus.WAITING_RESUME:
            mode = TaskActionBar.MODE_RESUME
        elif s == TaskStatus.STOPPING:
            mode = TaskActionBar.MODE_PAUSE

        self.action_bar.set_run_once_btn_mode(mode)

        if mode == TaskActionBar.MODE_PAUSE:
            self.action_bar.run_once_btn.setEnabled(s in (TaskStatus.RUNNING,
                                                          TaskStatus.PAUSING))
        elif mode == TaskActionBar.MODE_RESUME:
            self.action_bar.run_once_btn.setEnabled(True)
        else:
            self.action_bar.run_once_btn.setEnabled(
                s.can_start_once() or s == TaskStatus.COUNTDOWN)

        self.action_bar.stop_blink()
        if s == TaskStatus.PAUSING:
            self.action_bar.start_run_once_btn_blink()
        elif s == TaskStatus.STOPPING:
            self.action_bar.start_stop_blink()

        self.action_bar.set_run_btn_loop_mode(task.loop_enabled)

    # ================================================================
    # Collapse / drag / theme / navigation
    # ================================================================

    def toggle_collapse(self):
        self.is_collapsed = not self.is_collapsed
        self.setVisible(not self.is_collapsed)

    def _on_theme_changed(self, theme):
        """主题切换：滚动条/分隔线已由全局 QSS 管理，这里只同步依赖选中态
        的子项与 logo 透明度。"""
        self._is_dark = theme.is_dark

        if hasattr(self, 'logo_opacity'):
            self.logo_opacity.setOpacity(0.5 if self._is_dark else 0.7)

        for collection in (self.task_items, self.group_items, self.home_items,
                           self.settings_items, self.module_items,
                           self.info_items):
            items = (collection.values()
                     if isinstance(collection, dict) else collection)
            for item in items:
                item._update_theme_style(self._is_dark)

    def select_task(self, task_id: str):
        self._select_task_item(task_id)

    def select_group(self, group_id: str):
        self._select_group_item(group_id)

    @property
    def selected_id(self) -> Optional[str]:
        """当前选中的项 ID"""
        return self._selected_id

    @property
    def selected_kind(self) -> Optional[str]:
        """当前选中的项类型 ('task' | 'group' | 等)"""
        return self._selected_kind

    @property
    def selected_task_id(self) -> Optional[str]:
        """当前选中的任务 ID，未选中任务时为 None"""
        return self._selected_id if self._selected_kind == "task" else None

    @property
    def selected_group_id(self) -> Optional[str]:
        """当前选中的分组 ID，未选中分组时为 None"""
        return self._selected_id if self._selected_kind == "group" else None

    def select_home(self):
        self._select_current_mode_item("overview")

    def select_home_subpage(self, item_id: str):
        self._select_current_mode_item(item_id)

    def _select_current_mode_item(self, item_id: str):
        self._selected_id = item_id
        self._selected_kind = "home_sub"
        self._selected_group_id = None
        self._selected_task = None
        self.action_bar.set_group_context(False, False)

        for gitem in self.group_items.values():
            gitem.set_selected(False)
        for titem in self.task_items.values():
            titem.set_selected(False)

        for items in (self.home_items, self.info_items, self.settings_items,
                      self.module_items):
            for item in items:
                item.set_selected(False)

        mode_item_map = {
            self.MODE_HOME: self.home_items,
            self.MODE_INFO: self.info_items,
            self.MODE_SETTINGS: self.settings_items,
            self.MODE_MODULES: self.module_items,
        }

        current_items = mode_item_map.get(self._current_mode, [])
        for item in current_items:
            if item.property("item_id") == item_id:
                item.set_selected(True)

    def select_settings(self):
        self._select_current_mode_item("theme")

    def select_module_overview(self):
        self._select_current_mode_item("loaded_modules")

    def select_module_edit(self):
        self._select_current_mode_item("edit_modules")

    def select_module_defaults(self):
        self._select_current_mode_item("module_defaults")

    def _retranslate(self):
        home_texts = [
            self.tr("总览"),
            self.tr("统计"),
        ]
        for item, text in zip(self.home_items, home_texts):
            item.set_text(text)

        settings_texts = [
            self.tr("主题"),
            self.tr("启动页"),
            self.tr("语言"),
            self.tr("定时"),
            self.tr("任务管理"),
            self.tr("高级设置"),
        ]
        for item, text in zip(self.settings_items, settings_texts):
            item.set_text(text)

        info_texts = [
            self.tr("关于"),
            self.tr("帮助"),
        ]
        for item, text in zip(self.info_items, info_texts):
            item.set_text(text)

        module_texts = [
            self.tr("模块总览"),
            self.tr("编辑模块"),
            self.tr("默认设置"),
        ]
        for item, text in zip(self.module_items, module_texts):
            item.set_text(text)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()

    # ================================================================
    # Drag & Drop (任务拖拽排序 / 跨组移动)
    # ================================================================

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasFormat(_DnDHelper.MIME_TASK):
            event.acceptProposedAction()
        elif event.mimeData().hasFormat(_DnDHelper.MIME_GROUP):
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(_DnDHelper.MIME_TASK):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        if event.mimeData().hasFormat(_DnDHelper.MIME_TASK):
            task_id = bytes(event.mimeData().data(
                _DnDHelper.MIME_TASK)).decode()
            self._handle_task_drop(task_id, event)
            event.acceptProposedAction()

    def _handle_task_drop(self, task_id: str, event: QDropEvent):
        drop_pos = event.position().toPoint()

        target_group = None
        target_index = -1

        for gid, gitem in self.group_items.items():
            if gitem.rect().contains(
                    gitem.mapFromGlobal(
                        self.content_widget.mapToGlobal(drop_pos))):
                target_group = gid
                break

        if target_group is None:
            for tid, titem in self.task_items.items():
                if titem.rect().contains(
                        titem.mapFromGlobal(
                            self.content_widget.mapToGlobal(drop_pos))):
                    target_group = titem.task_id and (
                        self.task_controller.get_task(tid).config.group_id
                        if self.task_controller.get_task(tid) else None)
                    break

        if target_group is None:
            return

        if event.source() in self.task_items.values():
            source_task_id = None
            for tid, titem in self.task_items.items():
                if titem is event.source():
                    source_task_id = tid
                    break
            if source_task_id and source_task_id != task_id:
                src_group = (self.task_controller.get_task(
                    source_task_id).config.group_id)
                self.task_controller.move_task_to_group(
                    source_task_id, target_group)
                if src_group == target_group:
                    pass

    def startDrag(self, supportedActions):
        child = self.childAt(self.mapFromGlobal(self.cursor().pos()))
        if isinstance(child, TaskListItem) and child.task_id:
            _DnDHelper.make_drag(child, mime_task=child.task_id)


class SidebarItem(QPushButton):
    clicked = Signal(str)

    def __init__(self, icon, text: str, item_id: str, parent=None):
        super().__init__(parent)

        self._item_id = item_id
        self.setProperty("item_id", item_id)
        self._selected = False
        self._icon_obj = None

        self.setFixedHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(8)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(20, 20)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet("background: transparent;")
        layout.addWidget(self.icon_label)

        self.text_label = QLabel(text)
        layout.addWidget(self.text_label)

        layout.addStretch()

        self._apply_style()
        self._set_icon(icon)

    def _set_icon(self, icon):
        from PySide6.QtGui import QIcon as _QIcon
        if isinstance(icon, _QIcon) and not icon.isNull():
            self._icon_obj = icon
            self.icon_label.setPixmap(icon.pixmap(20, 20))
            self.icon_label.setText("")
        elif isinstance(icon, str):
            self._icon_obj = None
            self.icon_label.setText(icon)
            font = self.icon_label.font()
            font.setPointSize(12)
            self.icon_label.setFont(font)
        else:
            self._icon_obj = None
            self.icon_label.setText("")

    _IDLE_QSS = """
        QPushButton {
            background-color: transparent;
            border: none;
            border-radius: 4px;
            padding: 4px 8px;
        }
        QPushButton:hover {
            background-color: @overlay_hover@;
        }
    """

    _SELECTED_QSS = """
        QPushButton {
            background-color: @selection@;
            border: none;
            border-radius: 4px;
            padding: 4px 8px;
        }
        QPushButton:hover {
            background-color: @selection_soft@;
        }
    """

    _TEXT_QSS = """
        QLabel {
            background-color: transparent;
            color: %s;
            font-size: 13px;
        }
    """

    def _apply_style(self):
        apply_style(self,
                    self._SELECTED_QSS if self._selected else self._IDLE_QSS)
        apply_style(
            self.text_label, self._TEXT_QSS %
            ("@selection_text@" if self._selected else "@text@"))

    def _update_theme_style(self, is_dark: bool = None):
        """重刷选中态与图标颜色（is_dark 参数为兼容旧调用保留）。"""
        self._apply_style()
        self._refresh_icon_pixmap()

    def _refresh_icon_pixmap(self):
        if self._icon_obj is None:
            return
        svg_path = getattr(self, "icon_path", None)
        if not svg_path or not svg_path.exists():
            return
        from ...utils.icon_loader import get_icon_loader
        color = current_colors()["icon_selected" if self.
                                 _selected else "icon_normal"]
        self.icon_label.setPixmap(get_icon_loader()._get_colored_pixmap(
            svg_path, color, 20))

    def refresh_icon(self):
        """主题切换后重新着色（主题管理器递归调用）。"""
        self._refresh_icon_pixmap()

    def set_selected(self, selected: bool):
        self._selected = selected
        self._apply_style()
        self._refresh_icon_pixmap()

    def set_text(self, text: str):
        self.text_label.setText(text)

    def set_icon_path(self, svg_path):
        """设置 SVG 图标路径，用于主题切换时重新着色"""
        from pathlib import Path
        self.icon_path = Path(svg_path) if svg_path else None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self._item_id)
            event.accept()
        else:
            super().mousePressEvent(event)

