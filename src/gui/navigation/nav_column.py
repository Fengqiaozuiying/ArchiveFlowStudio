# src/gui/navigation/nav_column.py
"""
总导航列 - 主页、设置、任务 (纯图标)
"""

from PySide6.QtWidgets import (QWidget, QVBoxLayout, QPushButton, QLabel,
                               QSizePolicy, QFrame)
from PySide6.QtCore import Qt, Signal, QSize, QEvent
from PySide6.QtGui import QIcon, QFont, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer

from ...utils.icon_loader import get_icon_loader


class NavColumn(QWidget):
    """总导航列 - 纯图标"""

    home_clicked = Signal()
    settings_clicked = Signal()
    modules_clicked = Signal()
    tasks_clicked = Signal()
    info_clicked = Signal()
    toggle_sidebar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._current_selection = "home"
        self._icon_size = 32

        self._setup_ui()
        self._setup_style()

        # 连接主题变更
        from ..theme import get_theme_manager
        theme_manager = get_theme_manager()
        theme_manager.theme_changed.connect(self._on_theme_changed)

    def _setup_ui(self):
        """设置UI"""
        self.setFixedWidth(56)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 16, 8, 16)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignTop)

        # 主页按钮
        self.home_btn = NavIconButton("home", self.tr("主页"))
        self.home_btn.clicked.connect(self._on_home_clicked)
        self.home_btn.set_selected(True)
        layout.addWidget(self.home_btn, alignment=Qt.AlignHCenter)

        self.tasks_btn = NavIconButton("tasks", self.tr("任务"))
        self.tasks_btn.clicked.connect(self._on_tasks_clicked)
        layout.addWidget(self.tasks_btn, alignment=Qt.AlignHCenter)

        self.modules_btn = NavIconButton("modules", self.tr("模块"))
        self.modules_btn.clicked.connect(self._on_modules_clicked)
        layout.addWidget(self.modules_btn, alignment=Qt.AlignHCenter)

        self.info_btn = NavIconButton("info", self.tr("信息"))
        self.info_btn.clicked.connect(self._on_info_clicked)
        layout.addWidget(self.info_btn, alignment=Qt.AlignHCenter)

        layout.addStretch()

        self.settings_btn = NavIconButton("settings", self.tr("设置"))
        self.settings_btn.clicked.connect(self._on_settings_clicked)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignHCenter)

    def _setup_style(self):
        """设置样式 - 透明背景"""
        self.setObjectName("nav_column")
        self.setStyleSheet("""
            QWidget#nav_column {
                background-color: transparent;
                border: none;
            }
        """)

    def _on_theme_changed(self, theme):
        """主题变更 - 刷新图标和样式"""
        from ..theme import ThemeMode
        is_dark = theme.is_dark

        for btn in [
                self.home_btn, self.tasks_btn, self.modules_btn, self.info_btn,
                self.settings_btn
        ]:
            btn.set_theme(is_dark)
            btn._load_icon()

        # 恢复选中状态
        self.home_btn.set_selected(self._current_selection == "home")
        self.settings_btn.set_selected(self._current_selection == "settings")
        self.tasks_btn.set_selected(self._current_selection == "tasks")
        self.modules_btn.set_selected(self._current_selection == "modules")
        self.info_btn.set_selected(self._current_selection == "info")

    def _on_home_clicked(self):
        """主页点击"""
        if self._current_selection == "home":
            self.toggle_sidebar.emit()
        else:
            self._select_item("home")
            self.home_clicked.emit()

    def _on_settings_clicked(self):
        """设置点击"""
        if self._current_selection == "settings":
            self.toggle_sidebar.emit()
        else:
            self._select_item("settings")
            self.settings_clicked.emit()

    def _on_tasks_clicked(self):
        """任务点击"""
        if self._current_selection == "tasks":
            self.toggle_sidebar.emit()
        else:
            self._select_item("tasks")
            self.tasks_clicked.emit()

    def _on_modules_clicked(self):
        """模块点击"""
        if self._current_selection == "modules":
            self.toggle_sidebar.emit()
        else:
            self._select_item("modules")
            self.modules_clicked.emit()

    def _on_info_clicked(self):
        """信息点击"""
        if self._current_selection == "info":
            self.toggle_sidebar.emit()
        else:
            self._select_item("info")
            self.info_clicked.emit()

    def _select_item(self, item_id: str):
        """选中导航项"""
        self._current_selection = item_id
        self.home_btn.set_selected(item_id == "home")
        self.settings_btn.set_selected(item_id == "settings")
        self.tasks_btn.set_selected(item_id == "tasks")
        self.modules_btn.set_selected(item_id == "modules")
        self.info_btn.set_selected(item_id == "info")

    def select_home(self):
        self._select_item("home")

    def select_settings(self):
        self._select_item("settings")

    def select_tasks(self):
        self._select_item("tasks")

    def select_modules(self):
        self._select_item("modules")

    def select_info(self):
        self._select_item("info")

    def _retranslate(self):
        self.home_btn.setToolTip(self.tr("主页"))
        self.tasks_btn.setToolTip(self.tr("任务"))
        self.modules_btn.setToolTip(self.tr("模块"))
        self.settings_btn.setToolTip(self.tr("设置"))
        self.info_btn.setToolTip(self.tr("信息"))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.LanguageChange:
            self._retranslate()


class NavIconButton(QPushButton):
    """导航图标按钮 - 支持主题颜色"""

    clicked = Signal()

    def __init__(self, icon_name: str, tooltip: str, parent=None):
        super().__init__(parent)

        self._icon_name = icon_name
        self._selected = False
        self._icon_size = 32
        self._is_dark = True

        self.setObjectName("nav_icon_button")
        self.setFixedSize(44, 44)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)

        self._apply_style()
        self._load_icon()

    def _hover_color(self):
        """获取当前主题下的悬停颜色"""
        return "rgba(255, 255, 255, 0.08)" if self._is_dark else "rgba(0, 0, 0, 0.06)"

    def _apply_style(self):
        """应用样式 - 根据选中状态和主题生成样式"""
        if self._selected:
            from ..theme import get_theme_manager
            from ...models.settings import ThemeColor
            from ...utils.theme_palette import palette_for
            theme_manager = get_theme_manager()
            if theme_manager.current_theme_color != ThemeColor.NONE:
                colors = palette_for(
                    theme_manager.current_theme,
                    theme_manager.current_theme_color).colors
                selected_bg = colors["selection"]
                hover_bg = colors["selection_soft"]
            else:
                selected_bg = ("rgba(0, 122, 204, 0.3)" if self._is_dark else
                               "rgba(0, 122, 204, 0.2)")
                hover_bg = ("rgba(0, 122, 204, 0.4)" if self._is_dark else
                            "rgba(0, 122, 204, 0.3)")
            self.setStyleSheet("""
                #nav_icon_button {
                    background-color: %s;
                    border: none;
                    border-radius: 8px;
                    padding: 4px;
                }
                #nav_icon_button:hover {
                    background-color: %s;
                }
            """ % (selected_bg, hover_bg))
        else:
            hover = self._hover_color()
            self.setStyleSheet(f"""
                #nav_icon_button {{
                    background-color: transparent;
                    border: none;
                    border-radius: 8px;
                    padding: 4px;
                }}
                #nav_icon_button:hover {{
                    background-color: {hover};
                }}
            """)

    def _load_icon(self):
        """加载图标 - 使用导航图标"""
        loader = get_icon_loader()
        icon = loader.get_navigation_icon(self._icon_name, self._icon_size)

        if not icon.isNull():
            self.setIcon(icon)
            self.setIconSize(QSize(self._icon_size, self._icon_size))
        else:
            fallback = {
                "home": "🏠",
                "settings": "⚙️",
                "tasks": "📋",
                "modules": "🧩",
                "info": "ℹ️"
            }
            self.setText(fallback.get(self._icon_name, "❓"))
            hover = self._hover_color()
            self.setStyleSheet(f"""
                #nav_icon_button {{
                    background-color: transparent;
                    border: none;
                    border-radius: 8px;
                    font-size: 20px;
                    padding: 4px;
                }}
                #nav_icon_button:hover {{
                    background-color: {hover};
                }}
            """)

    def set_theme(self, is_dark: bool):
        """设置主题模式"""
        self._is_dark = is_dark

    def set_selected(self, selected: bool):
        """设置选中状态"""
        self._selected = selected
        self._apply_style()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
            event.accept()
        else:
            super().mousePressEvent(event)
