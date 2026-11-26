# src/gui/sticky/sticky_nav.py
"""
悬浮窗左侧导航栏 - 性能 / 任务 / 设置
"""

from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton, QSizePolicy
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QIcon, QCursor

from ...utils.icon_loader import get_icon_loader


class StickyNav(QWidget):
    """悬浮窗左侧导航栏"""

    perf_clicked = Signal()
    tasks_clicked = Signal()
    drives_clicked = Signal()
    sharing_clicked = Signal()
    settings_clicked = Signal()

    PAGE_PERF = "performance"
    PAGE_TASKS = "tasks"
    PAGE_DRIVES = "drives"
    PAGE_SHARING = "sharing"
    PAGE_SETTINGS = "settings"

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current = self.PAGE_TASKS
        self._is_dark = True
        self._icon_size = 24
        self._setup_ui()
        self._setup_style()

        from ..theme import get_theme_manager
        get_theme_manager().theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        self.setFixedWidth(50)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 12, 6, 12)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignTop)

        self.tasks_btn = StickyNavButton("sticky/tasks.svg", self.tr("任务"))
        self.tasks_btn.clicked.connect(self._on_tasks)
        layout.addWidget(self.tasks_btn, alignment=Qt.AlignHCenter)

        self.perf_btn = StickyNavButton("sticky/performance.svg",
                                        self.tr("性能"))
        self.perf_btn.clicked.connect(self._on_perf)
        layout.addWidget(self.perf_btn, alignment=Qt.AlignHCenter)

        self.drives_btn = StickyNavButton("sticky/drives.svg", self.tr("硬盘"))
        self.drives_btn.clicked.connect(self._on_drives)
        layout.addWidget(self.drives_btn, alignment=Qt.AlignHCenter)

        self.sharing_btn = StickyNavButton("sticky/sharing.svg",
                                           self.tr("信息共享"))
        self.sharing_btn.clicked.connect(self._on_sharing)
        layout.addWidget(self.sharing_btn, alignment=Qt.AlignHCenter)

        layout.addStretch()

        self.settings_btn = StickyNavButton("sticky/settings.svg",
                                            self.tr("设置"))
        self.settings_btn.clicked.connect(self._on_settings)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignHCenter)

        self._update_selection()

    def _setup_style(self):
        self.setObjectName("sticky_nav")
        self.setStyleSheet("""
            QWidget#sticky_nav {
                background-color: transparent;
                border: none;
            }
        """)

    def _on_theme_changed(self, theme):
        from ..theme import ThemeMode
        self._is_dark = theme.is_dark
        for btn in [
                self.perf_btn, self.tasks_btn, self.drives_btn,
                self.sharing_btn, self.settings_btn
        ]:
            btn.set_theme(self._is_dark)
        self._update_selection()

    def _update_selection(self):
        self.perf_btn.set_selected(self._current == self.PAGE_PERF)
        self.tasks_btn.set_selected(self._current == self.PAGE_TASKS)
        self.drives_btn.set_selected(self._current == self.PAGE_DRIVES)
        self.sharing_btn.set_selected(self._current == self.PAGE_SHARING)
        self.settings_btn.set_selected(self._current == self.PAGE_SETTINGS)

    def _on_perf(self):
        self._current = self.PAGE_PERF
        self._update_selection()
        self.perf_clicked.emit()

    def _on_tasks(self):
        self._current = self.PAGE_TASKS
        self._update_selection()
        self.tasks_clicked.emit()

    def _on_drives(self):
        self._current = self.PAGE_DRIVES
        self._update_selection()
        self.drives_clicked.emit()

    def _on_settings(self):
        self._current = self.PAGE_SETTINGS
        self._update_selection()
        self.settings_clicked.emit()

    def _on_sharing(self):
        self._current = self.PAGE_SHARING
        self._update_selection()
        self.sharing_clicked.emit()

    def current_page(self) -> str:
        return self._current

    def set_page(self, page: str):
        self._current = page
        self._update_selection()

    def _retranslate(self):
        self.perf_btn.setToolTip(self.tr("性能"))
        self.tasks_btn.setToolTip(self.tr("任务"))
        self.drives_btn.setToolTip(self.tr("硬盘"))
        self.sharing_btn.setToolTip(self.tr("信息共享"))
        self.settings_btn.setToolTip(self.tr("设置"))


class StickyNavButton(QPushButton):
    """悬浮窗导航图标按钮"""

    def __init__(self, svg_path: str, tooltip: str, parent=None):
        super().__init__(parent)
        self._svg_path = svg_path
        self._selected = False
        self._is_dark = True
        self._icon_size = 24

        self.setObjectName("sticky_nav_btn")
        self.setFixedSize(38, 38)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self._load_icon()
        self._apply_style()

    def _hover_color(self):
        return "rgba(255, 255, 255, 0.1)" if self._is_dark else "rgba(0, 0, 0, 0.08)"

    def _apply_style(self):
        if self._selected:
            from ..theme import get_theme_manager
            from ...models.settings import ThemeColor
            from ...utils.theme_palette import current_colors
            theme_manager = get_theme_manager()
            if theme_manager.current_theme_color != ThemeColor.NONE:
                colors = current_colors()
                bg = colors["selection"]
                bg_hover = colors["selection_soft"]
            else:
                bg = "rgba(0, 122, 204, 0.35)"
                bg_hover = "rgba(0, 122, 204, 0.5)"
        else:
            bg = "transparent"
            bg_hover = self._hover_color()
        self.setStyleSheet(f"""
            #sticky_nav_btn {{
                background-color: {bg};
                border: none;
                border-radius: 8px;
                padding: 4px;
            }}
            #sticky_nav_btn:hover {{
                background-color: {bg_hover};
            }}
        """)

    def _load_icon(self):
        loader = get_icon_loader()
        color = loader.get_theme_color(
            "selected" if self._selected else "normal")
        icon = loader.get_colored_icon(self._svg_path, color, self._icon_size)
        if not icon.isNull():
            self.setIcon(icon)
            self.setIconSize(QSize(self._icon_size, self._icon_size))

    def set_theme(self, is_dark: bool):
        self._is_dark = is_dark
        # 主题颜色切换后选中态通常不变，set_selected 会直接返回，
        # 因此这里必须主动重算样式背景并重载图标，避免沿用旧调色板。
        self._apply_style()
        self._load_icon()

    def set_selected(self, selected: bool):
        self._selected = selected
        self._apply_style()
        self._load_icon()
        QTimer.singleShot(0, self._restore_hover)

    def _restore_hover(self):
        if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self.setCursor(Qt.PointingHandCursor)
            self.style().unpolish(self)
            self.style().polish(self)
