# src/gui/sticky/sticky_window.py
"""
悬浮窗主窗口 - 长条形便利贴风格
左: 导航栏  右: 内容区域
标题栏: 主图标 + 标题 + 打开主窗口/置顶/关闭
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QFrame, QStackedWidget,
                               QGraphicsOpacityEffect)
from PySide6.QtCore import QEvent, Qt, Signal, QSize, QPoint, QTimer
from PySide6.QtGui import QIcon, QPainter, QColor, QMovie, QEnterEvent

from .sticky_nav import StickyNav
from .performance_view import PerformanceView
from .tasks_view import TasksView
from .drives_view import DrivesView
from .sharing_view import SharingView
from .sticky_settings_view import StickySettingsView
from .perf_monitor import PerfMonitor
from ...controllers.task_controller import TaskController
from ...network.lan_sharing import LanSharingService
from ...utils.icon_loader import get_icon_loader
from ...utils.path_utils import get_resources_dir
from ..theme import get_theme_manager, ThemeMode


class StickyWindow(QWidget):
    """悬浮窗主窗口"""

    closed = Signal()
    main_window_requested = Signal()
    global_settings_changed = Signal()

    WINDOW_W = 50 + 14 + TasksView.MIN_WIDTH
    WINDOW_H = 36 + 18 + TasksView.MIN_HEIGHT

    def __init__(self,
                 task_controller: TaskController,
                 global_settings,
                 parent=None,
                 sharing_service=None):
        super().__init__(parent)

        self._task_controller = task_controller
        self._gs = global_settings
        self._sharing_service = sharing_service or LanSharingService(self)
        self._is_dark = True
        self._always_on_top = False
        self._prev_always_on_top = False
        self._dragging = False
        self._drag_offset = QPoint()
        self._mini_mode = False
        self._mini_hover = False
        self._task_locked = False
        self._mini_debounce_timer = QTimer(self)
        self._mini_debounce_timer.setSingleShot(True)
        self._mini_debounce_timer.setInterval(180)
        self._mini_debounce_timer.timeout.connect(self._do_mini_debounce)

        self._title_bar_opacity = QGraphicsOpacityEffect(self)
        self._title_bar_opacity.setOpacity(1.0)
        self._nav_opacity = QGraphicsOpacityEffect(self)
        self._nav_opacity.setOpacity(1.0)

        self._setup_flags()
        self._setup_perf_monitor()
        self._setup_ui()
        self._setup_style()
        self._connect_signals()

        self._perf_view.set_disk_mode(self._gs.sticky_disk_mode or "capacity")
        self._perf_monitor.start()

        theme_mgr = get_theme_manager()
        self._is_dark = theme_mgr.current_theme.is_dark
        self._apply_border_style()

        self._perf_view._on_theme_changed(theme_mgr.current_theme)
        self._tasks_view._on_theme_changed(theme_mgr.current_theme)
        self._drives_view._on_theme_changed(theme_mgr.current_theme)
        self._nav._on_theme_changed(theme_mgr.current_theme)
        self._settings_view._on_theme_changed(theme_mgr.current_theme)
        self._sharing_view._on_theme_changed(theme_mgr.current_theme)

    def _setup_flags(self):
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool
                            | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating, False)
        self.setMinimumSize(self.WINDOW_W, self.WINDOW_H)
        self.resize(self.WINDOW_W, self.WINDOW_H)

    def _setup_perf_monitor(self):
        self._perf_monitor = PerfMonitor(self)
        self._perf_monitor.set_disk_paths(self._gs.sticky_disk_paths)
        self._perf_monitor.set_net_interfaces(self._gs.sticky_net_interfaces)

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._container = QFrame()
        self._container.setObjectName("sticky_container")
        container_layout = QVBoxLayout(self._container)
        container_layout.setContentsMargins(1, 1, 1, 1)
        container_layout.setSpacing(0)
        outer.addWidget(self._container)

        self._title_bar = self._build_title_bar()
        container_layout.addWidget(self._title_bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self._nav = StickyNav()
        body.addWidget(self._nav)

        self._content_frame = QFrame()
        self._content_frame.setObjectName("sticky_content_frame")
        content_layout = QVBoxLayout(self._content_frame)
        content_layout.setContentsMargins(2, 2, 2, 2)
        content_layout.setSpacing(0)

        self._stack = QStackedWidget()
        self._stack.setStyleSheet(
            "background-color: transparent; border: none;")

        self._tasks_view = TasksView(self._task_controller)
        self._stack.addWidget(self._tasks_view)

        self._perf_view = PerformanceView(self._perf_monitor)
        self._stack.addWidget(self._perf_view)

        self._drives_view = DrivesView(self._gs)
        self._stack.addWidget(self._drives_view)

        self._sharing_view = SharingView(self._sharing_service)
        self._stack.addWidget(self._sharing_view)

        self._settings_view = StickySettingsView(
            self._gs, task_controller=self._task_controller)
        self._stack.addWidget(self._settings_view)

        content_layout.addWidget(self._stack)

        import random
        from ...utils.path_utils import get_icons_dir
        icons_dir = get_icons_dir() / "Yingest"
        gif_candidates = list(icons_dir.glob("*.gif"))
        gif_path = random.choice(
            gif_candidates
        ) if gif_candidates else icons_dir / "Logo-Yingest.gif"
        self._logo_label = QLabel(self._content_frame)
        self._logo_label.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._logo_label.setAttribute(Qt.WA_NoSystemBackground)
        self._logo_label.setStyleSheet("background: transparent;")
        self._logo_label.setAlignment(Qt.AlignCenter)
        self._logo_label.setFixedSize(100, 100)
        self._logo_opacity = QGraphicsOpacityEffect(self._logo_label)
        self._logo_opacity.setOpacity(0.5 if self._is_dark else 0.7)
        self._logo_label.setGraphicsEffect(self._logo_opacity)
        if gif_path.exists():
            self._logo_movie = QMovie(str(gif_path))
            self._logo_movie.setScaledSize(QSize(100, 100))
            self._logo_label.setMovie(self._logo_movie)
            self._logo_movie.start()
        self._logo_label.raise_()
        self._logo_label.show()

        body.addWidget(self._content_frame, 1)
        container_layout.addLayout(body, 1)

    def _build_title_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("sticky_titlebar")
        bar.setFixedHeight(36)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(8, 0, 6, 0)
        layout.setSpacing(4)

        try:
            from PySide6.QtSvg import QSvgRenderer
            from PySide6.QtGui import QPixmap
            icon_path = get_resources_dir() / "icons" / "archive_Yingest.svg"
            if icon_path.exists():
                label_icon = QLabel()
                label_icon.setFixedSize(24, 24)
                renderer = QSvgRenderer(str(icon_path))
                pm = QPixmap(24, 24)
                pm.fill(Qt.transparent)
                painter = QPainter(pm)
                renderer.render(painter)
                painter.end()
                label_icon.setPixmap(pm)
                layout.addWidget(label_icon)
        except Exception:
            pass

        self._title_label = QLabel(self.tr("任务状态总览"))
        self._title_label.setStyleSheet(
            "font-size: 12px; font-weight: bold; padding-left: 2px;")
        layout.addWidget(self._title_label)
        layout.addStretch()

        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")

        self._mini_btn = QPushButton()
        self._mini_btn.setFixedSize(30, 30)
        self._mini_btn.setFlat(True)
        self._mini_btn.setCursor(Qt.PointingHandCursor)
        self._mini_btn.setToolTip(self.tr("迷你模式"))
        self._mini_btn.clicked.connect(self._on_toggle_mini_mode)
        layout.addWidget(self._mini_btn)
        self._update_mini_icon()

        self._mainwin_btn = QPushButton()
        self._mainwin_btn.setFixedSize(30, 30)
        self._mainwin_btn.setFlat(True)
        self._mainwin_btn.setCursor(Qt.PointingHandCursor)
        self._mainwin_btn.setToolTip(self.tr("打开主窗口"))
        self._mainwin_btn.clicked.connect(self._on_open_main_window)
        layout.addWidget(self._mainwin_btn)
        self._main_visible = True
        self._update_mainwin_icon()

        self._topmost_btn = QPushButton()
        self._topmost_btn.setFixedSize(30, 30)
        self._topmost_btn.setFlat(True)
        self._topmost_btn.setCursor(Qt.PointingHandCursor)
        self._topmost_btn.setToolTip(self.tr("置顶"))
        self._topmost_btn.clicked.connect(self._on_toggle_topmost)
        self._update_topmost_icon()
        layout.addWidget(self._topmost_btn)

        self._close_btn = QPushButton()
        self._close_btn.setFixedSize(30, 30)
        self._close_btn.setFlat(True)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setToolTip(self.tr("关闭"))
        self._close_btn.setObjectName("sticky_close_btn")
        self._close_btn.setIcon(
            icon_loader.get_colored_icon("window/close.svg", color, 16))
        self._close_btn.clicked.connect(self._on_close)
        layout.addWidget(self._close_btn)

        return bar

    def _setup_style(self):
        self.setObjectName("sticky_window")
        self._container.setObjectName("sticky_container")

    def _apply_border_style(self):
        from ..theme import get_theme_manager
        from ...utils.theme_palette import current_colors
        theme_manager = get_theme_manager()
        colors = current_colors()
        if self._is_dark:
            outer_border = colors["border"]
            container_bg = colors["window"]
            content_bg = colors["sidebar"]
            content_border = colors["border"]
            text_color = colors["text"]
        else:
            outer_border = colors["border"]
            container_bg = colors["window"]
            content_bg = colors["base"]
            content_border = colors["border"]
            text_color = colors["text"]

        self._container.setStyleSheet(f"""
            QFrame#sticky_container {{
                background-color: {container_bg};
                border: 1px solid {outer_border};
                border-radius: 8px;
            }}
        """)

        self._title_bar.setStyleSheet(f"""
            QFrame#sticky_titlebar {{
                background-color: transparent;
                border: none;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
            }}
            QFrame#sticky_titlebar QLabel {{
                background-color: transparent;
                color: {text_color};
            }}
            QFrame#sticky_titlebar QPushButton {{
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 4px;
            }}
            QFrame#sticky_titlebar QPushButton:hover {{
                background-color: rgba(128, 128, 128, 0.2);
            }}
            QFrame#sticky_titlebar QPushButton#sticky_close_btn:hover {{
                background-color: #e74c3c;
            }}
        """)

        self._content_frame.setStyleSheet(f"""
            QFrame#sticky_content_frame {{
                background-color: {content_bg};
                border: 1px solid {content_border};
                border-radius: 8px;
                margin: 4px 4px 4px 0px;
            }}
        """)

    def _connect_signals(self):
        self._stack.currentChanged.connect(self._update_title_for_page)
        self._nav.tasks_clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._nav.perf_clicked.connect(lambda: self._stack.setCurrentIndex(1))
        self._nav.drives_clicked.connect(
            lambda: self._stack.setCurrentIndex(2))
        self._nav.sharing_clicked.connect(
            lambda: self._stack.setCurrentIndex(3))
        self._nav.settings_clicked.connect(
            lambda: self._stack.setCurrentIndex(4))

        self._settings_view.settings_changed.connect(self._apply_settings)

        theme_mgr = get_theme_manager()
        theme_mgr.theme_changed.connect(self._on_theme_changed)
        self._update_title_for_page(self._stack.currentIndex())

    def _apply_settings(self):
        self._perf_monitor.set_disk_paths(self._gs.sticky_disk_paths)
        self._perf_monitor.set_net_interfaces(self._gs.sticky_net_interfaces)
        self._tasks_view.set_linger_seconds(self._gs.sticky_completed_linger)
        self._drives_view.apply_settings()
        self._sharing_view.refresh_data()
        self._perf_view.set_disk_mode(self._gs.sticky_disk_mode or "capacity")
        self.global_settings_changed.emit()

    def _update_title_for_page(self, index):
        titles = (
            self.tr("任务状态总览"),
            self.tr("系统实时性能"),
            self.tr("硬盘容量监测"),
            self.tr("局域数据共享"),
            self.tr("悬浮窗设置"),
        )
        if 0 <= index < len(titles):
            self._title_label.setText(titles[index])

    def changeEvent(self, event):
        if event.type() == QEvent.LanguageChange:
            self._update_title_for_page(self._stack.currentIndex())
        super().changeEvent(event)

    def refresh_sharing_data(self):
        self._sharing_view.refresh_data()

    def set_sharing_status(self, message, color="#e67e22"):
        self._settings_view.set_sharing_status(message, color)

    def _position_near_main(self, main_geom=None):
        if main_geom is not None:
            gap = 6
            x = main_geom.left() - self.width() - gap
            y = main_geom.bottom() - self.height()
            from PySide6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if screen:
                avail = screen.availableGeometry()
                if x < avail.left():
                    x = main_geom.right() + gap
                if x + self.width() > avail.right():
                    x = avail.left() + 20
        else:
            from PySide6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if not screen:
                return
            avail = screen.availableGeometry()
            margin = 20
            x = avail.left() + margin
            y = avail.bottom() - self.height() - margin - 40
        self.move(x, y)

    def bring_to_front(self):
        try:
            import ctypes
            import ctypes.wintypes
            user32 = ctypes.windll.user32
            user32.SetWindowPos.restype = ctypes.wintypes.BOOL
            user32.SetWindowPos.argtypes = [
                ctypes.wintypes.HWND,
                ctypes.wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.wintypes.UINT,
            ]
            HWND_TOP = ctypes.wintypes.HWND(0)
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            SWP_NOACTIVATE = 0x0010
            hwnd = ctypes.wintypes.HWND(int(self.winId()))
            user32.ShowWindow(hwnd, 9)
            user32.SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE)
            user32.SetForegroundWindow(hwnd)
        except Exception:
            self.show()
            self.raise_()
            self.activateWindow()

    def place_above(self, other_hwnd: int):
        try:
            import ctypes
            import ctypes.wintypes
            user32 = ctypes.windll.user32
            user32.SetWindowPos.restype = ctypes.wintypes.BOOL
            user32.SetWindowPos.argtypes = [
                ctypes.wintypes.HWND,
                ctypes.wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.wintypes.UINT,
            ]
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            hwnd = ctypes.wintypes.HWND(int(self.winId()))
            user32.SetWindowPos(hwnd, ctypes.wintypes.HWND(other_hwnd), 0, 0,
                                0, 0, SWP_NOMOVE | SWP_NOSIZE)
        except Exception:
            self.raise_()

    def place_below(self, other_hwnd: int):
        try:
            import ctypes
            import ctypes.wintypes
            user32 = ctypes.windll.user32
            user32.SetWindowPos.restype = ctypes.wintypes.BOOL
            user32.SetWindowPos.argtypes = [
                ctypes.wintypes.HWND,
                ctypes.wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.wintypes.UINT,
            ]
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            hwnd = ctypes.wintypes.HWND(int(self.winId()))
            user32.SetWindowPos(hwnd, ctypes.wintypes.HWND(other_hwnd), 0, 0,
                                0, 0, SWP_NOMOVE | SWP_NOSIZE)
        except Exception:
            pass

    def _on_open_main_window(self):
        self.main_window_requested.emit()

    def _on_toggle_topmost(self):
        if self._mini_mode:
            return
        self._always_on_top = not self._always_on_top
        self._apply_topmost()
        self._update_topmost_icon()

    def _set_always_on_top(self, enabled: bool):
        self._always_on_top = enabled
        self._apply_topmost()
        self._update_topmost_icon()

    def _apply_topmost(self):
        try:
            import ctypes
            import ctypes.wintypes
            user32 = ctypes.windll.user32
            user32.SetWindowPos.restype = ctypes.wintypes.BOOL
            user32.SetWindowPos.argtypes = [
                ctypes.wintypes.HWND,
                ctypes.wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.wintypes.UINT,
            ]
            HWND_TOPMOST = ctypes.wintypes.HWND(-1)
            HWND_NOTOPMOST = ctypes.wintypes.HWND(-2)
            SWP_NOMOVE = 0x0002
            SWP_NOSIZE = 0x0001
            flags = SWP_NOMOVE | SWP_NOSIZE
            hwnd = int(self.winId())
            insert_after = HWND_TOPMOST if self._always_on_top else HWND_NOTOPMOST
            user32.SetWindowPos(ctypes.wintypes.HWND(hwnd), insert_after, 0, 0,
                                0, 0, flags)
        except Exception:
            flags = self.windowFlags()
            if self._always_on_top:
                flags |= Qt.WindowStaysOnTopHint
            else:
                flags &= ~Qt.WindowStaysOnTopHint
            self.setWindowFlags(flags)
            self.show()

    def set_mainwindow_visible(self, visible: bool):
        if self._main_visible == visible:
            return
        self._main_visible = visible
        self._update_mainwin_icon()

    def _update_mainwin_icon(self):
        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")
        if self._main_visible:
            icon = icon_loader.get_colored_icon("sticky/mainwindow_on.svg",
                                                color, 16)
            self._mainwin_btn.setToolTip(self.tr("主窗口已打开"))
        else:
            icon = icon_loader.get_colored_icon("sticky/mainwindow_off.svg",
                                                color, 16)
            self._mainwin_btn.setToolTip(self.tr("打开主窗口"))
        self._mainwin_btn.setIcon(icon)

    def _update_topmost_icon(self):
        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")
        if self._always_on_top:
            icon = icon_loader.get_colored_icon("sticky/keep_visible_on.svg",
                                                color, 16)
            self._topmost_btn.setToolTip(
                self.tr("取消置顶") if not self._mini_mode else self.
                tr("迷你模式: 锁定置顶"))
        else:
            icon = icon_loader.get_colored_icon("sticky/keep_visible_off.svg",
                                                color, 16)
            self._topmost_btn.setToolTip(self.tr("置顶"))
        self._topmost_btn.setIcon(icon)

    def _update_mini_icon(self):
        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")
        if self._mini_mode:
            icon = icon_loader.get_colored_icon("sticky/mini_on.svg", color,
                                                16)
            self._mini_btn.setToolTip(self.tr("退出迷你模式"))
        else:
            icon = icon_loader.get_colored_icon("sticky/mini_off.svg", color,
                                                16)
            self._mini_btn.setToolTip(self.tr("迷你模式"))
        self._mini_btn.setIcon(icon)

    def _on_toggle_mini_mode(self):
        self._mini_debounce_timer.stop()
        self._mini_mode = not self._mini_mode
        self._update_mini_icon()
        if self._mini_mode:
            self._prev_always_on_top = self._always_on_top
            self._set_always_on_top(True)
            self._mini_hover = False
            self._apply_mini_chrome()
        else:
            self._mini_hover = False
            self._restore_full_chrome()
            self._set_always_on_top(self._prev_always_on_top)

    def _apply_mini_chrome(self):
        self._title_bar.setGraphicsEffect(self._title_bar_opacity)
        self._nav.setGraphicsEffect(self._nav_opacity)
        self._title_bar_opacity.setOpacity(0.0)
        self._nav_opacity.setOpacity(0.0)

        if self._is_dark:
            faint_border = "rgba(60, 60, 60, 0)"
        else:
            faint_border = "rgba(208, 208, 208, 0)"

        self._container.setStyleSheet(f"""
            QFrame#sticky_container {{
                background-color: transparent;
                border: 1px solid {faint_border};
                border-radius: 8px;
            }}
        """)

        self.setWindowOpacity(self._gs.sticky_mini_opacity or 1.0)

    def _restore_full_chrome(self):
        self._title_bar_opacity.setOpacity(1.0)
        self._nav_opacity.setOpacity(1.0)
        self._apply_border_style()
        self.setWindowOpacity(1.0)

    def enterEvent(self, event: QEnterEvent):
        if self._mini_mode and not self._mini_hover:
            self._mini_hover = True
            self._mini_debounce_timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._mini_mode and self._mini_hover:
            self._mini_hover = False
            self._mini_debounce_timer.start()
        super().leaveEvent(event)

    def _do_mini_debounce(self):
        if self._mini_hover:
            self._title_bar_opacity.setOpacity(1.0)
            self._nav_opacity.setOpacity(1.0)
            self._apply_border_style()
            self.setWindowOpacity(1.0)
        else:
            self._apply_mini_chrome()

    def _on_close(self):
        self._perf_monitor.stop()
        self.hide()
        self.closed.emit()

    def closeEvent(self, event):
        self._perf_monitor.stop()
        self.closed.emit()
        super().closeEvent(event)

    def _on_theme_changed(self, theme: ThemeMode):
        self._is_dark = theme.is_dark
        self._sharing_view._on_theme_changed(theme)
        # 先按新调色板刷新容器/内容区/标题栏底色与文字色；
        # 迷你模式再叠加透明背景、弱边框与透明度效果。
        self._apply_border_style()
        if self._mini_mode and not self._mini_hover:
            self._apply_mini_chrome()
        if hasattr(self, '_logo_opacity'):
            self._logo_opacity.setOpacity(0.5 if self._is_dark else 0.7)
        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")
        self._update_mainwin_icon()
        self._close_btn.setIcon(
            icon_loader.get_colored_icon("window/close.svg", color, 16))
        self._update_topmost_icon()
        self._update_mini_icon()

    # ========== 拖动窗口 ==========
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._mini_mode:
                self.setToolTip(self.tr("请先退出迷你模式"))
                QTimer.singleShot(1500, lambda: self.setToolTip(""))
                event.accept()
                return
            child = self.childAt(event.pos())
            if child and self._title_bar.isAncestorOf(child):
                self._dragging = True
                self._drag_offset = event.globalPosition().toPoint(
                ) - self.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._dragging = False
        super().mouseReleaseEvent(event)

    def _position_logo(self):
        if not hasattr(self, '_logo_label'):
            return
        frame = self._content_frame
        margin = 6
        x = max(0, frame.width() - self._logo_label.width() - margin)
        y = max(0, frame.height() - self._logo_label.height() - margin)
        self._logo_label.move(x, y)
        self._logo_label.raise_()
        self._logo_label.show()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._position_logo)

    def showEvent(self, event):
        if not self._perf_monitor._timer.isActive():
            self._perf_monitor.start()
        super().showEvent(event)
        QTimer.singleShot(0, self._position_logo)

    def hideEvent(self, event):
        self._perf_monitor.stop()
        super().hideEvent(event)

    def get_global_settings(self):
        return self._gs

    def set_task_locked(self, locked: bool):
        self._task_locked = locked
        self._mainwin_btn.setEnabled(not locked)
        if locked:
            self._mainwin_btn.setToolTip(self.tr("请先完成当前任务设置"))
        else:
            self._update_mainwin_icon()
