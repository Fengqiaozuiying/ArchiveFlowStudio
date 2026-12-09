# src/gui/main_window.py
"""
主窗口 - 三列布局，侧边栏和内容区域带圆角边框
"""

from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
                               QApplication, QFrame, QSystemTrayIcon)
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtGui import (QGuiApplication, QIcon, QKeySequence, QShortcut,
                           QKeyEvent)
import json
from pathlib import Path
from typing import Optional

from ..controllers.task_controller import TaskController
from ..controllers.task_configuration_manager import TaskConfigurationManager
from ..models.enums import TaskStatus
from ..models.settings import GlobalSettings
from ..network.lan_sharing import LanSharingService
from ..utils.constants import APP_NAME, VERSION
from ..utils.path_utils import get_resources_dir
from .theme import get_theme_manager, resolve_theme_mode, ThemeMode
from ..utils.theme_palette import current_colors, status_color_token
from .title_bar import TitleBar
from .status_bar import StatusBar
from .navigation.nav_column import NavColumn
from .sidebar.sidebar_widget import SidebarWidget
from .content.content_widget import ContentWidget
from .system_tray import SystemTrayIcon
from .dialogs.message_dialog import show_info, show_question
from .dialogs.task_stop_dialog import show_task_stop_dialog


class MainWindow(QMainWindow):
    """主窗口 - 三列布局"""

    def __init__(
            self,
            config_path: str,
            global_settings: Optional[GlobalSettings] = None,
            configuration_manager: Optional[TaskConfigurationManager] = None):
        super().__init__()

        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self._apply_window_icon()

        self.config_path = config_path
        self._configuration_manager = (
            configuration_manager or TaskConfigurationManager(global_settings))
        self._global_settings = (
            global_settings if global_settings is not None else
            self._configuration_manager.current_global_settings)
        self.task_controller = TaskController(config_path,
                                              self._configuration_manager)
        self._startup_task_config_upgrade_events = (
            self.task_controller.startup_task_config_upgrade_events)
        self.drag_position = None
        self._current_theme = None
        self._current_mode = "home"
        self._pending_task_settings_id = None
        self._task_lock_flash_count = 0
        self._task_lock_flash_timer = QTimer(self)
        self._task_lock_flash_timer.timeout.connect(
            self._flash_task_lock_frame)
        self._sticky_window = None
        self._sharing_status = ("", "")
        self._sharing_service = LanSharingService(self)
        self._sharing_service.status_changed.connect(
            self._on_lan_sharing_status)
        self._shortcut_toggle_sticky = None
        self._shortcut_run_selected = None
        self._shortcut_pause_all = None
        self._shortcut_sequences = {}

        self._setup_ui()
        self._connect_signals()
        self._setup_shortcuts()
        QApplication.instance().installEventFilter(self)
        self._setup_timers()

        self.setMinimumSize(900, 620)
        self._apply_screen_adaptive_size()
        self._restore_window_geometry()

        self._setup_tray()
        self._setup_lan_sharing()

    def _apply_window_icon(self):
        try:
            ico_path = get_resources_dir() / "icons" / "app_icon.ico"
            if ico_path.exists():
                self.setWindowIcon(QIcon(str(ico_path)))
        except Exception:
            pass

    def _setup_ui(self):
        """设置UI - 三列布局，带圆角边框"""
        # 外层容器 (带边框)
        self.outer_frame = QFrame()
        self.outer_frame.setObjectName("outer_frame")
        self.setCentralWidget(self.outer_frame)

        main_layout = QVBoxLayout(self.outer_frame)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 内容容器
        self.content_widget = QWidget()
        self.content_widget.setObjectName("content_widget")
        self.content_widget.setAttribute(Qt.WA_StyledBackground, True)
        main_layout.addWidget(self.content_widget)

        content_layout = QVBoxLayout(self.content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # 标题栏
        self.title_bar = TitleBar()
        self.title_bar.setObjectName("title_bar")
        content_layout.addWidget(self.title_bar)

        # ===== 三列内容区域 =====
        inner_layout = QHBoxLayout()
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.setSpacing(0)

        # 第1列: 总导航列
        self.nav_column = NavColumn()
        inner_layout.addWidget(self.nav_column)

        # 第2列: 侧边栏 (带圆角边框)
        self.sidebar_frame = QFrame()
        self.sidebar_frame.setObjectName("sidebar_frame")
        self.sidebar_frame.setFixedWidth(280)
        sidebar_layout = QVBoxLayout(self.sidebar_frame)
        sidebar_layout.setContentsMargins(1, 1, 1, 1)
        sidebar_layout.setSpacing(0)

        self.sidebar = SidebarWidget(self.task_controller)
        sidebar_layout.addWidget(self.sidebar)

        if self._global_settings:
            self.sidebar.set_logo_visible(
                self._global_settings.sidebar_show_logo)

        inner_layout.addWidget(self.sidebar_frame)

        # 第3列: 内容区域 (带圆角边框)
        self.content_frame = QFrame()
        self.content_frame.setObjectName("content_frame")
        self.content_frame.setAttribute(Qt.WA_StyledBackground, True)
        content_frame_layout = QVBoxLayout(self.content_frame)
        content_frame_layout.setContentsMargins(2, 2, 2, 2)
        content_frame_layout.setSpacing(0)

        self.content = ContentWidget(self.task_controller,
                                     global_settings=self._global_settings)
        content_frame_layout.addWidget(self.content)

        inner_layout.addWidget(self.content_frame)

        content_layout.addLayout(inner_layout)

        # 状态栏
        self.status_bar = StatusBar()
        self.status_bar.setObjectName("status_bar")
        content_layout.addWidget(self.status_bar)

    def _connect_signals(self):
        """连接信号"""
        self.title_bar.minimize_requested.connect(self.showMinimized)
        self.title_bar.maximize_requested.connect(self._toggle_maximize)
        self.title_bar.close_requested.connect(self.close)
        self.title_bar.stick_requested.connect(self._toggle_sticky_window)

        self.nav_column.home_clicked.connect(self._on_home_clicked)
        self.nav_column.settings_clicked.connect(self._on_settings_clicked)
        self.nav_column.tasks_clicked.connect(self._on_tasks_clicked)
        self.nav_column.modules_clicked.connect(self._on_modules_clicked)
        self.nav_column.info_clicked.connect(self._on_info_clicked)
        self.nav_column.toggle_sidebar.connect(self._toggle_sidebar)

        self.sidebar.task_selected.connect(self._on_task_selected)
        self.content.task_selected.connect(self._on_task_selected)
        self.sidebar.new_task_selected.connect(self._on_new_task_selected)
        self.sidebar.task_name_confirmed.connect(
            self._start_task_settings_lock)
        self.content.task_settings_saved.connect(self._on_task_settings_saved)
        self.content.task_stop_requested.connect(self._on_task_stop_requested)
        self.content.status_message.connect(self.status_bar.set_status)
        self.sidebar.status_message_requested.connect(
            self.status_bar.set_status)
        self.sidebar.task_add_requested.connect(self._on_task_add_requested)
        self.sidebar.sidebar_item_clicked.connect(
            self._on_sidebar_item_clicked)

        self.task_controller.task_added.connect(self._on_task_added)
        self.task_controller.task_removed.connect(self._on_task_removed)
        self.task_controller.task_notification_requested.connect(
            self._show_task_notification)

        if hasattr(self.content, 'settings_tab') and self.content.settings_tab:
            self.content.settings_tab.settings_changed.connect(
                self._on_app_settings_changed)
        self.task_controller.task_status_changed.connect(
            self._on_task_status_changed)
        self.task_controller.task_validation_failed.connect(
            self._on_task_validation_failed)
        self.task_controller.task_updates_ready.connect(
            self._on_task_updates_ready)
        self.task_controller.countdown_tick.connect(self._on_countdown_tick)

        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)
        # 侧边栏 - 新信号
        self.sidebar.task_delete_requested.connect(
            self._on_task_delete_requested)
        self.sidebar.task_run_requested.connect(self._on_task_run_requested)
        self.sidebar.task_stop_requested.connect(self._on_task_stop_requested)
        self.sidebar.task_pause_requested.connect(
            self._on_task_pause_requested)
        self.sidebar.task_resume_requested.connect(
            self._on_task_resume_requested)
        self.sidebar.task_cancel_pause_requested.connect(
            self._on_task_cancel_pause_requested)

    def _setup_shortcuts(self):
        """初始化全局快捷键与冲突保护"""
        if hasattr(self, "_shortcut_toggle_sticky") and self._shortcut_toggle_sticky:
            self._shortcut_toggle_sticky.activated.disconnect(self._on_shortcut_toggle_sticky)
        if hasattr(self, "_shortcut_run_selected") and self._shortcut_run_selected:
            self._shortcut_run_selected.activated.disconnect(self._on_shortcut_run_selected)
        if hasattr(self, "_shortcut_pause_all") and self._shortcut_pause_all:
            self._shortcut_pause_all.activated.disconnect(self._on_shortcut_pause_all)


        gs = getattr(self, "_global_settings", None)
        if gs is None and hasattr(self, "task_controller"):
            gs = self.task_controller.get_global_settings()
        shortcuts_cfg = getattr(gs, "shortcuts", None) or {}
        if not isinstance(shortcuts_cfg, dict):
            shortcuts_cfg = {}

        defaults = {
            "toggle_sticky": "Ctrl+Shift+A",
            "run_selected": "Ctrl+Shift+R",
            "pause_all": "Ctrl+Shift+Q",
        }

        # 快捷键冲突保护：验证唯一性并过滤冲突或无效按键
        self._shortcut_sequences = {}
        used_sequences = set()

        for action, default_key in defaults.items():
            user_key = shortcuts_cfg.get(action, default_key)
            seq = QKeySequence(user_key)
            seq_str = seq.toString()
            if not seq_str or seq_str in used_sequences:
                seq = QKeySequence(default_key)
                seq_str = seq.toString()
            used_sequences.add(seq_str)
            self._shortcut_sequences[action] = seq

        # 注册 QShortcut
        self._shortcut_toggle_sticky = QShortcut(
            self._shortcut_sequences["toggle_sticky"], self)
        self._shortcut_toggle_sticky.setContext(Qt.WindowShortcut)
        self._shortcut_toggle_sticky.activated.connect(
            self._on_shortcut_toggle_sticky)

        self._shortcut_run_selected = QShortcut(
            self._shortcut_sequences["run_selected"], self)
        self._shortcut_run_selected.setContext(Qt.WindowShortcut)
        self._shortcut_run_selected.activated.connect(
            self._on_shortcut_run_selected)

        self._shortcut_pause_all = QShortcut(
            self._shortcut_sequences["pause_all"], self)
        self._shortcut_pause_all.setContext(Qt.WindowShortcut)
        self._shortcut_pause_all.activated.connect(
            self._on_shortcut_pause_all)

    def keyPressEvent(self, event: QKeyEvent):
        """键盘按键事件处理：支持快捷键模拟与直接按键响应，具备防抖与冲突保护"""
        if event.isAutoRepeat():
            super().keyPressEvent(event)
            return

        try:
            key_comb = event.keyCombination().toCombined()
        except AttributeError:
            key_comb = int(event.modifiers().value) | event.key()

        event_seq = QKeySequence(key_comb)
        seq_str = event_seq.toString()

        if hasattr(self, "_shortcut_sequences") and seq_str:
            target_sticky = self._shortcut_sequences.get("toggle_sticky")
            target_run = self._shortcut_sequences.get("run_selected")
            target_pause = self._shortcut_sequences.get("pause_all")

            if target_sticky and (event_seq == target_sticky
                                  or seq_str == target_sticky.toString()):
                self._on_shortcut_toggle_sticky()
                event.accept()
                return

            if target_run and (event_seq == target_run
                               or seq_str == target_run.toString()):
                self._on_shortcut_run_selected()
                event.accept()
                return

            if target_pause and (event_seq == target_pause
                                 or seq_str == target_pause.toString()):
                self._on_shortcut_pause_all()
                event.accept()
                return

        super().keyPressEvent(event)

    def _setup_timers(self):
        """设置定时器"""
        self.status_timer = QTimer()
        self.status_timer.timeout.connect(self._update_status)
        self.status_timer.start(1000)
        self._apply_global_settings()
        self._apply_startup_page()

    def _apply_startup_page(self):
        """根据启动页面设置打开对应页面"""
        from ..models.settings import StartupPage

        gs = self.task_controller.get_global_settings()

        # 先恢复侧边栏选中状态
        self.nav_column.select_home()

        sp = gs.startup_page if hasattr(gs,
                                        'startup_page') else StartupPage.LAST
        if sp is None:
            sp = StartupPage.LAST

        if sp == StartupPage.LAST:
            last = getattr(gs, 'last_page', 'overview') or 'overview'
            self._open_page_by_id(last)
        elif sp == StartupPage.OVERVIEW:
            self._open_page_by_id('overview')
        elif sp == StartupPage.STATISTICS:
            self._open_page_by_id('statistics')
        elif sp == StartupPage.ABOUT:
            self._open_page_by_id('about')
        elif sp == StartupPage.HELP:
            self._open_page_by_id('help')
        elif sp == StartupPage.TASKS:
            self._open_page_by_id('tasks')
        elif sp == StartupPage.MODULES:
            self._open_page_by_id('modules')
        elif sp == StartupPage.SETTINGS:
            self._open_page_by_id('settings')
        else:
            self._open_page_by_id('overview')

    def _open_page_by_id(self, page_id: str):
        """根据页面标识打开对应页面"""
        if page_id in ('overview', 'statistics'):
            self._current_mode = "home"
            self.sidebar.set_mode(SidebarWidget.MODE_HOME)
            self.content.show_home(page_id)
            self.sidebar.select_home_subpage(page_id)
            self.nav_column.select_home()
        elif page_id in ('about', 'help'):
            self._current_mode = "info"
            self.sidebar.set_mode(SidebarWidget.MODE_INFO)
            self.content.show_info(page_id)
            self.sidebar.select_home_subpage(page_id)
            self.nav_column.select_info()
        elif page_id == 'settings':
            self._on_settings_clicked()
        elif page_id == 'tasks':
            self._on_tasks_clicked()
        elif page_id == 'modules':
            self._on_modules_clicked()
        else:
            self._on_home_clicked()

    def _apply_global_settings(self):
        """应用全局设置"""
        try:
            if self._global_settings is not None:
                global_settings = self._global_settings
            else:
                global_settings = self.task_controller.get_global_settings()

            theme_manager = get_theme_manager()
            theme = resolve_theme_mode(global_settings.theme)
            theme_manager.set_theme(theme, global_settings.theme_color)
        except Exception as e:
            print(f"[ERROR] 应用全局设置失败: {e}")

    def _on_app_settings_changed(self):
        gs = self.task_controller.get_global_settings()
        self.sidebar.set_logo_visible(getattr(gs, 'sidebar_show_logo', True))
        self._apply_lan_sharing_settings(gs)
        self._setup_shortcuts()

    def _on_theme_changed(self, theme: ThemeMode):
        """主题变更"""
        self._current_theme = theme
        self._update_theme_style(theme)

    def _update_theme_style(self, theme: ThemeMode):
        """主题切换后的补丁：窗口框架样式由全局 QSS 管理，这里只同步
        侧边栏内部控件与任务锁边框。"""
        colors = current_colors()

        self.sidebar._on_theme_changed(theme)

        if self._pending_task_settings_id:
            self._set_task_lock_border(colors["accent"])

    def _set_task_lock_border(self, color: str):
        """设置任务详情 Tab 主体区域的锁定边框颜色"""
        view = self.content.task_views.get(self._pending_task_settings_id)
        if view:
            view.set_settings_lock_border(color)

    def _start_task_settings_lock(self, task_id: str):
        """锁定新建任务，直到设置保存成功"""
        self._pending_task_settings_id = task_id
        colors = current_colors()
        self._set_task_lock_border(colors["accent"])
        self.status_bar.set_status(self.tr("请保存当前任务后继续"),
                                   colors["status_warning"])
        if self._sticky_window:
            self._sticky_window.set_task_locked(True)

    def _on_task_settings_saved(self, task_id: str):
        """任务设置校验并保存成功，解除新建任务锁定"""
        if task_id != self._pending_task_settings_id:
            return

        self._set_task_lock_border("transparent")
        self._pending_task_settings_id = None
        self._task_lock_flash_timer.stop()
        if self._sticky_window:
            self._sticky_window.set_task_locked(False)

    def _flash_task_lock_frame(self):
        """执行锁定提示的三次红蓝闪烁"""
        self._task_lock_flash_count += 1
        if self._task_lock_flash_count >= 6:
            self._task_lock_flash_timer.stop()
            self._set_task_lock_border(current_colors()["accent"])
            return

        colors = current_colors()
        self._set_task_lock_border(
            colors["status_error"] if self._task_lock_flash_count %
            2 else colors["accent"])

    def _reject_locked_click(self):
        """拒绝锁定期间的外部点击"""
        colors = current_colors()
        self.status_bar.set_status(self.tr("请保存当前任务后继续"),
                                   colors["status_error"])
        self._task_lock_flash_count = 0
        self._task_lock_flash_timer.start(140)
        self._set_task_lock_border(colors["status_error"])

    def eventFilter(self, watched, event):
        """新建任务未保存时拦截任务设置页外部点击"""
        try:
            if not hasattr(self, "_pending_task_settings_id"):
                return False
            if (self._pending_task_settings_id
                    and event.type() == QEvent.MouseButtonPress):
                view = self.content.task_views.get(self._pending_task_settings_id)
                settings_tab = view.settings_tab if view else None
                if settings_tab:
                    global_pos = event.globalPosition().toPoint()
                    settings_pos = settings_tab.mapFromGlobal(global_pos)
                    if not settings_tab.rect().contains(settings_pos):
                        self._reject_locked_click()
                        return True
        except (RuntimeError, SystemError):
            pass
        return False

    def _toggle_sidebar(self):
        """切换侧边栏显示/隐藏"""
        self.sidebar.toggle_collapse()
        # 切换侧边栏框架可见性
        self.sidebar_frame.setVisible(not self.sidebar.is_collapsed)

    def _on_home_clicked(self):
        """主页点击"""
        self._current_mode = "home"
        self.sidebar.set_mode(SidebarWidget.MODE_HOME)
        last_sub = self.content._last_home_subpage if hasattr(
            self.content, '_last_home_subpage') else "overview"
        self.content.show_home()
        self.sidebar.select_home_subpage(last_sub)
        self.nav_column.select_home()

    def _on_settings_clicked(self):
        """设置点击"""
        self._current_mode = "settings"
        self.sidebar.set_mode(SidebarWidget.MODE_SETTINGS)
        self.sidebar.select_settings()
        self.content.show_settings()
        self.nav_column.select_settings()

    def _on_tasks_clicked(self):
        """任务点击"""
        self._current_mode = "tasks"
        self.sidebar.set_mode(SidebarWidget.MODE_TASKS)

        tasks = self.task_controller.get_all_tasks()
        if not tasks:
            self.sidebar.select_task("")
            self.content.show_tasks()
            self.nav_column.select_tasks()
            return

        if self.content.restore_last_task():
            task_id = self.content.current_task_id
            if task_id:
                self.sidebar.select_task(task_id)
        else:
            task_id = next(iter(tasks))
            self.sidebar.select_task(task_id)
            self.content.show_task(task_id)

        self.nav_column.select_tasks()

    def _on_modules_clicked(self):
        """模块导航点击"""
        self._current_mode = "modules"
        self.sidebar.set_mode(SidebarWidget.MODE_MODULES)
        self.sidebar.select_module_overview()
        self.content.show_modules()
        self.nav_column.select_modules()

    def _on_info_clicked(self):
        """信息点击"""
        self._current_mode = "info"
        self.sidebar.set_mode(SidebarWidget.MODE_INFO)
        last_sub = self.content._last_info_subpage if hasattr(
            self.content, '_last_info_subpage') else "about"
        self.content.show_info(last_sub)
        self.sidebar.select_home_subpage(last_sub)
        self.nav_column.select_info()

    def _on_task_selected(self, task_id: str):
        """任务选择"""
        self._current_mode = "tasks"
        self.sidebar.set_mode(SidebarWidget.MODE_TASKS)
        self.sidebar.select_task(task_id)
        self.nav_column.select_tasks()
        self.content.show_task(task_id)

    def _on_new_task_selected(self, task_id: str):
        """新建任务选择，默认打开任务设置页"""
        self.content.show_task(task_id, initial_tab=3)

    def _on_task_add_requested(self):
        """添加任务请求"""
        pass

    def _on_sidebar_item_clicked(self, item_id: str):
        """侧边栏项目点击"""
        if self._current_mode == "home":
            if item_id == "overview":
                self.content.show_home_overview()
            elif item_id == "statistics":
                self.content.show_home_statistics()
        elif self._current_mode == "info":
            if item_id == "about":
                self.content.show_info_about()
            elif item_id == "help":
                self.content.show_info_help()
        elif self._current_mode == "settings":
            if hasattr(self.content, 'settings_tab'):
                settings_tab = self.content.settings_tab
                nav_map = {
                    "theme": 0,
                    "startup": 1,
                    "language": 2,
                    "schedule": 3,
                    "taskmanager": 4,
                    "advanced": 5,
                }
                index = nav_map.get(item_id)
                if index is not None and hasattr(settings_tab, '_navigate_to'):
                    settings_tab._navigate_to(index)
        elif self._current_mode == "tasks":
            if item_id in self.task_controller.get_all_tasks():
                self.content.show_task(item_id)
        elif self._current_mode == "modules":
            self.content.show_modules(item_id)

    def _on_task_added(self, task_id: str):
        """任务添加"""
        task = self.task_controller.get_task(task_id)
        if task:
            self.status_bar.set_status(
                self.tr("任务 '%1' 已创建", task.config.task_name),
                current_colors()["status_idle"])

    def _on_task_removed(self, task_id: str):
        """任务移除"""
        self.content.remove_task(task_id)
        self._sharing_service.set_task_status(task_id, None)

    def _on_task_status_changed(self, task_id: str, status: TaskStatus):
        """任务状态变化"""
        settings = self.task_controller.get_global_settings()
        if settings.web_data_sharing_task_id == task_id:
            self._sharing_service.set_task_status(task_id, status)
        task = self.task_controller.get_task(task_id)
        if task:
            colors = current_colors()
            if (status == TaskStatus.FAILED and task.error_message
                    and task.error_message.startswith("启动前参数校验失败：")):
                text = task.error_message
                color = colors["status_error"]
            else:
                text = status.display_name()
                token = status_color_token(status.value)
                color = colors[token] if token else colors["status_idle"]
            self.status_bar.set_status(
                self.tr("任务 '%1': %2", task.config.task_name, text), color)
        view = self.content.task_views.get(task_id)
        if view:
            view.refresh()

    def _on_task_validation_failed(self, task_id: str, message: str):
        task = self.task_controller.get_task(task_id)
        task_name = task.config.task_name if task else task_id
        self.status_bar.set_status(
            self.tr("任务 '%1': %2", task_name, message),
            current_colors()["status_error"],
        )

    def _on_task_updates_ready(self, updates: dict):
        relevant_changes = {"progress", "module_progress", "task_info"}
        for task_id, entry in updates.items():
            if not entry["changes"].intersection(relevant_changes):
                continue
            view = self.content.task_views.get(task_id)
            if view:
                view.info_panel.refresh()

    def _on_countdown_tick(self, task_id: str, remaining: int):
        view = self.content.task_views.get(task_id)
        if view:
            view.info_panel.refresh()

    def _update_status(self):
        """更新状态栏"""
        countdown = len(self.task_controller.get_countdown_tasks())
        running = len(self.task_controller.get_running_tasks())
        active = len(self.task_controller.get_active_tasks())
        total = len(self.task_controller.get_all_tasks())
        self.status_bar.set_task_count(total, active, countdown, running)

    def _show_home(self):
        """显示主页"""
        self.content.show_home()

    def _toggle_maximize(self):
        """切换最大化"""
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        self.title_bar.update_maximize_icon(self.isMaximized())

    def _update_window_title(self):
        self.setWindowTitle(f"{APP_NAME} - v{VERSION}")

    def _on_task_status_changed_refresh(self):
        for task_id, task in self.task_controller.get_all_tasks().items():
            self._on_task_status_changed(task_id, task.status)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if hasattr(self, 'title_bar') and event.pos().y(
            ) <= self.title_bar.height():
                self.drag_position = event.globalPos() - self.frameGeometry(
                ).topLeft()
                event.accept()
            else:
                self.drag_position = None

    def mouseMoveEvent(self, event):
        if hasattr(self,
                   'drag_position') and self.drag_position and event.buttons(
                   ) == Qt.LeftButton:
            self.move(event.globalPos() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.drag_position = None

    def closeEvent(self, event):
        """
        关闭行为分流:
        - minimize_to_tray=True  → 隐藏窗口, 程序继续在托盘后台运行
        - minimize_to_tray=False → 原退出流程 (有活跃任务先弹窗确认)
        """
        if self._read_minimize_to_tray_setting():
            event.ignore()
            self.hide()
            return

        active = self.task_controller.get_active_tasks()
        if active:
            should_exit = show_question(
                self.tr("确认退出"),
                self.tr("还有 %1 个任务正在运行，\n关闭窗口不会停止这些任务。\n\n确定要退出吗？",
                        len(active)),
                parent=self,
                yes_text=self.tr("退出"),
                no_text=self.tr("取消"))
            if not should_exit:
                event.ignore()
                return

        self._do_real_quit()
        event.accept()

    def showEvent(self, event):
        super().showEvent(event)
        if self._sticky_window:
            self._sticky_window.set_mainwindow_visible(True)

    def hideEvent(self, event):
        super().hideEvent(event)
        if self._sticky_window:
            self._sticky_window.set_mainwindow_visible(False)

    def _do_real_quit(self):
        """真正执行退出流程: 保存状态 + 清理资源。由 closeEvent 和托盘菜单共用。"""
        self._save_window_geometry()
        self._save_last_page()

        self._sharing_service.stop()

        if self._sticky_window:
            try:
                self._sticky_window._perf_monitor.stop()
            except Exception:
                pass
            self._sticky_window.close()
            self._sticky_window = None
            self.title_bar.update_stick_icon(False)

        try:
            self.task_controller.cleanup()
        except Exception as e:
            print(f"清理资源时出错: {e}")

        if hasattr(self, '_tray') and self._tray:
            self._tray.stop()

    def _save_last_page(self):
        """保存当前页面到 settings.last_page"""
        try:
            gs = self.task_controller.get_global_settings()
            page_id = self.content.get_current_page_id()

            if self.content.current_task_id:
                page_id = "tasks"

            gs.last_page = page_id

            from ..utils.json_config import (load_json_with_backup,
                                             write_json_atomic)
            from ..utils.path_utils import get_config_path
            settings_path = get_config_path("settings.json")
            if settings_path.exists():
                data = load_json_with_backup(settings_path)
            else:
                data = {}
            data['startup_page'] = gs.startup_page.value
            data['last_page'] = gs.last_page
            write_json_atomic(settings_path, data)
        except Exception as e:
            print(f"保存最后页面失败: {e}")

    def _on_task_delete_requested(self, task_id: str):
        pass

    def _on_task_run_requested(self, task_id: str, mode: str):
        """侧边栏 run 请求 — mode: 'once' | 'loop' | 'stop_loop' | 'now'"""
        task = self.task_controller.get_task(task_id)
        if not task:
            return

        colors = current_colors()
        if mode == "loop":
            was_active = task.status.is_active() or task.status.is_queued()
            if self.task_controller.start_loop(task_id):
                if was_active:
                    self.status_bar.set_status(
                        self.tr("任务 '%1' 将在本次运行完成后自动进入循环模式",
                                task.config.task_name),
                        colors["status_countdown"])
                else:
                    self.status_bar.set_status(
                        self.tr("任务 '%1' 已开启循环模式", task.config.task_name),
                        colors["status_countdown"])
            else:
                self.status_bar.set_status(
                    self.tr("任务 '%1' 无法启动循环", task.config.task_name),
                    colors["status_error"])
            return

        if mode == "stop_loop":
            was_active = task.status.is_active() or task.status.is_queued()
            if self.task_controller.stop_loop(task_id):
                if was_active:
                    self.status_bar.set_status(
                        self.tr("已取消任务 '%1' 的循环模式，本次运行完成后停止",
                                task.config.task_name),
                        colors["status_idle"])
                else:
                    self.status_bar.set_status(
                        self.tr("循环任务 '%1' 已停止", task.config.task_name),
                        colors["status_idle"])
            return

        if mode == "now":
            self.task_controller.trigger_run_now(task_id)
            return

        if mode == "once":
            if self.task_controller.start_task(task_id):
                self.status_bar.set_status(
                    self.tr("单次任务 '%1' 已开始", task.config.task_name),
                    colors["status_success"])
            else:
                self.status_bar.set_status(
                    self.tr("任务 '%1' 配置无效或无法启动", task.config.task_name),
                    colors["status_error"])

    def _on_task_pause_requested(self, task_id: str):
        """暂停请求"""
        colors = current_colors()
        if self.task_controller.request_pause(task_id):
            self.status_bar.set_status(self.tr("暂停请求已发出"),
                                       colors["status_warning"])
        else:
            self.status_bar.set_status(self.tr("当前无法暂停"),
                                       colors["status_error"])

    def _on_task_resume_requested(self, task_id: str):
        """恢复请求"""
        colors = current_colors()
        if self.task_controller.request_resume(task_id):
            self.status_bar.set_status(self.tr("任务已继续执行"),
                                       colors["status_success"])
        else:
            self.status_bar.set_status(self.tr("当前无法继续"),
                                       colors["status_error"])

    def _on_task_cancel_pause_requested(self, task_id: str):
        """取消待暂停 — PAUSING → RUNNING"""
        colors = current_colors()
        if self.task_controller.cancel_pause(task_id):
            self.status_bar.set_status(self.tr("已取消暂停, 任务继续运行"),
                                       colors["status_success"])
        else:
            self.status_bar.set_status(self.tr("当前无法取消暂停"),
                                       colors["status_error"])

    def _on_shortcut_toggle_sticky(self):
        """快捷键触发：快速调出/隐藏悬浮监控窗 (Ctrl+Shift+A)"""
        self._toggle_sticky_window()
        is_visible = bool(self._sticky_window and self._sticky_window.isVisible())
        msg = (self.tr("快捷键触发：已调出悬浮监控窗")
               if is_visible else self.tr("快捷键触发：已隐藏悬浮监控窗"))
        self.status_bar.set_status(msg, current_colors()["status_countdown"])

    def _on_shortcut_run_selected(self):
        """快捷键触发：立即运行当前侧边栏中选中的任务或分组 (Ctrl+Shift+R)"""
        if self._pending_task_settings_id:
            self._reject_locked_click()
            return

        task_id = getattr(self.sidebar, "selected_task_id", None)
        group_id = getattr(self.sidebar, "selected_group_id", None)
        if task_id is None and getattr(self.sidebar, "_selected_kind", None) == "task":
            task_id = getattr(self.sidebar, "_selected_id", None)
        if group_id is None and getattr(self.sidebar, "_selected_kind", None) == "group":
            group_id = getattr(self.sidebar, "_selected_id", None)

        if task_id:
            task = self.task_controller.get_task(task_id)
            if not task:
                self.status_bar.set_status(
                    self.tr("快捷键触发：未找到选中任务"),
                    current_colors()["status_warning"])
                return

            if task.status.is_active():
                self.status_bar.set_status(
                    self.tr("快捷键触发：任务 '%1' 已在运行中").replace(
                        "%1", task.config.task_name),
                    current_colors()["status_warning"])
                return

            if task.status == TaskStatus.COUNTDOWN:
                success = self.task_controller.trigger_run_now(task_id)
            else:
                success = self.task_controller.start_task(task_id)

            if success:
                self.status_bar.set_status(
                    self.tr("快捷键触发：立即运行任务 '%1'").replace(
                        "%1", task.config.task_name),
                    current_colors()["status_countdown"])
            else:
                self.status_bar.set_status(
                    self.tr("快捷键触发：任务 '%1' 无法启动").replace(
                        "%1", task.config.task_name),
                    current_colors()["status_error"])
            return

        if group_id:
            group = self.task_controller.get_group(group_id)
            group_name = group.name if group else group_id
            order = self.task_controller.get_task_order_in_group(group_id)
            if not order:
                self.status_bar.set_status(
                    self.tr("快捷键触发：分组 '%1' 内暂无任务").replace(
                        "%1", group_name),
                    current_colors()["status_warning"])
                return

            started_count = 0
            for tid in order:
                t = self.task_controller.get_task(tid)
                if t and not t.status.is_active():
                    if t.status == TaskStatus.COUNTDOWN:
                        if self.task_controller.trigger_run_now(tid):
                            started_count += 1
                    else:
                        if self.task_controller.start_task(tid):
                            started_count += 1

            self.status_bar.set_status(
                self.tr("快捷键触发：已运行分组 '%1' (%2 个任务)").replace(
                    "%1", group_name).replace("%2", str(started_count)),
                current_colors()["status_countdown"])
            return

        self.status_bar.set_status(
            self.tr("快捷键触发：未选中任何任务或分组"),
            current_colors()["status_warning"])

    def _on_shortcut_pause_all(self):
        """快捷键触发：一键发出“暂停请求”给所有当前正在运行的任务 (Ctrl+Shift+Q)"""
        active_tasks = self.task_controller.get_active_tasks()
        if isinstance(active_tasks, dict):
            task_ids = list(active_tasks.keys())
        elif isinstance(active_tasks, (list, tuple, set)):
            task_ids = [
                getattr(t, "task_id", t) if not isinstance(t, str) else t
                for t in active_tasks
            ]
        else:
            task_ids = []

        paused_count = 0
        for tid in task_ids:
            if self.task_controller.request_pause(tid):
                paused_count += 1

        if task_ids:
            self.status_bar.set_status(
                self.tr("快捷键触发：已暂停所有任务"),
                current_colors()["status_countdown"])
        else:
            self.status_bar.set_status(
                self.tr("快捷键触发：当前无正在运行的任务"),
                current_colors()["status_idle"])

    def _on_task_stop_requested(self, task_id: str):
        task = self.task_controller.get_task(task_id)
        if not task:
            return

        if task.status == TaskStatus.COUNTDOWN:
            self.task_controller.stop_loop(task_id)
            self.status_bar.set_status(
                self.tr("循环任务 '%1' 已停止", task.config.task_name),
                current_colors()["status_idle"])
            return

        if task.status == TaskStatus.STOPPING:
            self.task_controller.stop_task(task_id)
            return

        if not (task.status.is_active() or task.status == TaskStatus.QUEUED):
            return

        if task.loop_enabled:
            action = show_task_stop_dialog(task.config.task_name, parent=self)
            if action == "stop_task":
                if self.task_controller.stop_task(task_id):
                    task.loop_enabled = True
                    if hasattr(self.task_controller, "save_loop_state"):
                        self.task_controller.save_loop_state()
                    self.status_bar.set_status(self.tr("正在停止任务..."),
                                               current_colors()["status_error"])
                else:
                    self.status_bar.set_status(self.tr("任务当前无法停止"),
                                               current_colors()["status_error"])
            elif action == "stop_loop":
                self.task_controller.stop_loop(task_id)
                self.status_bar.set_status(
                    self.tr("已取消任务 '%1' 的循环模式，本次运行完成后停止",
                            task.config.task_name),
                    current_colors()["status_idle"])
            elif action == "stop_all":
                self.task_controller.stop_loop(task_id)
                if self.task_controller.stop_task(task_id):
                    self.status_bar.set_status(self.tr("正在停止任务..."),
                                               current_colors()["status_error"])
                else:
                    self.status_bar.set_status(self.tr("任务当前无法停止"),
                                               current_colors()["status_error"])
            elif action == "cancel":
                return
        else:
            should_stop = show_question(
                self.tr("确认停止"),
                self.tr("确定要强制停止任务 '%1' 吗？\n当前模块将被立即中止。",
                        task.config.task_name),
                parent=self,
                yes_text=self.tr("强制停止"),
                no_text=self.tr("取消"))
            if not should_stop:
                return

            if self.task_controller.stop_task(task_id):
                self.status_bar.set_status(self.tr("正在停止任务..."),
                                           current_colors()["status_error"])
            else:
                self.status_bar.set_status(self.tr("任务当前无法停止"),
                                           current_colors()["status_error"])

    @staticmethod
    def _settings_path():
        from ..utils.path_utils import get_config_path
        return str(get_config_path("settings.json"))

    def _save_window_geometry(self):
        try:
            from ..utils.json_config import (load_json_with_backup,
                                             write_json_atomic)
            path = self._settings_path()
            try:
                data = load_json_with_backup(Path(path))
            except (OSError, ValueError):
                data = {}

            raw = bytes(self.saveGeometry().toBase64())
            data['_window_geometry'] = raw.decode()
            data['_window_maximized'] = self.isMaximized()

            write_json_atomic(Path(path), data)
        except Exception as e:
            print(f"保存窗口位置失败: {e}")

    def _restore_window_geometry(self):
        try:
            path = self._settings_path()
            from ..utils.json_config import load_json_with_backup
            try:
                data = load_json_with_backup(Path(path))
            except (OSError, ValueError):
                data = {}

            geo_b64 = data.get('_window_geometry')
            if not geo_b64:
                self._center_on_screen()
                return

            from PySide6.QtCore import QByteArray
            ba = QByteArray(geo_b64.encode())
            if not self.restoreGeometry(ba):
                self._apply_screen_adaptive_size()
                self._center_on_screen()
                return

            if not self._is_window_visible_on_screen():
                self._apply_screen_adaptive_size()
                self._center_on_screen()
                return

            self._clamp_window_to_screen()

            if not self._is_window_well_positioned():
                self._center_on_screen()

            if data.get('_window_maximized'):
                QTimer.singleShot(100, self.showMaximized)
        except Exception as e:
            print(f"恢复窗口位置失败: {e}")
            self._center_on_screen()

    def _is_window_visible_on_screen(self) -> bool:
        frame = self.frameGeometry()
        screens = QGuiApplication.screens()
        for screen in screens:
            if screen.availableGeometry().intersects(frame):
                return True
        return False

    def _is_window_well_positioned(self, edge_margin: int = 30) -> bool:
        frame = self.frameGeometry()
        screen = QGuiApplication.screenAt(frame.center())
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return True

        avail = screen.availableGeometry()

        center = frame.center()
        if not avail.contains(center):
            return False

        x, y, w, h = frame.x(), frame.y(), frame.width(), frame.height()
        if y < avail.top():
            return False
        if y < avail.top() + edge_margin and (x < avail.left() + edge_margin
                                              or x + w
                                              > avail.right() - edge_margin):
            return False

        return True

    def _apply_screen_adaptive_size(self):
        """
        根据当前屏幕可用区域自适应窗口大小:
        - 取屏幕可用区域的 85% 作为上限
        - 最小不低于 minimumSize
        - 最大上限 1400x900 (大屏友好)
        """
        screen = QGuiApplication.primaryScreen()
        if not screen:
            self.resize(1280, 800)
            return

        avail = screen.availableGeometry()

        target_w = int(avail.width() * 0.85)
        target_h = int(avail.height() * 0.85)

        max_w, max_h = 1400, 900
        min_w, min_h = self.minimumSize().width(), self.minimumSize().height()

        new_w = max(min_w, min(target_w, max_w, avail.width()))
        new_h = max(min_h, min(target_h, max_h, avail.height()))

        self.resize(new_w, new_h)

    def _clamp_window_to_screen(self):
        """
        将窗口限制在当前活动屏幕的可用区域内。
        在 save/restore 后屏幕变化导致窗口超出时调用。
        """
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return

        avail = screen.availableGeometry()
        frame = self.frameGeometry()

        changed = False

        # 1. 如果窗口尺寸大于屏幕 → 收缩
        if frame.width() > avail.width():
            frame.setWidth(min(frame.width(), avail.width()))
            changed = True
        if frame.height() > avail.height():
            frame.setHeight(min(frame.height(), avail.height()))
            changed = True

        # 2. 如果窗口位置超出屏幕 → 移回可见区域
        x = frame.x()
        y = frame.y()
        if x < avail.left():
            x = avail.left()
            changed = True
        if y < avail.top():
            y = avail.top()
            changed = True
        if x + frame.width() > avail.right():
            x = avail.right() - frame.width()
            changed = True
        if y + frame.height() > avail.bottom():
            y = avail.bottom() - frame.height()
            changed = True

        # 3. 收缩后再检查最小尺寸
        min_w, min_h = self.minimumSize().width(), self.minimumSize().height()
        if frame.width() < min_w:
            frame.setWidth(min_w)
            x = avail.center().x() - min_w // 2
            changed = True
        if frame.height() < min_h:
            frame.setHeight(min_h)
            y = avail.center().y() - min_h // 2
            changed = True

        if changed:
            frame.moveTo(x, y)
            self.move(frame.topLeft())
            self.resize(frame.size())

    def _center_on_screen(self):
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        avail = screen.availableGeometry()
        frame = self.frameGeometry()
        # 确保窗口不大于屏幕, 然后居中
        w = min(frame.width(), avail.width())
        h = min(frame.height(), avail.height())
        self.resize(w, h)
        frame = self.frameGeometry()
        frame.moveCenter(avail.center())
        self.move(frame.topLeft())

    # ========== 悬浮窗 ==========
    def _toggle_sticky_window(self):
        if self._sticky_window and self._sticky_window.isVisible():
            if self._is_sticky_in_front_of_main():
                self._hide_sticky_window()
            else:
                self._raise_sticky_above_main()
        else:
            self._show_sticky_window()

    def _is_sticky_in_front_of_main(self) -> bool:
        try:
            import ctypes
            import ctypes.wintypes
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
            fg = int(user32.GetForegroundWindow())
            if fg == 0:
                return False
            sticky_hwnd = int(self._sticky_window.winId())
            return fg == sticky_hwnd
        except Exception:
            return False

    def _raise_sticky_above_main(self):
        self._sticky_window.show()
        self._sticky_window.place_below(int(self.winId()))
        self._sticky_window.bring_to_front()

    def _show_sticky_window(self):
        if self._sticky_window is None:
            from .sticky.sticky_window import StickyWindow
            gs = self.task_controller.get_global_settings()
            self._sticky_window = StickyWindow(
                self.task_controller,
                gs,
                None,
                sharing_service=self._sharing_service,
            )
            self._sticky_window.closed.connect(self._on_sticky_closed)
            self._sticky_window.global_settings_changed.connect(
                self._on_app_settings_changed)
            self._sticky_window.main_window_requested.connect(
                self._bring_main_above_sticky)
            self._sticky_window._position_near_main(self.geometry())
            self._sticky_window.set_sharing_status(*self._sharing_status)
        self._sticky_window.show()
        self._sticky_window.raise_()
        self._sticky_window.set_mainwindow_visible(self.isVisible())
        self.title_bar.update_stick_icon(True)

    def _hide_sticky_window(self):
        if self._sticky_window:
            self._sticky_window.hide()
        self.title_bar.update_stick_icon(False)

    def _bring_main_above_sticky(self):
        self.show_from_tray()
        if self._sticky_window and self._sticky_window.isVisible():
            self._sticky_window.place_below(int(self.winId()))

    def _on_sticky_closed(self):
        self.title_bar.update_stick_icon(False)

    # ========== 局域网数据共享 ==========
    def _setup_lan_sharing(self):
        self._apply_lan_sharing_settings(
            self.task_controller.get_global_settings())

    def _apply_lan_sharing_settings(self, settings):
        ok, message = self._sharing_service.configure(settings)
        if ok:
            task_id = settings.web_data_sharing_task_id
            task = (self.task_controller.get_task(task_id)
                    if task_id else None)
            self._sharing_service.set_task_status(
                task_id, task.status if task else None)
            if settings.web_data_sharing_secret:
                status = self.tr("接收监听已启动，端口 %1").replace(
                    "%1", str(self._sharing_service.bound_port))
            else:
                status = self.tr("共享口令为空，接收监听已关闭。")
            self._set_sharing_status(status)
        else:
            self._set_sharing_status(message, current_colors()["status_error"])
        if not ok:
            self.status_bar.set_status(message,
                                       current_colors()["status_error"])
            return
        if self._sticky_window is not None:
            self._sticky_window.refresh_sharing_data()

    def _on_lan_sharing_status(self, running: bool, message: str):
        self._set_sharing_status(
            message,
            current_colors()["status_warning" if running else "status_error"])
        if not running:
            self.status_bar.set_status(message,
                                       current_colors()["status_error"])

    def _set_sharing_status(self, message: str, color: str = ""):
        color = color or current_colors()["status_warning"]
        self._sharing_status = (message, color)
        if self._sticky_window is not None:
            self._sticky_window.set_sharing_status(message, color)

    def schedule_startup_task_config_upgrade_summary(self):
        if self._startup_task_config_upgrade_events:
            QTimer.singleShot(0, self._show_task_config_upgrade_summary)

    def _show_task_config_upgrade_summary(self):
        messages = []
        for event in self._startup_task_config_upgrade_events:
            if event.action == "updated":
                message = self.tr(
                    "任务 '%1' 配置已从 %2 升级到 %3。")
                message = message.replace("%1", event.task_name)
                message = message.replace("%2", event.old_version)
                message = message.replace("%3", event.new_version)
            else:
                message = self.tr(
                    "任务 '%1' 配置无法兼容（版本：%2；当前版本：%3），"
                    "已移至旧版本目录，未加载。")
                message = message.replace("%1", event.task_name)
                message = message.replace("%2", event.old_version)
                message = message.replace("%3", event.new_version)
            messages.append(message)

        backup_dir = self._startup_task_config_upgrade_events[
            0].backup_path.parent
        messages.append(
            self.tr("备份目录：%1").replace("%1", str(backup_dir)))
        show_info(self.tr("任务配置升级"), "\n\n".join(messages), parent=self)

    # ========== 系统托盘 ==========
    def _setup_tray(self):
        """初始化系统托盘图标 (常驻)"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray = None
            self.task_controller.set_notifications_enabled(False)
            return

        icon = self._load_app_icon()
        self._tray = SystemTrayIcon(icon, self)
        self.task_controller.set_notifications_enabled(True)
        self._tray.set_task_controller(self.task_controller)
        self._tray.request_show_window.connect(self.show_from_tray)
        self._tray.request_show_sticky.connect(self._show_sticky_window)
        self._tray.request_quit.connect(self._quit_via_tray)
        self._tray.start()

    def _show_task_notification(self, title: str, message: str):
        if self._tray is not None:
            self._tray.showMessage(title, message, QSystemTrayIcon.Information,
                                   5000)

    def _load_app_icon(self) -> QIcon:
        """加载应用图标 - 优先使用 resources/icons/app_icon.ico"""
        ico_path = get_resources_dir() / "icons" / "app_icon.ico"
        if ico_path.exists():
            return QIcon(str(ico_path))
        style_icon = self.style().standardIcon(self.style().SP_ComputerIcon)
        if not style_icon.isNull():
            return style_icon
        return QIcon()

    def show_from_tray(self):
        """托盘菜单"打开程序" / 双击托盘 —— 显示并激活主窗口"""
        if self.isMinimized():
            self.showNormal()
        elif not self.isVisible():
            self.show()
        self.raise_()
        self.activateWindow()

    def _quit_via_tray(self):
        """托盘菜单"退出程序" —— 真正执行退出流程"""
        self._do_real_quit()
        QApplication.instance().quit()

    def _read_minimize_to_tray_setting(self) -> bool:
        """读取 settings.json 中的 minimize_to_tray 值"""
        try:
            from ..utils.path_utils import get_config_path
            settings_path = get_config_path("settings.json")
            if settings_path.exists():
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                return bool(data.get('minimize_to_tray', False))
        except Exception:
            pass
        return False

    def apply_startup_behavior(self):
        """根据启动设置处理窗口初始显示状态"""
        try:
            gs = self.task_controller.get_global_settings()
        except Exception:
            return

        minimize_to_tray = getattr(gs, 'startup_minimize_to_tray', False)
        auto_sticky = getattr(gs, 'startup_auto_open_sticky', False)

        if minimize_to_tray:
            self.hide()

        if auto_sticky:
            self._show_sticky_window()

    def changeEvent(self, event):
        """窗口状态变化时同步标题栏最大化按钮；语言变化时同步托盘菜单"""
        if event.type() == QEvent.WindowStateChange:
            self.title_bar.update_maximize_icon(self.isMaximized())
        elif event.type() == QEvent.LanguageChange:
            self._update_window_title()
            self._on_task_status_changed_refresh()
            if hasattr(self, '_tray') and self._tray:
                self._tray._retranslate()
        super().changeEvent(event)
