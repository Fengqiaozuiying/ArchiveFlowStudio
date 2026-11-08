# src/gui/sticky/sticky_window.py
"""
悬浮窗主窗口 - 长条形便利贴风格
左: 导航栏  右: 内容区域
标题栏: 主图标 + 标题 + 打开主窗口/置顶/关闭
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QPushButton, QFrame, QStackedWidget)
from PySide6.QtCore import Qt, Signal, QSize, QPoint
from PySide6.QtGui import QIcon, QPainter, QColor

from .sticky_nav import StickyNav
from .performance_view import PerformanceView
from .tasks_view import TasksView
from .drives_view import DrivesView
from .sticky_settings_view import StickySettingsView
from .perf_monitor import PerfMonitor
from ...controllers.task_controller import TaskController
from ...utils.icon_loader import get_icon_loader
from ...utils.path_utils import get_resources_dir
from ..theme import get_theme_manager, ThemeMode


class StickyWindow(QWidget):
    """悬浮窗主窗口"""

    closed = Signal()
    main_window_requested = Signal()

    WINDOW_W = 340
    WINDOW_H = 520

    def __init__(self,
                 task_controller: TaskController,
                 global_settings,
                 parent=None):
        super().__init__(parent)

        self._task_controller = task_controller
        self._gs = global_settings
        self._is_dark = True
        self._always_on_top = False
        self._dragging = False
        self._drag_offset = QPoint()

        self._setup_flags()
        self._setup_perf_monitor()
        self._setup_ui()
        self._setup_style()
        self._connect_signals()

        self._perf_monitor.start()

        theme_mgr = get_theme_manager()
        self._is_dark = (theme_mgr.current_theme == ThemeMode.DARK)
        self._apply_border_style()

        self._perf_view._on_theme_changed(theme_mgr.current_theme)
        self._tasks_view._on_theme_changed(theme_mgr.current_theme)
        self._drives_view._on_theme_changed(theme_mgr.current_theme)
        self._nav._on_theme_changed(theme_mgr.current_theme)
        self._settings_view._on_theme_changed(theme_mgr.current_theme)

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

        self._settings_view = StickySettingsView(self._gs)
        self._stack.addWidget(self._settings_view)

        content_layout.addWidget(self._stack)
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

        self._title_label = QLabel(self._gs.sticky_title or self.tr("系统仪表盘"))
        self._title_label.setStyleSheet(
            "font-size: 12px; font-weight: bold; padding-left: 2px;")
        layout.addWidget(self._title_label)
        layout.addStretch()

        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")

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
        if self._is_dark:
            outer_border = "#383838"
            container_bg = "#1e1e1e"
            content_bg = "#181818"
            content_border = "#3c3c3c"
            text_color = "#ffffff"
        else:
            outer_border = "#d0d0d0"
            container_bg = "#f3f3f3"
            content_bg = "#f8f8f8"
            content_border = "#d0d0d0"
            text_color = "#1e1e1e"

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
        self._nav.tasks_clicked.connect(lambda: self._stack.setCurrentIndex(0))
        self._nav.perf_clicked.connect(lambda: self._stack.setCurrentIndex(1))
        self._nav.drives_clicked.connect(
            lambda: self._stack.setCurrentIndex(2))
        self._nav.settings_clicked.connect(
            lambda: self._stack.setCurrentIndex(3))

        self._settings_view.settings_changed.connect(self._apply_settings)

        theme_mgr = get_theme_manager()
        theme_mgr.theme_changed.connect(self._on_theme_changed)

    def _apply_settings(self):
        self._perf_monitor.set_disk_paths(self._gs.sticky_disk_paths)
        self._perf_monitor.set_net_interfaces(self._gs.sticky_net_interfaces)
        self._tasks_view.set_linger_seconds(self._gs.sticky_completed_linger)
        self._drives_view.apply_settings()
        self._title_label.setText(self._gs.sticky_title or self.tr("系统仪表盘"))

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
                    x = avail.right() - self.width() - 4
        else:
            from PySide6.QtGui import QGuiApplication
            screen = QGuiApplication.primaryScreen()
            if not screen:
                return
            avail = screen.availableGeometry()
            margin = 20
            x = avail.right() - self.width() - margin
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
        self._always_on_top = not self._always_on_top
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
        self._update_topmost_icon()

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
            self._topmost_btn.setToolTip(self.tr("取消置顶"))
        else:
            icon = icon_loader.get_colored_icon("sticky/keep_visible_off.svg",
                                                color, 16)
            self._topmost_btn.setToolTip(self.tr("置顶"))
        self._topmost_btn.setIcon(icon)

    def _on_close(self):
        self._perf_monitor.stop()
        self.hide()
        self.closed.emit()

    def closeEvent(self, event):
        self._perf_monitor.stop()
        self.closed.emit()
        super().closeEvent(event)

    def _on_theme_changed(self, theme: ThemeMode):
        self._is_dark = (theme == ThemeMode.DARK)
        self._apply_border_style()
        icon_loader = get_icon_loader()
        color = icon_loader.get_theme_color("normal")
        self._update_mainwin_icon()
        self._close_btn.setIcon(
            icon_loader.get_colored_icon("window/close.svg", color, 16))
        self._update_topmost_icon()

    # ========== 拖动窗口 ==========
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint(
            ) - self.frameGeometry().topLeft()
            event.accept()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._dragging = False
        super().mouseReleaseEvent(event)

    def showEvent(self, event):
        self._perf_monitor.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._perf_monitor.stop()
        super().hideEvent(event)

    def get_global_settings(self):
        return self._gs
